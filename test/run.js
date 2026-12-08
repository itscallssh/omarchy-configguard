// Runs every test. `node test/run.js`
const { execFileSync } = require("child_process")
const path = require("path")
const here = __dirname
const steps = [
  ["node", [path.join(here, "qml.test.js")]],
  ["node", [path.join(here, "text.test.js")]],
  ["node", [path.join(here, "i18n.test.js")]],
  ["python3", [path.join(here, "guard.test.py")]],
  ["python3", [path.join(here, "cli.test.py")]],
  ["python3", [path.join(here, "clean.test.py")]],
  ["python3", [path.join(here, "..", "guard"), "selftest"]],
]
let failed = 0
for (const [cmd, args] of steps) {
  try {
    const out = execFileSync(cmd, args, { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"], timeout: 600000 })
    const last = out.trim().split("\n").pop()
    console.log("ok   " + path.basename(args[0]) + "  " + last)
  } catch (e) {
    failed++
    console.log("FAIL " + path.basename(args[0]) + "\n" + (e.stdout || "") + (e.stderr || ""))
  }
}
process.exit(failed ? 1 : 0)
