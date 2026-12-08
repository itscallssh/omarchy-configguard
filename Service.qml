import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import qs.Commons
import qs.Commons as Commons

// Config Guard. Knows how your ~/.config differs from the configs Omarchy
// ships, resets them (whole, or keeping the changes you choose) with a
// restore point every time, keeps the last healthy versions of your Hyprland
// config, and explains a broken one in plain words.
//
// The helper `guard` (python3, standard library) does the reading and the
// writing; this service runs it and holds what it said. Nothing here polls:
// it looks when the shell starts, when Hyprland reloads its config, when
// shell.json changes, and when you open the panel.
Item {
  id: root

  property var shell: null
  property var manifest: null
  property var settings: ({})

  function configure(nextSettings) { settings = nextSettings || ({}) }
  function setting(name, fallback) {
    var v = settings ? settings[name] : undefined
    return v === undefined || v === null || v === "" ? fallback : v
  }

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }
  property alias strings: strings

  readonly property string pluginId: "io.github.itscallssh.configguard"
  readonly property string helper: Qt.resolvedUrl("guard").toString().replace(/^file:\/\//, "")
  readonly property string home: Quickshell.env("HOME") || ""
  readonly property bool notifyOn: String(setting("notify", "true")) !== "false"

  // ---------------------------------------------------------------- what the helper said

  property var scanDoc: ({ ok: false, apps: [], counts: ({}), stale: [], restore: [], backups: 0 })
  property var healthDoc: ({ mode: "none", hyprland: ({ ok: null, errors: [] }), shell: ({ ok: true }), deprecated: [], duplicates: [] })
  property bool scanBusy: false
  property bool healthBusy: false
  property bool healthAgain: false
  property real checkedAt: 0
  property bool panelOpen: false

  // the file the panel shows, its changes and what a reset would do
  property string fileRel: ""
  property var fileDoc: null
  property bool fileBusy: false
  property var keepIds: []          // the changes ticked "keep"
  property var previewDoc: null
  property bool previewBusy: false

  // the last thing done, for the line at the top of the panel
  property var lastResult: null
  property bool actionBusy: false
  property string actionKind: ""

  // the view a notification or the IPC asks for
  property string requestedView: ""
  property int viewRequests: 0
  function requestView(view) { requestedView = String(view || ""); viewRequests++ }

  readonly property var errors: healthDoc && healthDoc.hyprland ? (healthDoc.hyprland.errors || []) : []
  readonly property bool shellBroken: !!healthDoc && !!healthDoc.shell && healthDoc.shell.ok === false
  readonly property var staleList: scanDoc.stale || []
  readonly property var files: {
    var res = []
    var apps = scanDoc.apps || []
    for (let i = 0; i < apps.length; i++) res = res.concat(apps[i].files || [])
    return res
  }
  readonly property var changedFiles: files.filter(function(f) { return f.state === "customized" || f.state === "old-default" || f.state === "whitespace" })
  readonly property var missingFiles: files.filter(function(f) { return f.state === "missing" })
  readonly property int healthyCount: scanDoc.healthyFiles || 0
  readonly property var lastRestore: (scanDoc.restore || []).filter(function(r) { return !r.undone })[0] || null
  readonly property bool busy: scanBusy || healthBusy || actionBusy
  // broken | stale | changed | calm | checking
  readonly property string mood: {
    if (errors.length > 0 || shellBroken) return "broken"
    if (staleList.length > 0) return "stale"
    if (!scanDoc.ok && scanBusy) return "checking"
    if (changedFiles.length > 0 || missingFiles.length > 0) return "changed"
    return "calm"
  }

  function plain(s) { return String(s === undefined || s === null ? "" : s).replace(/[\u0000-\u0008\u000B-\u001F\u007F]/g, "") }
  function parse(line) { try { return JSON.parse(line) } catch (e) { return null } }
  function validRel(rel) { return /^[A-Za-z0-9._+@-][A-Za-z0-9._+@\/-]{0,200}$/.test(String(rel)) && String(rel).indexOf("..") === -1 }
  function fileName(rel) { var s = String(rel || ""); return s.slice(s.lastIndexOf("/") + 1) }

  // ---------------------------------------------------------------- looking

  function refresh() { scan(); checkHealth() }
  function scan() {
    if (scanProc.running) return
    scanBusy = true
    scanProc.running = true
  }
  // Coalesced: a reload while a check runs asks for one more check after it.
  function checkHealth() {
    if (healthProc.running) { healthAgain = true; return }
    healthBusy = true
    healthProc.running = true
  }

  Process {
    id: stateProc
    command: [root.helper, "state"]
    stdout: SplitParser {
      onRead: function(line) { var j = root.parse(line); if (j && j.apps) { root.scanDoc = j; if (j.health) root.healthDoc = j.health } }
    }
  }
  Process {
    id: scanProc
    command: [root.helper, "scan"]
    stdout: SplitParser {
      onRead: function(line) { var j = root.parse(line); if (j && j.apps) root.scanDoc = j }
    }
    onExited: root.scanBusy = false
  }
  Process {
    id: healthProc
    command: [root.helper, "health"]
    stdout: SplitParser {
      onRead: function(line) {
        var j = root.parse(line)
        if (!j || !j.hyprland) return
        root.healthDoc = j
        root.checkedAt = Date.now()
        root.announce(j)
      }
    }
    onExited: {
      root.healthBusy = false
      if (root.healthAgain) { root.healthAgain = false; Qt.callLater(root.checkHealth) }
    }
  }

  // Hyprland says when it has read its config again (on save, or hyprctl reload).
  Connections {
    target: Hyprland
    function onRawEvent(event) {
      if (event && String(event.name) === "configreloaded") root.checkHealth()
    }
  }

  // The shell rewrites shell.json when you move a widget; a hand edit lands here too.
  FileView {
    path: root.home ? root.home + "/.config/omarchy/shell.json" : ""
    watchChanges: true
    printErrors: false
    preload: false
    blockAllReads: true
    onFileChanged: Qt.callLater(root.checkHealth)
  }

  // ---------------------------------------------------------------- notifications

  // One notification per new problem, never repeated; "Keep editing" mutes
  // the ones on screen until they change.
  property var announced: ({})
  property var muted: ({})
  function errorKey(e) { return String(e.rel || "") + ":" + String(e.raw || "") }
  function announce(j) {
    var errs = (j.hyprland && j.hyprland.errors) || []
    var seen = ({})
    var fresh = []
    for (let i = 0; i < errs.length; i++) {
      let k = errorKey(errs[i])
      seen[k] = true
      if (!announced[k] && !muted[k]) fresh.push(errs[i])
    }
    if (j.shell && j.shell.ok === false) {
      seen["shell"] = true
      if (!announced["shell"] && !muted["shell"]) fresh.push({ shell: true })
    }
    announced = seen
    if (!fresh.length || !notifyOn) return
    var e = fresh[0]
    if (e.shell) notify(strings.t("notify.shell.title"), strings.t("notify.shell.body"))
    else {
      let where = e.rel ? fileName(e.rel) + (e.line ? " \u00b7 " + strings.t("err.line").split("%1").join(Commons.I18n.formatNumber(e.line)) : "") : strings.t("err.unknownPlace")
      notify(strings.t("notify.broken.title"), where + "\n" + strings.t("notify.broken.body"))
    }
  }
  function keepEditing() {
    var m = Object.assign({}, muted)
    for (let i = 0; i < errors.length; i++) m[errorKey(errors[i])] = true
    if (shellBroken) m["shell"] = true
    muted = m
  }
  property var notifyQueue: []
  Process { id: notifyProc; onExited: if (root.notifyQueue.length) root.sendNext() }
  function notify(title, body) {
    var q = notifyQueue.slice()
    q.push(["omarchy-notification-send", "--app-name", "Config Guard", "-g", "\u{F0ECC}", "-u", "critical",
            plain(title).slice(0, 120), plain(body).slice(0, 400), "--exec", root.helper, "open-view", "health"])
    notifyQueue = q
    if (!notifyProc.running) sendNext()
  }
  function sendNext() {
    var q = notifyQueue.slice()
    var next = q.shift()
    notifyQueue = q
    if (!next) return
    notifyProc.command = next
    notifyProc.running = true
  }

  // ---------------------------------------------------------------- one file

  function openFile(rel) {
    if (!validRel(rel)) return
    if (fileRel !== rel) { fileDoc = null; previewDoc = null; keepIds = [] }
    fileRel = rel
    if (fileProc.running) return
    fileBusy = true
    fileProc.command = [root.helper, "file", rel]
    fileProc.running = true
  }
  function closeFile() { fileRel = ""; fileDoc = null; previewDoc = null; keepIds = [] }
  Process {
    id: fileProc
    stdout: SplitParser {
      onRead: function(line) {
        var j = root.parse(line)
        if (!j || !j.file || j.file.rel !== root.fileRel) return
        root.fileDoc = j
        root.keepIds = (j.changes || []).filter(function(c) { return c.keep || c.locked }).map(function(c) { return c.id })
        root.preview()
      }
    }
    onExited: root.fileBusy = false
  }
  function setKeep(id, on) {
    var k = keepIds.filter(function(x) { return x !== id })
    if (on) k.push(id)
    keepIds = k.sort(function(a, b) { return a - b })
    preview()
  }
  function keepNone() {
    var locked = (fileDoc && fileDoc.changes ? fileDoc.changes : []).filter(function(c) { return c.locked }).map(function(c) { return c.id })
    keepIds = locked
    preview()
  }
  // what a reset with the current ticks would do, as a diff
  property bool previewAgain: false
  function preview() {
    if (!fileRel || !fileDoc) return
    if (previewProc.running) { previewAgain = true; return }
    previewBusy = true
    previewProc.command = [root.helper, "preview", fileRel, JSON.stringify(keepIds)]
    previewProc.running = true
  }
  Process {
    id: previewProc
    stdout: SplitParser {
      onRead: function(line) { var j = root.parse(line); if (j && j.rel === root.fileRel) root.previewDoc = j }
    }
    onExited: {
      root.previewBusy = false
      if (root.previewAgain) { root.previewAgain = false; root.preview() }
    }
  }

  // ---------------------------------------------------------------- doing

  function run(kind, cmd) {
    if (actionProc.running) return
    actionBusy = true
    actionKind = kind
    lastResult = null
    actionProc.command = cmd
    actionProc.running = true
  }
  // reset files, an app or everything; `keepMap` {rel: [ids]}, `expectMap`
  // {rel: sha} is what the panel showed, so a file changed since is refused
  function reset(specs, keepMap, expectMap, confirmMonitors) {
    var ok = (specs || []).every(function(s) { return s === "all" || root.validRel(s) })
    if (!ok || !specs.length) return
    var cmd = [root.helper, "reset", "--json", JSON.stringify(specs), JSON.stringify(keepMap || {}), JSON.stringify(expectMap || {})]
    if (confirmMonitors) cmd.push("--confirm-monitors")
    run("reset", cmd)
  }
  function resetFile(confirmMonitors) {
    if (!fileDoc || !fileDoc.file) return
    var keep = {}
    keep[fileRel] = keepIds
    var expect = {}
    expect[fileRel] = fileDoc.file.sha || "missing"
    reset([fileRel], keep, expect, confirmMonitors)
  }
  function undo(id) {
    var rid = id ? String(id) : (lastRestore ? lastRestore.id : "")
    var entry = (scanDoc.restore || []).filter(function(r) { return r.id === rid })[0]
    if (entry && entry.system && /^\d{8}-\d{6}-[0-9a-f]{6}$/.test(rid)) {
      // system files need root: the undo runs in a terminal too
      lastWatch = stateDir + "/system/last.json"
      launchTerminal("undo " + rid)
      lastResult = { kind: "system-wait", ok: true, undo: true }
      return
    }
    run("undo", rid ? [root.helper, "undo", "--json", rid] : [root.helper, "undo", "--json"])
  }
  function restoreHealthy(rel, expect) {
    if (!validRel(rel)) return
    var cmd = [root.helper, "healthy-restore", rel, "--json"]
    if (expect) cmd = cmd.concat(["--expect", String(expect)])
    run("healthy", cmd)
  }
  // several broken files back to their healthy versions in one step (one
  // restore point, one Undo); `items` [{rel, cur}]
  function restoreHealthyMany(items) {
    var list = (items || []).filter(function(i) { return root.validRel(i.rel) })
    if (!list.length) return
    if (list.length === 1) { restoreHealthy(list[0].rel, list[0].cur); return }
    var expect = {}
    for (let i = 0; i < list.length; i++) expect[list[i].rel] = String(list[i].cur || "")
    run("healthy", [root.helper, "healthy-restore", "--json", "--many", JSON.stringify(expect)])
  }
  function mergeUpdate(rel, expect) {
    if (!validRel(rel)) return
    run("merge", [root.helper, "merge", rel, "--json", "--expect", String(expect || "")])
  }
  function moveExtra(rel, expect) {
    if (!validRel(rel)) return
    run("move", [root.helper, "move-extra", rel, "--expect", String(expect || "")])
  }
  Process {
    id: actionProc
    stdout: SplitParser {
      onRead: function(line) {
        var j = root.parse(line)
        if (j) root.lastResult = Object.assign({ kind: root.actionKind }, j)
      }
    }
    onExited: {
      root.actionBusy = false
      if (!root.lastResult) root.lastResult = { kind: root.actionKind, ok: false, error: "internal" }
      var then = root.pendingSystem && root.lastResult.kind === "clean" && root.lastResult.ok
      root.pendingSystem = false
      if (then) { root.lastClean = root.lastResult; root.planSystem(root.lastResult.restore) }
      else root.refresh()
      if (root.fileRel) root.openFile(root.fileRel)
      if (root.cleanDoc && root.lastResult.kind !== "system") root.cleanPreview()
    }
  }

  // ---------------------------------------------------------------- full clean

  // Back to a fresh Omarchy in one step: the preview the helper makes for
  // the ticked groups, applied with the token it gave (a change since is
  // refused), with one Undo. System files are optional and need root: the
  // helper prepares a verified plan, and a terminal runs it with sudo, the
  // way Omarchy runs its own privileged commands from the menu.
  readonly property var cleanGroupIds: ["config", "extras", "plugins", "local", "launchers"]
  property var cleanGroups: ["config", "extras", "plugins", "local"]
  property var cleanDoc: null
  property bool cleanBusy: false
  property bool cleanAgain: false
  property bool systemOn: false
  property bool systemEtc: false
  property var systemOff: ({})
  property var systemDoc: null
  property bool systemBusy: false
  property var systemProgress: null
  property var systemPlan: null
  property bool pendingSystem: false
  property string lastWatch: ""
  readonly property string stateDir: (Quickshell.env("XDG_STATE_HOME") || (home + "/.local/state")) + "/configguard"
  readonly property bool hasDev: !!systemDoc && !!systemDoc.dev && !!systemDoc.dev.ok && systemDoc.dev.count > 0
  readonly property var cleanEffective: cleanGroups.concat(systemOn && hasDev ? ["dev"] : [])

  function cleanPreview() {
    if (cleanProc.running) { cleanAgain = true; return }
    cleanBusy = true
    cleanProc.command = [root.helper, "clean-preview", "--json", JSON.stringify(cleanEffective)]
    cleanProc.running = true
  }
  Process {
    id: cleanProc
    stdout: SplitParser { onRead: function(line) { var j = root.parse(line); if (j && j.groups) root.cleanDoc = j } }
    onExited: {
      root.cleanBusy = false
      if (root.cleanAgain) { root.cleanAgain = false; root.cleanPreview() }
    }
  }
  function setCleanGroup(id, on) {
    if (cleanGroupIds.indexOf(id) === -1) return
    var g = cleanGroups.filter(function(x) { return x !== id })
    if (on) g.push(id)
    cleanGroups = cleanGroupIds.filter(function(x) { return g.indexOf(x) !== -1 })
    cleanPreview()
  }
  function setSystem(on) {
    systemOn = !!on
    if (systemOn && !systemDoc && !systemBusy) checkSystem(false)
    cleanPreview()
  }
  function checkSystem(deep) {
    if (systemProc.running) return
    systemBusy = true
    systemProgress = null
    systemProc.command = deep ? [root.helper, "system-check", "--json", "--progress", "--deep"]
                              : [root.helper, "system-check", "--json", "--progress"]
    systemProc.running = true
  }
  Process {
    id: systemProc
    stdout: SplitParser {
      onRead: function(line) {
        var j = root.parse(line)
        if (!j) return
        if (j.progress !== undefined) root.systemProgress = j
        else if (j.packages) root.systemDoc = j
      }
    }
    onExited: { root.systemBusy = false; root.systemProgress = null; if (root.systemOn) root.cleanPreview() }
  }
  // what the system step offers: never a machine's own file or Omarchy's /etc
  // setting; pacman's backup= files only when ticked
  function offered(f) {
    if (f.protected || f.state === "omarchy") return false
    return !f.backup || systemEtc
  }
  function setSystemPkg(name, on) {
    var o = Object.assign({}, systemOff)
    if (on) delete o[name]; else o[name] = true
    systemOff = o
  }
  function setSystemEtc(on) { systemEtc = !!on }
  readonly property var systemPackages: systemDoc ? (systemDoc.packages || []).filter(function(p) { return !p.error && p.files.some(root.offered) }) : []
  readonly property int systemCount: {
    if (!systemOn || !systemDoc) return 0
    var n = (systemDoc.added || []).length
    for (let i = 0; i < systemPackages.length; i++) {
      let p = systemPackages[i]
      if (systemOff[p.name] || !p.cached && p.files.some(function(f) { return root.offered(f) && f.state !== "perms" })) continue
      n += p.files.filter(root.offered).length
    }
    return n
  }
  readonly property var systemUncached: systemPackages.filter(function(p) { return !p.cached && !root.systemOff[p.name] })

  function applyClean() {
    if (actionProc.running || planProc.running) return
    var groups = cleanEffective
    pendingSystem = systemOn && systemCount > 0
    if (groups.length && cleanDoc && cleanDoc.total > 0 && cleanDoc.token) {
      run("clean", [root.helper, "clean", "--json", JSON.stringify(groups), String(cleanDoc.token)])
    } else if (pendingSystem) {
      pendingSystem = false
      planSystem("")
    }
  }
  function planSystem(of) {
    if (planProc.running) return
    var pk = systemPackages.filter(function(p) { return !root.systemOff[p.name] }).map(function(p) { return p.name })
    planOf = /^\d{8}-\d{6}-[0-9a-f]{6}$/.test(String(of || "")) ? String(of) : ""
    actionBusy = true
    actionKind = "system"
    planProc.command = [root.helper, "system-plan", "--json", JSON.stringify({ packages: pk, etc: systemEtc, added: true })]
    planProc.running = true
  }
  property string planOf: ""
  property var lastClean: null
  Process {
    id: planProc
    stdout: SplitParser {
      onRead: function(line) {
        var j = root.parse(line)
        if (!j || j.items === undefined) return
        root.systemPlan = j
        if (j.ok && j.items > 0) {
          root.lastWatch = root.stateDir + "/system/last.json"
          root.launchTerminal("system-apply " + j.id + (root.planOf ? " --of " + root.planOf : ""))
          root.lastResult = { kind: "system-wait", ok: true, plan: j, clean: root.planOf ? root.lastClean : null,
                              restore: root.planOf ? root.planOf : "" }
        } else {
          root.lastResult = { kind: "system", ok: false, error: (j.notCached || []).length ? "not-cached" : (j.bad || []).length ? "tampered" : "nothing",
                              plan: j, clean: root.planOf ? root.lastClean : null }
        }
      }
    }
    onExited: { root.actionBusy = false; root.refresh() }
  }
  // Omarchy's own packages, kept so a restore works offline after the pacman
  // cache is cleaned: asked for once per new installed version (first run,
  // and after an Omarchy update), when a scan says one isn't kept yet.
  property string keptAsked: ""
  Process {
    id: keepProc
    command: [root.helper, "keep-packages"]
    onExited: root.scan()
  }
  onScanDocChanged: {
    var need = scanDoc && scanDoc.kept && scanDoc.kept.needed ? scanDoc.kept.needed.join(",") : ""
    if (need && need !== keptAsked && !keepProc.running) { keptAsked = need; keepProc.running = true }
  }

  // Omarchy's way to run a command that asks for sudo: a floating terminal
  // with its presentation (omarchy-launch-floating-terminal-with-presentation).
  Process { id: termProc }
  function quoted(path) { return "'" + String(path) + "'" }
  function launchTerminal(args) {
    if (String(root.helper).indexOf("'") !== -1 || !/^[a-z-]+( [A-Za-z0-9@._+:-]+)*$/.test(String(args)) || termProc.running) return
    termProc.command = ["omarchy-launch-floating-terminal-with-presentation", quoted(root.helper) + " " + args]
    termProc.running = true
  }
  function reinstall(names) {
    var list = (names || []).filter(function(n) { return /^[A-Za-z0-9@_+][A-Za-z0-9@._+-]*$/.test(n) })
    if (list.length) launchTerminal("system-reinstall " + list.join(" "))
  }
  // the terminal writes system/last.json when it's done; the panel reads it
  FileView {
    path: root.lastWatch
    watchChanges: true
    printErrors: false
    preload: false
    blockAllReads: true
    onFileChanged: if (!lastProc.running) lastProc.running = true
  }
  Process {
    id: lastProc
    command: [root.helper, "system-last"]
    stdout: SplitParser {
      onRead: function(line) {
        var j = root.parse(line)
        if (!j || j.error === "none") return
        root.lastResult = Object.assign({ kind: j.undo ? "undo" : "system" }, j)
        root.systemDoc = null
        if (root.systemOn) root.checkSystem(false)
      }
    }
    onExited: root.refresh()
  }

  // The editor Omarchy uses, at the line.
  Process { id: openProc }
  function openAt(rel, line) {
    if (!validRel(rel) || openProc.running) return
    openProc.command = [root.helper, "open", rel, String(Math.max(1, parseInt(line) || 1))]
    openProc.running = true
  }

  property bool cliInstalled: false
  Process {
    id: cliProc
    command: [root.helper, "install-cli"]
    stdout: SplitParser { onRead: function(line) { var j = root.parse(line); if (j && j.ok) root.cliInstalled = true } }
  }
  function installCli() { if (!cliProc.running) cliProc.running = true }

  // ---------------------------------------------------------------- IPC

  // `guard open-view <view>` (a notification's click) asks for the view here,
  // then summons the panel through the shell.
  ShellIpc {
    target: "io.github.itscallssh.configguard"
    function show(view: string): void { root.requestView(view) }
    function refresh(): void { root.refresh() }
  }

  // The last answers come back at once from the saved state; then one real look.
  Component.onCompleted: { stateProc.running = true; Qt.callLater(root.refresh) }
}
