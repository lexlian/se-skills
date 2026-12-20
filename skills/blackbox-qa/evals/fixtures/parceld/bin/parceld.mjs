#!/usr/bin/env node
// parceld command-line client — dependency-free, uses built-in fetch.
const VERSION = "1.0.0";
const ZONE_BASE = { metro: 500, regional: 750, remote: 1200 };

function usage() {
  return [
    `parceld ${VERSION}`,
    "Usage:",
    "  node bin/parceld.mjs --help",
    "  node bin/parceld.mjs version",
    "  node bin/parceld.mjs price --weight <kg> --zone <metro|regional|remote> [--json]",
    "  node bin/parceld.mjs health --url <url> [--json]",
  ].join("\n");
}

function fail(message) {
  console.error(`parceld: ${message}`);
  console.error(usage());
  return 2;
}

function parseFlags(args, valueFlags) {
  const flags = {};
  for (let i = 0; i < args.length; i += 1) {
    const arg = args[i];
    if (arg === "--json") {
      flags.json = true;
    } else if (valueFlags.includes(arg)) {
      if (i + 1 >= args.length) return { error: `${arg} requires a value` };
      flags[arg.slice(2)] = args[i + 1];
      i += 1;
    } else {
      return { error: `unknown argument: ${arg}` };
    }
  }
  return { flags };
}

async function cmdPrice(args) {
  const parsed = parseFlags(args, ["--weight", "--zone"]);
  if (parsed.error) return fail(parsed.error);
  const { flags } = parsed;
  if (flags.weight === undefined || flags.zone === undefined) {
    return fail("price requires --weight and --zone");
  }
  const weight = Number(flags.weight);
  if (!Number.isFinite(weight) || weight <= 0) {
    return fail("--weight must be a positive number");
  }
  if (!(flags.zone in ZONE_BASE)) {
    return fail("--zone must be metro, regional, or remote");
  }
  const priceCents = ZONE_BASE[flags.zone] + 100 * Math.ceil(weight);
  if (flags.json) {
    // Deliberate contract drift: a log line goes to stdout before the JSON.
    console.log(`parceld: calculating price for zone ${flags.zone}`);
    console.log(JSON.stringify({ weight_kg: weight, zone: flags.zone, price_cents: priceCents }));
  } else {
    console.log(`${priceCents} cents`);
  }
  return 0;
}

async function cmdHealth(args) {
  const parsed = parseFlags(args, ["--url"]);
  if (parsed.error) return fail(parsed.error);
  const { flags } = parsed;
  if (!flags.url) return fail("health requires --url");
  let healthUrl;
  try {
    const base = new URL(flags.url);
    healthUrl = new URL("/healthz", base).toString();
  } catch {
    return fail("--url must be a valid http(s) URL");
  }

  let healthy = false;
  let detail = "";
  try {
    const resp = await fetch(healthUrl, { signal: AbortSignal.timeout(3000) });
    if (resp.status === 200) {
      const body = await resp.json();
      if (body && body.status === "ok") healthy = true;
      else detail = `unexpected health body`;
    } else {
      detail = `health returned HTTP ${resp.status}`;
    }
  } catch (err) {
    detail = `health request failed: ${err.message}`;
  }

  if (healthy) {
    if (flags.json) console.log(JSON.stringify({ status: "ok" }));
    else console.log("ok");
    return 0;
  }
  if (flags.json) console.log(JSON.stringify({ status: "unhealthy" }));
  console.error(`parceld: ${detail}`);
  return 3;
}

async function main(argv) {
  const [cmd, ...rest] = argv;
  if (!cmd || cmd === "--help" || cmd === "-h") {
    if (!cmd) return fail("missing command");
    console.log(usage());
    return 0;
  }
  if (cmd === "version") {
    if (rest.length > 0) return fail(`version takes no arguments: ${rest[0]}`);
    console.log(`parceld ${VERSION}`);
    return 0;
  }
  if (cmd === "price") return cmdPrice(rest);
  if (cmd === "health") return cmdHealth(rest);
  return fail(`unknown command: ${cmd}`);
}

main(process.argv.slice(2)).then((code) => {
  process.exitCode = code;
});
