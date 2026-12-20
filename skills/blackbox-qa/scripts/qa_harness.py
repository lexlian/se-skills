#!/usr/bin/env python3
"""Start/wait/run/stop an application under black-box QA from one manifest.

The lesson this encodes: a server started per probe (54 starts in 2.5 h, 53
sleeps as the readiness strategy) is the most expensive habit in a QA session.
One manifest, one workspace, one start per scenario group, health-poll instead
of sleep.

    python3 qa_harness.py init   qa.manifest.json
    python3 qa_harness.py start  qa.manifest.json
    python3 qa_harness.py wait   qa.manifest.json
    python3 qa_harness.py run    qa.manifest.json --cases qa/cases.json --out qa/results
    python3 qa_harness.py status qa.manifest.json
    python3 qa_harness.py stop   qa.manifest.json

Manifest (all paths are examples; `workdir` must name an isolated directory):

    {
      "name": "example-api",
      "workdir": "/tmp/qa-example-api",
      "cwd": "/path/to/app",
      "start": "node dist/server.js",
      "health": "http://127.0.0.1:${port.api}/healthz",
      "health_timeout_s": 30,
      "stop": null,
      "ports": {"api": 0, "control": 0},
      "env": {"APP_DATA": "${workdir}/data",
              "APP_CONFIG": "${workdir}/config/app.yaml",
              "QA_KEY": "${workdir}/key"}
    }

`workdir` is required — point it at a fresh temp directory, never the
repository's own data directory. `ports` with value 0 are allocated at init
and written to `qa.resolved.json`, so every later command uses the same ports.
`${workdir}`, `${port.NAME}` and `${VAR}` are expanded; an unset `${VAR}` aborts
instead of silently starting the app with an empty credential.

The started process runs in its own session (process group), so `stop` can take
the whole tree down even when the app spawns children.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

VAR = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_.]*)(?::-([^}]*))?\}")


class ConfigError(Exception):
    pass


def load_manifest(path):
    try:
        return json.loads(Path(path).read_text())
    except FileNotFoundError:
        raise ConfigError(f"manifest not found: {path}")
    except json.JSONDecodeError as exc:
        raise ConfigError(f"{path} is not valid JSON: {exc}")


def resolved_path(path):
    return Path(path).with_name("qa.resolved.json")


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def expand(value, ctx):
    """Expand ${workdir}, ${port.NAME}, ${VAR}, ${VAR:-default}."""
    missing = set()

    def sub(m):
        name, default = m.group(1), m.group(2)
        if name == "workdir":
            return str(ctx["workdir"])
        if name.startswith("port."):
            key = name[5:]
            if key in ctx["ports"]:
                return str(ctx["ports"][key])
        if name in os.environ:
            return os.environ[name]
        if default is not None:
            return default
        missing.add(name)
        return ""

    out = VAR.sub(sub, value)
    return out, missing


def require_workdir(manifest):
    raw = manifest.get("workdir")
    if not raw:
        raise ConfigError("manifest requires 'workdir' (use a fresh temp directory)")
    return Path(os.path.expanduser(raw)).resolve()


def resolve(manifest, require_ports=True):
    workdir = require_workdir(manifest)
    ports = dict(manifest.get("ports") or {})
    if require_ports and any(v == 0 for v in ports.values()):
        rp = resolved_path(manifest["_path"])
        if rp.exists():
            saved = json.loads(rp.read_text()).get("ports") or {}
            for k, v in ports.items():
                if v == 0 and k in saved:
                    ports[k] = saved[k]
    ctx = dict(workdir=workdir, ports=ports)
    missing = set()
    out = {}
    for key in ("name", "start", "stop", "health", "cwd", "health_timeout_s"):
        if key not in manifest:
            continue
        if isinstance(manifest[key], str):
            out[key], miss = expand(manifest[key], ctx)
            missing |= miss
        else:
            out[key] = manifest[key]
    out["env"] = {}
    for k, v in (manifest.get("env") or {}).items():
        out["env"][k], miss = expand(str(v), ctx)
        missing |= miss
    if missing:
        raise ConfigError("unset environment variables: " + ", ".join(sorted(missing)))
    out["workdir"] = str(workdir)
    out["ports"] = ports
    out["cwd"] = os.path.abspath(os.path.expanduser(out.get("cwd") or "."))
    return out


def pid_path(workdir):
    return Path(workdir) / "qa.pid"


def read_pid(workdir):
    p = pid_path(workdir)
    if not p.exists():
        return None
    try:
        return int(p.read_text().strip())
    except ValueError:
        return None


def alive(pid):
    if not pid:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def probe(url, timeout=2):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return resp.status
    except urllib.error.HTTPError as exc:
        return exc.code
    except Exception:
        return None


def cmd_init(args):
    manifest = load_manifest(args.manifest)
    manifest["_path"] = args.manifest
    workdir = require_workdir(manifest)
    for sub in ("data", "config", "logs", "evidence"):
        (workdir / sub).mkdir(parents=True, exist_ok=True)
    ports = dict(manifest.get("ports") or {})
    for k, v in ports.items():
        if v == 0:
            ports[k] = free_port()
    resolved_path(args.manifest).write_text(json.dumps({"ports": ports}, indent=2) + "\n")
    print(f"workspace {workdir}")
    for k, v in ports.items():
        print(f"  port.{k} = {v}")
    print(f"  resolved -> {resolved_path(args.manifest)}")
    return 0


def cmd_start(args):
    manifest = load_manifest(args.manifest)
    manifest["_path"] = args.manifest
    cfg = resolve(manifest)
    workdir = Path(cfg["workdir"])
    workdir.mkdir(parents=True, exist_ok=True)
    pid = read_pid(workdir)
    if alive(pid):
        print(f"already running (pid {pid})")
        return 0
    if not cfg.get("start"):
        raise ConfigError("manifest has no 'start' command")
    env = dict(os.environ)
    env.update(cfg["env"])
    log = workdir / "logs" / "serve.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    fh = log.open("ab")
    proc = subprocess.Popen(cfg["start"], shell=True, cwd=cfg["cwd"], env=env,
                            stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                            start_new_session=True)
    pid_path(workdir).write_text(str(proc.pid) + "\n")
    print(f"started pid {proc.pid} -> {log}")
    return 0


def cmd_wait(args):
    manifest = load_manifest(args.manifest)
    manifest["_path"] = args.manifest
    cfg = resolve(manifest)
    health = cfg.get("health")
    if not health:
        print("no health URL; nothing to wait for")
        return 0
    timeout = float(cfg.get("health_timeout_s", 30))
    deadline = time.time() + timeout
    code = None
    attempts = 0
    while time.time() < deadline:
        attempts += 1
        code = probe(health)
        if code and 200 <= code < 400:
            print(f"healthy after {attempts} probes ({code}) in "
                  f"{timeout - max(deadline - time.time(), 0):.1f}s")
            return 0
        time.sleep(0.25)
    print(f"not healthy after {timeout:.0f}s and {attempts} probes "
          f"(last status {code}); see {cfg['workdir']}/logs/serve.log", file=sys.stderr)
    return 1


def cmd_stop(args):
    manifest = load_manifest(args.manifest)
    manifest["_path"] = args.manifest
    cfg = resolve(manifest)
    workdir = Path(cfg["workdir"])
    pid = read_pid(workdir)
    if not alive(pid):
        print("not running")
        pid_path(workdir).unlink(missing_ok=True)
        return 0
    try:
        os.killpg(os.getpgid(pid), signal.SIGTERM)
    except OSError:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    for _ in range(40):
        if not alive(pid):
            break
        time.sleep(0.25)
    if alive(pid):
        try:
            os.killpg(os.getpgid(pid), signal.SIGKILL)
        except OSError:
            pass
        print(f"killed pid {pid}")
    else:
        print(f"stopped pid {pid}")
    pid_path(workdir).unlink(missing_ok=True)
    return 0


def cmd_status(args):
    manifest = load_manifest(args.manifest)
    manifest["_path"] = args.manifest
    cfg = resolve(manifest)
    pid = read_pid(cfg["workdir"])
    running = alive(pid)
    print(f"pid      {pid if running else '—'} ({'running' if running else 'stopped'})")
    print(f"workdir  {cfg['workdir']}")
    print(f"cwd      {cfg['cwd']}")
    for k, v in cfg["ports"].items():
        print(f"port.{k:<8} {v}")
    if cfg.get("health"):
        print(f"health   {cfg['health']} -> {probe(cfg['health'])}")
    return 0 if running else 1


def cmd_run(args):
    manifest = load_manifest(args.manifest)
    manifest["_path"] = args.manifest
    cfg = resolve(manifest)
    rc = cmd_start(args)
    if rc != 0:
        return rc
    try:
        rc = cmd_wait(args)
        if rc != 0:
            return rc
        matrix = Path(__file__).with_name("qa_matrix.py")
        cmd = [sys.executable, str(matrix), args.cases, "--out", args.out]
        for only in args.only:
            cmd += ["--only", only]
        if args.list:
            cmd.append("--list")
        env = dict(os.environ)
        env.update(cfg["env"])
        print("+ " + " ".join(cmd))
        return subprocess.call(cmd, cwd=str(Path.cwd()), env=env)
    finally:
        cmd_stop(args)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["init", "start", "wait", "stop", "status", "run"])
    ap.add_argument("manifest")
    ap.add_argument("--cases", default="qa/cases.json")
    ap.add_argument("--out", default="qa/results")
    ap.add_argument("--only", action="append", default=[])
    ap.add_argument("--list", action="store_true", help="for run: list cases, do not execute")
    args = ap.parse_args(argv)
    try:
        return dict(init=cmd_init, start=cmd_start, wait=cmd_wait, stop=cmd_stop,
                    status=cmd_status, run=cmd_run)[args.command](args)
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
