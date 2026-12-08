import QtQuick
import qs.Commons
import qs.Commons as Commons

// One more look before a reset of an app, of everything, or of
// monitors.lua: which files change, what is kept, and how to come back.
Column {
  id: view

  property var service: null
  property var ui: null
  property string fontFamily: Style.font.family
  property color fg: Commons.Color.foreground

  readonly property var s: service
  readonly property var specs: ui ? ui.confirmSpecs : []
  readonly property bool monitors: ui ? ui.confirmMonitors : false
  readonly property bool all: specs.indexOf("all") !== -1
  readonly property color dim: Qt.darker(fg, 1.45)
  // the files this reset writes, from the map the panel shows
  readonly property var targets: {
    if (!s) return []
    var res = []
    var files = s.files
    for (let i = 0; i < files.length; i++) {
      let f = files[i]
      let active = f.state === "customized" || f.state === "missing" || f.state === "old-default" || f.state === "whitespace"
      if (!active) continue
      let hit = all || specs.indexOf(f.app) !== -1 || specs.indexOf(f.rel) !== -1
      if (!hit) continue
      if (f.guarded === "monitors" && !(monitors && specs.indexOf(f.rel) !== -1) && f.state !== "missing") continue
      res.push(f)
    }
    return res
  }
  readonly property bool skipsMonitors: !!s && s.files.some(function(f) {
    return f.guarded === "monitors" && f.state === "customized" && (view.all || view.specs.indexOf(f.app) !== -1) && !view.monitors
  })

  spacing: Style.space(12)

  GuardButton {
    kind: "link"
    fontFamily: view.fontFamily
    foreground: view.dim
    iconText: view.ui ? view.ui.backGlyph : ""
    text: view.ui ? view.ui.tr("action.cancel") : ""
    onClicked: view.ui.back()
  }

  GuardText {
    width: parent.width
    family: view.fontFamily
    font.pixelSize: Style.font.heading
    font.bold: true
    color: view.monitors ? Commons.Color.warning : view.fg
    text: {
      if (!view.ui) return ""
      if (view.monitors) return view.ui.tr("confirm.monitorsTitle")
      if (view.all) return view.ui.tr("confirm.allTitle")
      return view.ui.fmt("confirm.appTitle", view.ui.appName(view.specs[0] || ""))
    }
  }

  GuardText {
    width: parent.width
    visible: view.monitors
    family: view.fontFamily
    color: Commons.Color.warning
    text: view.ui ? view.ui.tr("confirm.monitorsText") : ""
  }

  Column {
    width: parent.width
    spacing: Style.space(2)
    Repeater {
      model: view.targets
      delegate: FileRow {
        required property var modelData
        width: view.width
        file: modelData
        ui: view.ui
        fontFamily: view.fontFamily
        fg: view.fg
        onActivated: view.ui.openFile(modelData.rel)
      }
    }
  }

  GuardText {
    width: parent.width
    visible: view.targets.length === 0
    family: view.fontFamily
    color: view.dim
    text: view.ui ? view.ui.tr("confirm.nothing") : ""
  }

  GuardText {
    width: parent.width
    family: view.fontFamily
    font.pixelSize: Style.font.caption
    color: view.dim
    text: {
      if (!view.ui) return ""
      var t = view.ui.tr("confirm.kept")
      if (view.skipsMonitors) t += " " + view.ui.tr("confirm.monitorsLeft")
      return t + " " + view.ui.tr("confirm.undo")
    }
  }

  Flow {
    width: parent.width
    spacing: Style.space(8)
    GuardButton {
      kind: "primary"
      tone: view.monitors ? Commons.Color.warning : Commons.Color.accent
      fontFamily: view.fontFamily
      enabled: view.targets.length > 0 && !!view.s && !view.s.actionBusy
      iconText: "\u{F0450}"
      text: view.ui ? view.ui.trn("confirm.button", view.targets.length) : ""
      onClicked: {
        var expect = {}
        for (let i = 0; i < view.targets.length; i++) expect[view.targets[i].rel] = view.targets[i].sha || "missing"
        if (view.monitors && view.s.fileRel === view.specs[0] && view.s.fileDoc) {
          let keep = {}
          keep[view.s.fileRel] = view.s.keepIds
          view.s.reset(view.specs, keep, expect, true)
        } else view.s.reset(view.specs, ({}), expect, false)
        view.ui.back()
      }
    }
    GuardButton {
      fontFamily: view.fontFamily
      text: view.ui ? view.ui.tr("action.cancel") : ""
      onClicked: view.ui.back()
    }
  }
}
