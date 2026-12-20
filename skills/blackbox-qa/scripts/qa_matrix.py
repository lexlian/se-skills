#!/usr/bin/env python3
"""Run a documentation-driven black-box case matrix over HTTP.

Cases are data: one JSON file, one runner, one result file. The point is that
the matrix can be reviewed before it is executed and re-run after a fix without
retyping a single command.

    python3 qa_matrix.py cases.json --list
    python3 qa_matrix.py cases.json --out results --only auth-*
    python3 qa_matrix.py cases.json --out results --json

Case schema (all fields except id/request are optional):

    {
      "base_url": "http://127.0.0.1:18080",
      "default_headers": {"Authorization": "Bearer ${QA_KEY}"},
      "timeout_s": 10,
      "cases": [
        {
          "id": "auth-01",
          "name": "no credential is refused",
          "area": "auth",
          "request": {
            "method": "GET",
            "path": "/v1/models",
            "headers": {},
            "json": {...},          # or "body": "raw", or "form": {...}
            "query": {"limit": "10"}
          },
          "expect": {
            "status": 401,            # int or list of ints
            "json": {"error.code": "unauthenticated"},
            "header": {"x-request-id": "*"},   # "*" means present
            "contains": "unauthenticated",
            "absent": "traceback",
            "max_ms": 2000
          }
        }
      ]
    }

String values anywhere in the case are expanded from the environment:
${VAR} or ${VAR:-default}. Missing variables abort the run, because a silently
empty credential turns an auth test into a different test.

Exit codes: 0 all cases passed, 1 failures, 2 usage/config error.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

VAR = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}")


class ConfigError(Exception):
    pass


def expand(value, where, missing):
    if isinstance(value, str):
        def sub(m):
            name, default = m.group(1), m.group(2)
            if name in os.environ:
                return os.environ[name]
            if default is not None:
                return default
            missing.add(name)
            return ""
        return VAR.sub(sub, value)
    if isinstance(value, list):
        return [expand(v, where, missing) for v in value]
    if isinstance(value, dict):
        return {k: expand(v, where, missing) for k, v in value.items()}
    return value


def load_cases(path):
    try:
        data = json.loads(Path(path).read_text())
    except FileNotFoundError:
        raise ConfigError(f"cases file not found: {path}")
    except json.JSONDecodeError as exc:
        raise ConfigError(f"{path} is not valid JSON: {exc}")
    if not isinstance(data.get("cases"), list) or not data["cases"]:
        raise ConfigError(f"{path} must contain a non-empty 'cases' array")
    missing = set()
    data = expand(data, path, missing)
    if missing:
        names = ", ".join(sorted(missing))
        raise ConfigError(f"environment variables referenced but not set: {names}")
    seen = set()
    for case in data["cases"]:
        if not case.get("id"):
            raise ConfigError(f"case without id: {case!r}")
        if case["id"] in seen:
            raise ConfigError(f"duplicate case id: {case['id']}")
        seen.add(case["id"])
        if "request" not in case:
            raise ConfigError(f"case {case['id']} has no request")
    return data


def dotted(obj, path):
    cur = obj
    for part in path.split("."):
        if isinstance(cur, list):
            try:
                cur = cur[int(part)]
            except (ValueError, IndexError):
                return _MISSING
        elif isinstance(cur, dict):
            if part not in cur:
                return _MISSING
            cur = cur[part]
        else:
            return _MISSING
    return cur


_MISSING = object()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def build_request(case, base_url, defaults, timeout):
    req = case["request"]
    path = req.get("path", "")
    url = urllib.parse.urljoin(base_url.rstrip("/") + "/", path.lstrip("/"))
    if req.get("query"):
        sep = "&" if "?" in url else "?"
        url = url + sep + urllib.parse.urlencode(req["query"])
    method = req.get("method", "GET").upper()

    headers = dict(defaults)
    headers.update(req.get("headers") or {})
    body = None
    if "json" in req:
        body = json.dumps(req["json"]).encode()
        headers.setdefault("Content-Type", "application/json")
    elif "form" in req:
        body = urllib.parse.urlencode(req["form"]).encode()
        headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
    elif "body" in req:
        raw = req["body"]
        body = raw.encode() if isinstance(raw, str) else bytes(raw)

    return urllib.request.Request(url, data=body, headers=headers, method=method), url


def evaluate(case, status, headers, text, elapsed_ms):
    """Return (passed, list of failure strings)."""
    exp = case.get("expect") or {}
    fails = []

    if "status" in exp:
        want = exp["status"]
        want_list = want if isinstance(want, list) else [want]
        if status not in want_list:
            fails.append(f"status {status} != {want}")

    if "json" in exp:
        try:
            doc = json.loads(text)
        except json.JSONDecodeError:
            fails.append("body is not JSON")
            doc = None
        if doc is not None:
            for path, want in exp["json"].items():
                got = dotted(doc, path)
                if got is _MISSING:
                    fails.append(f"json.{path} missing")
                elif got != want:
                    fails.append(f"json.{path} = {got!r} != {want!r}")

    for name, want in (exp.get("header") or {}).items():
        got = headers.get(name)
        if got is None:
            fails.append(f"header {name} missing")
        elif want != "*" and got != want:
            fails.append(f"header {name} = {got!r} != {want!r}")

    if "contains" in exp and exp["contains"] not in text:
        fails.append(f"body does not contain {exp['contains']!r}")
    if "absent" in exp and exp["absent"] in text:
        fails.append(f"body contains forbidden {exp['absent']!r}")
    if "max_ms" in exp and elapsed_ms > exp["max_ms"]:
        fails.append(f"{elapsed_ms:.0f} ms > {exp['max_ms']} ms")

    return not fails, fails


def run_one(case, base_url, defaults, timeout, no_redirect):
    req, url = build_request(case, base_url, defaults, timeout)
    opener = urllib.request.build_opener(NoRedirect) if no_redirect else urllib.request.build_opener()
    started = time.perf_counter()
    status, headers, body, error = 0, {}, "", None
    try:
        with opener.open(req, timeout=timeout) as resp:
            status = resp.status
            headers = {k.lower(): v for k, v in resp.headers.items()}
            body = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        status = exc.code
        headers = {k.lower(): v for k, v in (exc.headers or {}).items()}
        body = exc.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        error = str(exc)
    elapsed_ms = (time.perf_counter() - started) * 1000

    if error:
        return dict(id=case["id"], name=case.get("name", ""), area=case.get("area", ""),
                    url=url, method=case["request"].get("method", "GET"),
                    status=None, elapsed_ms=round(elapsed_ms, 1), passed=False,
                    failures=[f"transport error: {error}"], body="")
    passed, fails = evaluate(case, status, headers, body, elapsed_ms)
    return dict(id=case["id"], name=case.get("name", ""), area=case.get("area", ""),
                url=url, method=case["request"].get("method", "GET").upper(),
                status=status, elapsed_ms=round(elapsed_ms, 1), passed=passed,
                failures=fails, body=body[:2000],
                request_id=headers.get("x-request-id", ""))


def select(cases, patterns, areas):
    out = []
    for case in cases:
        if areas and case.get("area", "") not in areas:
            continue
        if patterns and not any(fnmatch.fnmatch(case["id"], p) or fnmatch.fnmatch(case.get("area", ""), p)
                                for p in patterns):
            continue
        out.append(case)
    return out


def write_results(results, outdir, meta):
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    with (outdir / "results.jsonl").open("w") as fh:
        for row in results:
            fh.write(json.dumps(row) + "\n")

    passed = sum(1 for r in results if r["passed"])
    lines = [
        f"# Black-box matrix results — {meta['cases_file']}",
        "",
        f"- base URL: `{meta['base_url']}`",
        f"- cases: **{len(results)}** · passed **{passed}** · failed **{len(results) - passed}**",
        f"- started: {meta['started']}",
        "",
        "| case | area | method | path | status | ms | result |",
        "|---|---|---|---|---:|---:|---|",
    ]
    for r in results:
        path = urllib.parse.urlsplit(r["url"]).path or r["url"]
        verdict = "pass" if r["passed"] else "**FAIL**"
        lines.append(f"| `{r['id']}` | {r['area']} | {r['method']} | `{path}` | "
                     f"{r['status'] if r['status'] is not None else '—'} | {r['elapsed_ms']:.0f} | {verdict} |")
    failures = [r for r in results if not r["passed"]]
    if failures:
        lines += ["", "## Failures", ""]
        for r in failures:
            lines.append(f"### `{r['id']}` — {r['name']}")
            for f in r["failures"]:
                lines.append(f"- {f}")
            lines.append("")
    (outdir / "results.md").write_text("\n".join(lines) + "\n")
    return passed


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cases", help="cases JSON file")
    ap.add_argument("--base-url", default=None, help="override the file's base_url")
    ap.add_argument("--out", default="qa-results", help="result directory (default: qa-results)")
    ap.add_argument("--only", action="append", default=[], metavar="GLOB",
                    help="case id or area glob; repeatable")
    ap.add_argument("--area", action="append", default=[], help="restrict to an area; repeatable")
    ap.add_argument("--timeout", type=float, default=None, help="per-request timeout in seconds")
    ap.add_argument("--list", action="store_true", help="print the selected matrix and exit")
    ap.add_argument("--json", action="store_true", help="print results as JSON to stdout")
    ap.add_argument("--no-redirect", action="store_true", help="treat 3xx as a result, do not follow")
    ap.add_argument("--fail-fast", action="store_true", help="stop after the first failure")
    args = ap.parse_args(argv)

    try:
        data = load_cases(args.cases)
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    base_url = args.base_url or data.get("base_url")
    if not base_url:
        print("error: no base_url in the file and no --base-url", file=sys.stderr)
        return 2
    timeout = args.timeout or data.get("timeout_s", 10)
    defaults = data.get("default_headers") or {}
    cases = select(data["cases"], args.only, args.area)
    if not cases:
        print("error: no cases selected", file=sys.stderr)
        return 2

    if args.list:
        for case in cases:
            print(f"{case['id']:28s} {case.get('area',''):12s} "
                  f"{case['request'].get('method','GET'):6s} {case['request'].get('path','')}")
        print(f"\n{len(cases)} cases")
        return 0

    results = []
    for i, case in enumerate(cases, 1):
        row = run_one(case, base_url, defaults, timeout, args.no_redirect)
        results.append(row)
        mark = "ok  " if row["passed"] else "FAIL"
        print(f"[{i:3d}/{len(cases)}] {mark} {row['id']:28s} "
              f"{row['status'] if row['status'] is not None else '---':>3} "
              f"{row['elapsed_ms']:7.0f}ms  {'; '.join(row['failures'])}")
        if args.fail_fast and not row["passed"]:
            break

    meta = dict(cases_file=args.cases, base_url=base_url,
                started=time.strftime("%Y-%m-%dT%H:%M:%S"))
    passed = write_results(results, args.out, meta)
    failed = len(results) - passed
    print(f"\n{len(results)} cases · {passed} passed · {failed} failed · results in {args.out}/")
    if args.json:
        print(json.dumps(results, indent=2))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
