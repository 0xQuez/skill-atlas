// Dashboard search smoke test that fails loudly. Wraps dashboard/test_search.mjs, which prints
// results and console errors but always exits 0.
// Usage: BASE=http://127.0.0.1:8770 node scripts/check_dashboard_search.mjs
import { spawnSync } from "node:child_process";

const r = spawnSync(process.execPath, ["dashboard/test_search.mjs"], { encoding: "utf8", env: process.env });
const out = (r.stdout || "") + (r.stderr || "");
process.stdout.write(out);
const problems = [];
if (r.status !== 0) problems.push(`test_search.mjs exited ${r.status}`);
const lines = out.split("\n").filter((l) => l.includes("] => "));
if (lines.length !== 8) problems.push(`expected 8 searches, saw ${lines.length}`);
for (const l of lines) {
  const noMatchExpected = l.startsWith("zzzqqqxyz");
  if (noMatchExpected ? !l.includes("=> No matches") : !/=> Top \d+ results?/.test(l)) problems.push(`unexpected result: ${l}`);
}
const errLine = out.split("\n").find((l) => l.startsWith("errors "));
if (!errLine || errLine.trim() !== "errors []") problems.push(`console errors: ${errLine ?? "missing"}`);
if (problems.length) {
  console.log("check_dashboard_search: FAIL");
  for (const p of problems) console.log("  " + p);
  process.exit(1);
}
console.log("check_dashboard_search: OK (8 searches, no console errors)");
