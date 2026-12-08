import QtQuick
import qs.Commons
import qs.Commons as Commons

// One file: how it differs from Omarchy's default, change by change. Tick
// the changes to keep; the diff below always shows what the reset would do
// with exactly those ticks. Secrets and your git identity are always kept.
Column {
  id: view

  property var service: null
  property var ui: null
  property string fontFamily: Style.font.family
  property color fg: Commons.Color.foreground

  readonly property var s: service
  readonly property var doc: s ? s.fileDoc : null
  readonly property var file: doc ? doc.file : null
  readonly property string rel: s ? s.fileRel : ""
  readonly property var changes: doc ? (doc.changes || []) : []
  readonly property var three: doc ? doc.three : null
  readonly property var plan: s ? s.previewDoc : null
  readonly property int keptCount: s ? s.keepIds.filter(function(id) { return view.changes.some(function(c) { return c.id === id }) }).length : 0
  readonly property bool resettable: !!file && (file.state === "customized" || file.state === "missing" || file.state === "old-default" || file.state === "whitespace")
  readonly property bool guarded: !!file && file.guarded === "monitors"
  readonly property color dim: Qt.darker(fg, 1.45)

  spacing: Style.space(12)

  GuardButton {
    kind: "link"
    fontFamily: view.fontFamily
    foreground: view.dim
    iconText: view.ui ? view.ui.backGlyph : ""
    text: view.ui ? view.ui.tr("tab.changes") : ""
    onClicked: view.ui.back()
  }

  // the file and its state
  Column {
    width: parent.width
    spacing: Style.space(4)
    GuardText {
      width: parent.width
      family: view.fontFamily
      font.bold: true
      text: view.ui ? view.ui.ltr("~/.config/" + view.rel) : ""
    }
    Flow {
      width: parent.width
      spacing: Style.space(8)
      visible: !!view.file
      GuardChip {
        fontFamily: view.fontFamily
        foreground: view.fg
        spinning: !!view.s && view.s.fileBusy && !view.file
        alert: view.resettable
        // the third chip says Omarchy moved the default, so this one only counts your changes
        alertColor: view.file && view.file.state === "missing" ? Commons.Color.warning : Commons.Color.accent
        glyph: !view.file ? "" : view.file.state === "default" ? "\u{F012C}" : view.file.state === "missing" ? "\u{F0026}" : "\u{F03EB}"
        text: view.ui && view.file ? view.ui.stateLabel(view.file) : ""
      }
      GuardChip {
        visible: !!view.file && view.file.state === "customized"
        fontFamily: view.fontFamily
        foreground: view.fg
        glyph: "\u{F08AA}"
        text: view.file ? "\u2066+" + view.ui.num(view.file.added) + " \u2212" + view.ui.num(view.file.removed) + "\u2069" : ""
      }
      GuardChip {
        visible: !!view.file && !!view.file.stale
        fontFamily: view.fontFamily
        foreground: view.fg
        alert: true
        alertColor: Commons.Color.warning
        glyph: "\u{F11A2}"
        text: view.ui ? view.ui.tr("chip.defaultMoved") : ""
      }
    }
  }

  // why this file is special
  GuardText {
    width: parent.width
    visible: text !== ""
    family: view.fontFamily
    font.pixelSize: Style.font.caption
    color: view.guarded ? Commons.Color.warning : view.dim
    text: {
      if (!view.ui || !view.file) return ""
      if (view.guarded) return view.ui.tr("note.monitors")
      if (view.file.state === "linked") return view.ui.tr("note.linked")
      if (view.file.state === "app-owned") return view.ui.tr("note.appOwned")
      if (view.file.state === "missing") return view.ui.tr("note.missing")
      if (view.file.state === "old-default") return view.ui.tr("note.oldDefault")
      if (view.file.state === "whitespace") return view.ui.tr("note.whitespace")
      if (view.file.state === "default") return view.ui.tr("note.default")
      if (view.file.note === "theme") return view.ui.tr("note.theme")
      if (view.rel === "omarchy/shell.json") return view.ui.tr("note.shell")
      return ""
    }
  }

  // Omarchy moved the default since your copy: its change, next to yours
  Rectangle {
    width: parent.width
    visible: !!view.three
    implicitHeight: threeCol.implicitHeight + Style.space(24)
    radius: Style.cornerRadius
    color: Qt.rgba(view.fg.r, view.fg.g, view.fg.b, 0.035)
    Rectangle {
      anchors.left: parent.left
      anchors.top: parent.top
      anchors.bottom: parent.bottom
      width: Style.space(3)
      color: Commons.Color.warning
    }
    Column {
      id: threeCol
      x: Style.space(12)
      y: Style.space(12)
      width: parent.width - Style.space(24)
      spacing: Style.space(8)
      GuardText {
        width: parent.width
        family: view.fontFamily
        font.bold: true
        text: view.ui && view.three ? view.ui.fmt("three.title", view.ui.ltr(view.three.base)) : ""
      }
      GuardText {
        width: parent.width
        family: view.fontFamily
        font.pixelSize: Style.font.caption
        color: view.dim
        text: view.ui ? view.ui.tr("three.omarchy") : ""
      }
      DiffBlock {
        width: parent.width
        lines: view.three ? view.three.omarchy || [] : []
        ui: view.ui
        fg: view.fg
        fontFamily: view.fontFamily
        limit: 10
      }
      GuardText {
        width: parent.width
        family: view.fontFamily
        font.pixelSize: Style.font.caption
        color: view.three && view.three.mergeable ? view.dim : Commons.Color.warning
        text: !view.ui || !view.three ? "" : view.three.mergeable ? view.ui.tr("three.mergeable")
            : view.three.conflicts > 0 ? view.ui.tr("three.conflicts") : view.ui.tr("three.noTool")
      }
      GuardButton {
        visible: !!view.three && view.three.mergeable
        kind: "primary"
        tone: Commons.Color.warning
        fontFamily: view.fontFamily
        enabled: !!view.s && !view.s.actionBusy
        iconText: "\u{F0F5C}"
        text: view.ui ? view.ui.tr("action.merge") : ""
        onClicked: view.s.mergeUpdate(view.rel, view.file.sha)
      }
    }
  }

  // your changes, each to keep or reset
  Column {
    width: parent.width
    spacing: Style.space(8)
    visible: view.changes.length > 0

    Item {
      width: parent.width
      implicitHeight: Math.max(changesHead.implicitHeight, keepNone.height)
      GuardText {
        id: changesHead
        anchors.left: parent.left
        anchors.right: keepNone.left
        anchors.rightMargin: Style.space(8)
        anchors.verticalCenter: parent.verticalCenter
        family: view.fontFamily
        font.bold: true
        text: view.ui ? view.ui.trn("file.changes", Math.max(1, view.changes.filter(function(c) { return c.why !== "upstream" }).length)) : ""
      }
      GuardButton {
        id: keepNone
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        kind: "link"
        fontFamily: view.fontFamily
        fontSize: Style.font.caption
        foreground: view.dim
        visible: view.keptCount > view.changes.filter(function(c) { return c.locked }).length
        text: view.ui ? view.ui.tr("file.keepNone") : ""
        onClicked: view.s.keepNone()
      }
    }
    GuardText {
      width: parent.width
      family: view.fontFamily
      font.pixelSize: Style.font.caption
      color: view.dim
      text: view.ui ? (view.doc && view.doc.grouped === false && view.file && view.file.fmt === "lua" ? view.ui.tr("file.howLines") : view.ui.tr("file.how")) : ""
    }

    Repeater {
      model: view.changes.slice(0, 40)
      delegate: ChangeRow {
        required property var modelData
        width: view.width
        change: modelData
        kept: !!view.s && view.s.keepIds.indexOf(modelData.id) !== -1
        ui: view.ui
        fontFamily: view.fontFamily
        fg: view.fg
        onToggled: function(on) { view.s.setKeep(modelData.id, on) }
      }
    }
  }

  // what the reset does, with these ticks
  Column {
    width: parent.width
    spacing: Style.space(8)
    visible: view.resettable
    Row {
      spacing: Style.space(8)
      GuardSpinner {
        visible: !!view.s && view.s.previewBusy
        running: visible
        family: view.fontFamily
        color: view.dim
        font.pixelSize: Style.font.caption
        anchors.verticalCenter: parent.verticalCenter
      }
      GuardText {
        family: view.fontFamily
        font.bold: true
        text: view.ui ? view.ui.tr("file.after") : ""
      }
    }
    GuardText {
      width: parent.width
      visible: !!view.plan && !!view.plan.skip
      family: view.fontFamily
      font.pixelSize: Style.font.caption
      color: Commons.Color.warning
      text: view.ui && view.plan && view.plan.skip ? view.ui.tr("skip." + view.plan.skip) : ""
    }
    DiffBlock {
      width: parent.width
      visible: !!view.plan && (view.plan.diff || []).length > 0
      lines: view.plan ? view.plan.diff || [] : []
      ui: view.ui
      fg: view.fg
      fontFamily: view.fontFamily
    }
  }

  Flow {
    width: parent.width
    spacing: Style.space(8)
    visible: !!view.file
    GuardButton {
      visible: view.resettable
      kind: "primary"
      tone: view.guarded ? Commons.Color.warning : Commons.Color.accent
      fontFamily: view.fontFamily
      enabled: !!view.s && !view.s.actionBusy && !view.s.previewBusy && !!view.plan && !view.plan.skip
      iconText: view.file && view.file.state === "missing" ? "\u{F0670}" : "\u{F0450}"
      text: !view.ui || !view.file ? "" : view.file.state === "missing" ? view.ui.tr("action.restoreDefault")
          : view.keptCount > 0 ? view.ui.trn("action.resetKeeping", view.keptCount) : view.ui.tr("action.resetFile")
      onClicked: {
        if (view.guarded && view.file.state !== "missing") view.ui.askReset([view.rel], true)
        else view.s.resetFile(false)
      }
    }
    GuardButton {
      visible: !!view.file && view.file.state !== "missing" && view.file.state !== "linked"
      fontFamily: view.fontFamily
      iconText: "\u{F03EB}"
      text: view.ui ? view.ui.tr("action.open") : ""
      onClicked: view.s.openAt(view.rel, view.changes.length ? view.changes[0].line : 1)
    }
  }

  // the whole diff against the default, folded
  Column {
    id: fullDiff
    property bool showAll: false
    width: parent.width
    spacing: Style.space(8)
    visible: !!view.doc && (view.doc.diff || []).length > 0 && !!view.file && view.file.state !== "missing"
    GuardButton {
      kind: "link"
      fontFamily: view.fontFamily
      fontSize: Style.font.caption
      bold: true
      foreground: view.dim
      iconText: view.ui ? view.ui.fold(fullDiff.showAll) : ""
      text: view.ui ? view.ui.tr("file.fullDiff") : ""
      onClicked: fullDiff.showAll = !fullDiff.showAll
    }
    DiffBlock {
      width: parent.width
      visible: fullDiff.showAll
      lines: view.doc ? view.doc.diff || [] : []
      ui: view.ui
      fg: view.fg
      fontFamily: view.fontFamily
      limit: 30
    }
  }
}
