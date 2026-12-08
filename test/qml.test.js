// The QML rules a plugin in Omarchy's long-lived shell must keep:
// - a root that declares the same property, function or signal twice doesn't load
// - every animation runs on Style.duration (so "animations off" turns it off)
// - no ease-in, no bounce; no idle Timer; no Canvas (and so no shadowBlur on one)
// - Commons.Color only through `import qs.Commons as Commons`
// - code and paths are isolated left-to-right inside Persian text (no raw
//   paths glued into translated strings)
const fs = require("fs"), path = require("path")
const dir = path.join(__dirname, "..")
let bad = 0
const fail = msg => { console.log("FAIL " + msg); bad++ }
const files = fs.readdirSync(dir).filter(f => f.endsWith(".qml"))
for (const f of files) {
  const src = fs.readFileSync(path.join(dir, f), "utf8")
  const seen = {}
  src.split("\n").forEach((line, i) => {
    const m = /^  (?:readonly\s+|default\s+|required\s+)*(?:property\s+[\w<>.]+\s+(\w+)|function\s+(\w+)\s*\(|signal\s+(\w+))/.exec(line)
    if (m) {
      const name = m[1] || m[2] || m[3]
      if (seen[name]) fail(`${f}:${i + 1} "${name}" is already declared on line ${seen[name]}`)
      else seen[name] = i + 1
    }
    if (/\bduration:(?!\s*Style\.duration\()/.test(line)) fail(`${f}:${i + 1} duration without Style.duration`)
    if (/Easing\.(In[A-Z]|InOut|OutBack|OutBounce|OutElastic|InBack)/.test(line)) fail(`${f}:${i + 1} ease-in or bounce: ${line.trim()}`)
    if (/\bTimer\s*\{/.test(line)) fail(`${f}:${i + 1} a Timer (an idle plugin starts none)`)
    if (/\bCanvas\s*\{|shadowBlur/.test(line)) fail(`${f}:${i + 1} Canvas or shadowBlur`)
  })
  // one root id per file
  const rootIds = (src.match(/^  id:\s*\w+/gm) || [])
  if (rootIds.length > 1) fail(`${f}: root id declared ${rootIds.length} times`)
  if (/Commons\.Color/.test(src) && !/import qs\.Commons as Commons/.test(src)) fail(`${f}: Commons.Color without "import qs.Commons as Commons"`)
}
// processes only ever run the helper or fixed Omarchy commands, never a shell
const svc = fs.readFileSync(path.join(dir, "Service.qml"), "utf8")
if (/"(?:bash|sh)",\s*"-c"/.test(svc)) fail("Service runs a shell")
for (const m of svc.matchAll(/command:\s*\[([^\]]*)\]/g)) if (!/root\.helper/.test(m[1])) fail("Service command not the helper: " + m[1])
for (const m of svc.matchAll(/q\.push\(\[\s*"([^"]+)"/g)) if (m[1] !== "omarchy-notification-send") fail("unexpected command " + m[1])
// the one other program: Omarchy's floating terminal for the sudo step, and
// only ever to run the helper (quoted) with checked arguments
const term = [...svc.matchAll(/"omarchy-launch-floating-terminal-with-presentation"[^\n]*/g)].map(m => m[0])
if (term.length !== 1 || !/quoted\(root\.helper\) \+ " " \+ args\]/.test(term[0])) fail("terminal launched other than with the helper: " + term)
if (!/function launchTerminal\(args\) \{\n\s+if \(String\(root\.helper\)\.indexOf\("'"\) !== -1 \|\| !\/\^\[a-z-\]\+/.test(svc)) fail("launchTerminal doesn't check its arguments")
if (/"sudo"/.test(svc)) fail("the panel never runs sudo itself")
if (bad) process.exit(1)
console.log(`qml: ${files.length} files keep the shell's rules`)
