import QtQuick
import qs.Commons
import qs.Commons as Commons

// Health: Hyprland's errors, each explained with the way back; the shell's
// shell.json; options Hyprland calls deprecated and keys that do two things.
// When all is well, what is being kept for the day it isn't.
Column {
  id: tab

  property var service: null
  property var ui: null
  property string fontFamily: Style.font.family
  property color fg: Commons.Color.foreground

  readonly property var s: service
  readonly property var doc: s ? s.healthDoc : null
  readonly property var errors: s ? s.errors : []
  readonly property var shellDoc: doc && doc.shell ? doc.shell : ({ ok: true })
  readonly property var deprecated: doc ? (doc.deprecated || []) : []
  readonly property var duplicates: doc ? (doc.duplicates || []) : []
  readonly property string mode: doc ? String(doc.mode || "none") : "none"
  readonly property color dim: Qt.darker(fg, 1.45)

  spacing: Style.space(12)

  Repeater {
    model: tab.errors.slice(0, 6)
    delegate: ErrorCard {
      required property var modelData
      width: tab.width
      error: modelData
      service: tab.s
      ui: tab.ui
      fontFamily: tab.fontFamily
      fg: tab.fg
    }
  }

  // shell.json, by the shell's own rule
  Rectangle {
    width: tab.width
    visible: tab.shellDoc.ok === false
    implicitHeight: shellCol.implicitHeight + Style.space(24)
    radius: Style.cornerRadius
    color: Qt.rgba(tab.fg.r, tab.fg.g, tab.fg.b, 0.035)
    Rectangle {
      anchors.left: parent.left
      anchors.top: parent.top
      anchors.bottom: parent.bottom
      width: Style.space(3)
      color: Commons.Color.urgent
    }
    Column {
      id: shellCol
      x: Style.space(12)
      y: Style.space(12)
      width: parent.width - Style.space(24)
      spacing: Style.space(8)
      GuardText {
        width: parent.width
        family: tab.fontFamily
        font.bold: true
        text: tab.ui ? "shell.json" + (tab.shellDoc.line ? "  \u00b7  " + tab.ui.fmt("err.line", tab.ui.num(tab.shellDoc.line)) : "") : ""
      }
      GuardText {
        width: parent.width
        family: tab.fontFamily
        text: tab.ui ? tab.ui.tr("shell." + (tab.shellDoc.state || "parse")) : ""
      }
      CodeBlock {
        width: parent.width
        visible: (tab.shellDoc.code || []).length > 0
        lines: tab.shellDoc.code || []
        fg: tab.fg
        fontFamily: tab.fontFamily
      }
      Flow {
        width: parent.width
        spacing: Style.space(8)
        GuardButton {
          kind: "primary"
          tone: Commons.Color.urgent
          foreground: Commons.Color.urgent
          fontFamily: tab.fontFamily
          iconText: "\u{F099B}"
          text: tab.ui ? tab.ui.tr("action.goBack") : ""
          onClicked: tab.s.restoreHealthy("omarchy/shell.json", "")
        }
        GuardButton {
          visible: !!tab.shellDoc.line
          fontFamily: tab.fontFamily
          iconText: "\u{F03EB}"
          text: tab.ui ? tab.ui.tr("action.openAt") : ""
          onClicked: tab.s.openAt("omarchy/shell.json", tab.shellDoc.line)
        }
        GuardButton {
          kind: "link"
          fontFamily: tab.fontFamily
          foreground: tab.dim
          iconText: "\u{F08AA}"
          text: tab.ui ? tab.ui.tr("action.seeChanges") : ""
          onClicked: tab.ui.openFile("omarchy/shell.json")
        }
      }
    }
  }

  // warnings: they don't stop anything, but they will
  Repeater {
    model: tab.deprecated.concat(tab.duplicates)
    delegate: Rectangle {
      id: warn
      required property var modelData
      readonly property bool dup: typeof modelData === "object"
      width: tab.width
      implicitHeight: warnText.implicitHeight + Style.space(20)
      radius: Style.cornerRadius
      color: Qt.rgba(tab.fg.r, tab.fg.g, tab.fg.b, 0.035)
      Rectangle {
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        width: Style.space(3)
        color: Commons.Color.warning
      }
      GuardText {
        id: warnText
        x: Style.space(12)
        y: Style.space(10)
        width: parent.width - Style.space(24)
        family: tab.fontFamily
        font.pixelSize: Style.font.caption
        text: {
          if (!tab.ui) return ""
          var d = warn.modelData
          if (warn.dup) return tab.ui.fmt("warn.duplicate", tab.ui.ltr((d.mods ? d.mods + " + " : "") + d.key),
                                          (d.what || []).map(function(w) { return tab.ui.plain(w) || "?" }).join(" / "))
          return tab.ui.fmt("warn.deprecated", tab.ui.ltr(String(d).split(":")[0]), tab.ui.plain(String(d).split(":").slice(1).join(":").trim()))
        }
      }
    }
  }

  // all well: what's kept for the day it isn't
  Column {
    width: tab.width
    spacing: Style.space(8)
    visible: tab.errors.length === 0 && tab.shellDoc.ok !== false
    Flow {
      width: parent.width
      spacing: Style.space(8)
      GuardChip {
        fontFamily: tab.fontFamily
        foreground: tab.fg
        spinning: !!tab.s && tab.s.healthBusy
        glyph: tab.mode === "none" ? "\u{F02FD}" : "\u{F012C}"
        text: tab.ui ? (tab.mode === "none" ? tab.ui.tr("chip.hyprUnknown") : tab.ui.tr("chip.hyprOk")) : ""
        faded: tab.mode === "none"
      }
      GuardChip {
        fontFamily: tab.fontFamily
        foreground: tab.fg
        glyph: "\u{F012C}"
        text: tab.ui ? tab.ui.tr("chip.shellOk") : ""
      }
      GuardChip {
        fontFamily: tab.fontFamily
        foreground: tab.fg
        glyph: "\u{F02DA}"
        text: tab.ui && tab.s ? tab.ui.trn("chip.healthyKept", tab.s.healthyCount) : ""
        visible: !!tab.s && tab.s.healthyCount > 0
      }
    }
    GuardText {
      width: parent.width
      family: tab.fontFamily
      color: tab.dim
      font.pixelSize: Style.font.caption
      text: tab.ui ? (tab.mode === "live" ? tab.ui.tr("health.how") : tab.ui.tr("health.howOffline")) : ""
    }
  }

  // when Hyprland won't start at all
  Rectangle {
    width: tab.width
    implicitHeight: ttyCol.implicitHeight + Style.space(20)
    radius: Style.cornerRadius
    color: Qt.rgba(tab.fg.r, tab.fg.g, tab.fg.b, 0.035)
    Column {
      id: ttyCol
      x: Style.space(12)
      y: Style.space(10)
      width: parent.width - Style.space(24)
      spacing: Style.space(8)
      GuardText {
        width: parent.width
        family: tab.fontFamily
        font.pixelSize: Style.font.caption
        color: tab.dim
        text: tab.ui ? tab.ui.tr("tty.text") : ""
      }
      Item {
        width: parent.width
        implicitHeight: cmdBox.implicitHeight
        Rectangle {
          id: cmdBox
          width: Math.min(parent.width, cmdText.implicitWidth + Style.space(16))
          x: LayoutMirroring.enabled ? parent.width - width : 0
          implicitHeight: cmdText.implicitHeight + Style.space(8)
          radius: Style.cornerRadius
          color: Qt.rgba(0, 0, 0, 0.22)
          Text {
            id: cmdText
            anchors.centerIn: parent
            textFormat: Text.PlainText
            text: "config-guard"
            color: tab.fg
            font.family: tab.fontFamily
            font.pixelSize: Style.font.caption
          }
        }
      }
      GuardButton {
        fontFamily: tab.fontFamily
        iconText: tab.s && tab.s.cliInstalled ? "\u{F012C}" : "\u{F018D}"
        enabled: !!tab.s && !tab.s.cliInstalled
        text: tab.ui ? (tab.s && tab.s.cliInstalled ? tab.ui.tr("tty.installed") : tab.ui.tr("tty.install")) : ""
        onClicked: tab.s.installCli()
      }
    }
  }
}
