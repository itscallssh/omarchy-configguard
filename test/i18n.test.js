// en and fa carry the same keys, plurals keep "other", every key the QML asks
// for exists, and every key built at run time ("app." + id) exists for every
// id the helper can produce (read from the helper itself).
const fs = require("fs"), path = require("path")
const dir = path.join(__dirname, "..")
const en = JSON.parse(fs.readFileSync(path.join(dir, "i18n/en.json")))
const fa = JSON.parse(fs.readFileSync(path.join(dir, "i18n/fa.json")))
let bad = 0
const fail = msg => { console.log("FAIL " + msg); bad++ }
for (const k of Object.keys(en)) if (!(k in fa)) fail("fa missing " + k)
for (const k of Object.keys(fa)) if (!(k in en)) fail("en missing " + k)
for (const [name, cat] of [["en", en], ["fa", fa]])
  for (const [k, v] of Object.entries(cat)) {
    if (typeof v === "object" && !v.other) fail(`${name} ${k} has no "other"`)
    const s = typeof v === "object" ? Object.values(v).join(" ") : v
    if (/<[a-z]/i.test(s)) fail(`${name} ${k} looks like markup`)
    if (!s.trim()) fail(`${name} ${k} is empty`)
  }
const ph = v => [...new Set((typeof v === "object" ? (v.other || "") : v).match(/%\d/g) || [])].sort().join()
for (const k of Object.keys(en)) if (k in fa && ph(en[k]) !== ph(fa[k])) fail(`placeholders differ in ${k}`)
// Persian: no Arabic-script letters that aren't Persian (ي ك), and Latin
// openings carry a right-to-left mark so the line starts on the right
for (const [k, v] of Object.entries(fa)) {
  const s = typeof v === "object" ? Object.values(v).join(" ") : v
  if (/[\u064A\u0643]/.test(s)) fail(`fa ${k} uses Arabic ي or ك`)
  for (const x of typeof v === "object" ? Object.values(v) : [v]) if (/^[A-Za-z0-9%~"(.\/]/.test(x)) fail(`fa ${k} opens with Latin without U+200F`)
}
const used = new Set(), prefixes = new Set()
const srcs = fs.readdirSync(dir).filter(f => f.endsWith(".qml")).map(f => fs.readFileSync(path.join(dir, f), "utf8"))
for (const src of srcs) for (const m of src.matchAll(/\b(?:tr|trn|fmt|t|tn)\("([a-zA-Z.\-]+)"/g)) (m[1].endsWith(".") ? prefixes : used).add(m[1])
for (const src of srcs) for (const m of src.matchAll(/label:\s*"([a-z]+\.[a-zA-Z]+)"/g)) used.add(m[1])
for (const k of used) if (!(k in en)) fail("key used but missing: " + k)
// the values each key family can take, read from the helper where it says them
const guard = fs.readFileSync(path.join(dir, "guard"), "utf8")
const appIds = [...guard.matchAll(/^    \("([a-z]+)", \[/gm)].map(m => m[1])
const kinds = [...new Set([...guard.matchAll(/kind="([a-z-]+)"|ex\["kind"\] = "([a-z-]+)"/g)].map(m => m[1] || m[2]))].concat(["other"])
const whys = [...new Set([...guard.matchAll(/why="([a-z-]+)"|\["why"\] = "([a-z-]+)"/g)].map(m => m[1] || m[2]))]
// full clean: the groups the panel lists and the reasons a thing is kept
const cleanGroups = (guard.match(/^CLEAN_GROUPS = \(([^)]*)\)/m) || ["", ""])[1].match(/"([a-z]+)"/g).map(x => x.slice(1, -1)).filter(x => x !== "dev")
const cleanWhys = [...new Set([...guard.matchAll(/skipped\.append\(\{"rel": [a-z]+, "why": "([a-z-]+)"\}\)/g)].map(m => m[1]))]
  .concat(["linked", "blocked", "unreadable"])
const dynamic = {
  "app.": appIds,
  "explain.": kinds,
  "why.": whys,
  "state.": ["default", "unshipped", "customized", "missing", "old-default", "whitespace", "linked", "app-owned", "large", "blocked", "unreadable"],
  "history.action.": ["reset", "undo", "healthy", "merge", "move", "clean", "system"],
  "change.op.": ["insert", "delete", "replace"],
  "result.working.": ["reset", "undo", "healthy", "merge", "move", "clean", "system"],
  "clean.g.": cleanGroups,
  "clean.d.": cleanGroups,
  "clean.why.": cleanWhys,
  "shell.": ["parse", "version", "not-object", "unreadable"],
  "skip.": ["nothing-to-reset", "keep-unsafe"],
  "refused.": ["changed", "linked", "monitors-confirm", "nothing-to-undo", "internal", "other"],
}
if (appIds.length < 10) fail("couldn't read the app ids from the helper")
if (cleanGroups.length !== 5 || cleanWhys.length < 6) fail("couldn't read the clean groups / reasons from the helper: " + cleanGroups + " / " + cleanWhys)
for (const p of prefixes) if (!(p in dynamic)) fail("dynamic key family not listed in the test: " + p)
for (const [p, ids] of Object.entries(dynamic)) for (const id of ids) if (!(p + id in en)) fail("missing " + p + id)
// the states the helper can report are all in the list above
for (const m of guard.matchAll(/item\["state"\] = "([a-z-]+)"/g)) if (!dynamic["state."].includes(m[1])) fail("state not translated: " + m[1])
if (bad) process.exit(1)
console.log(`i18n: ${Object.keys(en).length} keys in sync, ${used.size} used keys and ${prefixes.size} key families present`)
