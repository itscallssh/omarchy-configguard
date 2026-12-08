// Every Text in the plugin is plain text: file contents, paths and Hyprland's
// messages come from the system, and AutoText would render markup in them.
const fs = require("fs"), path = require("path")
const dir = path.join(__dirname, "..")
let bad = 0
for (const f of fs.readdirSync(dir).filter(f => f.endsWith(".qml"))) {
  const src = fs.readFileSync(path.join(dir, f), "utf8")
  const re = /\b(Text|Label)\s*\{/g
  let m
  while ((m = re.exec(src))) {
    if (m[1] === "Label" && /component Label: Text \{/.test(src.slice(Math.max(0, m.index - 20), m.index + 8))) continue
    // find the block
    let depth = 0, i = m.index + m[0].length - 1, end = i
    for (; end < src.length; end++) { if (src[end] === "{") depth++; else if (src[end] === "}") { depth--; if (!depth) break } }
    const block = src.slice(i, end)
    const isLabelUse = m[1] === "Label"
    if (!isLabelUse && !/textFormat:\s*Text\.PlainText/.test(block)) {
      const line = src.slice(0, m.index).split("\n").length
      console.log(`FAIL ${f}:${line} Text without textFormat: Text.PlainText`); bad++
    }
  }
}
// the Label component itself must be plain
for (const f of fs.readdirSync(dir).filter(f => f.endsWith(".qml"))) {
  const src = fs.readFileSync(path.join(dir, f), "utf8")
  const c = /component Label: Text \{([\s\S]*?)\n  \}/.exec(src)
  if (c && !/textFormat:\s*Text\.PlainText/.test(c[1])) { console.log(`FAIL ${f}: Label is not plain text`); bad++ }
}
if (bad) process.exit(1)
console.log("text: every Text is plain")
