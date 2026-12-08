import QtQuick
import qs.Commons
import qs.Commons as Commons

// Your changes: every config Omarchy ships, grouped by app, against your
// copy. A file opens into its changes (tick the ones to keep) and what a
// reset would do; an app or everything resets after one confirming look.
Item {
  id: tab

  property var service: null
  property var ui: null
  property string fontFamily: Style.font.family
  property color fg: Commons.Color.foreground
  property string mode: "list"        // list | file | confirm | clean

  readonly property var s: service
  readonly property color dim: Qt.darker(fg, 1.45)

  implicitHeight: mode === "file" ? detail.implicitHeight : mode === "confirm" ? confirm.implicitHeight
      : mode === "clean" ? clean.implicitHeight : list.implicitHeight

  // ---------------------------------------------------------------- the map
  Column {
    id: list
    width: parent.width
    visible: tab.mode === "list"
    spacing: Style.space(12)

    // Omarchy moved a default you override
    Rectangle {
      width: parent.width
      visible: !!tab.s && tab.s.staleList.length > 0
      implicitHeight: staleCol.implicitHeight + Style.space(24)
      radius: Style.cornerRadius
      color: Qt.rgba(tab.fg.r, tab.fg.g, tab.fg.b, 0.035)
      Rectangle {
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        width: Style.space(3)
        color: Commons.Color.warning
      }
      Column {
        id: staleCol
        x: Style.space(12)
        y: Style.space(12)
        width: parent.width - Style.space(24)
        spacing: Style.space(8)
        GuardText {
          width: parent.width
          family: tab.fontFamily
          font.bold: true
          text: tab.ui ? tab.ui.tr("stale.title") : ""
        }
        GuardText {
          width: parent.width
          family: tab.fontFamily
          font.pixelSize: Style.font.caption
          color: tab.dim
          text: tab.ui ? tab.ui.tr("stale.text") : ""
        }
        Flow {
          width: parent.width
          spacing: Style.space(8)
          Repeater {
            model: tab.s ? tab.s.staleList : []
            delegate: GuardButton {
              required property var modelData
              fontFamily: tab.fontFamily
              iconText: "\u{F08AA}"
              text: tab.ui ? tab.ui.fileName(modelData) : ""
              onClicked: tab.ui.openFile(modelData)
            }
          }
        }
      }
    }

    GuardText {
      width: parent.width
      family: tab.fontFamily
      font.pixelSize: Style.font.caption
      color: tab.dim
      text: {
        if (!tab.ui || !tab.s) return ""
        var d = tab.s.scanDoc
        if (!d.ok) return tab.ui.tr("changes.noSource")
        var line = tab.ui.fmt("changes.source", tab.ui.ltr(d.sourcePath || ""))
        if (d.skelDiffers) line += " " + tab.ui.tr("changes.skelDiffers")
        return line
      }
    }

    Column {
      width: parent.width
      spacing: Style.space(4)
      Repeater {
        model: tab.s ? tab.s.scanDoc.apps || [] : []
        delegate: AppGroup {
          required property var modelData
          width: list.width
          app: modelData
          service: tab.s
          ui: tab.ui
          fontFamily: tab.fontFamily
          fg: tab.fg
        }
      }
    }

    GuardText {
      width: parent.width
      visible: !!tab.s && tab.s.scanDoc.backups > 0
      family: tab.fontFamily
      font.pixelSize: Style.font.caption
      color: tab.dim
      text: tab.ui && tab.s ? tab.ui.trn("changes.backups", tab.s.scanDoc.backups || 0) : ""
    }

    GuardButton {
      visible: !!tab.s && (tab.s.changedFiles.length + tab.s.missingFiles.length) > 0
      fontFamily: tab.fontFamily
      iconText: "\u{F0450}"
      text: tab.ui ? tab.ui.tr("action.resetAll") : ""
      onClicked: tab.ui.askReset(["all"], false)
    }

    // Full clean: everything back to a fresh Omarchy, in one step
    Rectangle {
      width: parent.width
      implicitHeight: fullCol.implicitHeight + Style.space(24)
      radius: Style.cornerRadius
      color: Qt.rgba(tab.fg.r, tab.fg.g, tab.fg.b, 0.035)
      Column {
        id: fullCol
        x: Style.space(12)
        y: Style.space(12)
        width: parent.width - Style.space(24)
        spacing: Style.space(8)
        GuardText {
          width: parent.width
          family: tab.fontFamily
          font.bold: true
          text: tab.ui ? tab.ui.tr("clean.entry.title") : ""
        }
        GuardText {
          width: parent.width
          family: tab.fontFamily
          font.pixelSize: Style.font.caption
          color: tab.dim
          text: tab.ui ? tab.ui.tr("clean.entry.text") : ""
        }
        GuardButton {
          fontFamily: tab.fontFamily
          iconText: "\u{F00E2}"
          text: tab.ui ? tab.ui.tr("clean.entry.button") : ""
          onClicked: tab.ui.openClean()
        }
      }
    }
  }

  // ---------------------------------------------------------------- one file
  FileDetail {
    id: detail
    width: parent.width
    visible: tab.mode === "file"
    service: tab.s
    ui: tab.ui
    fontFamily: tab.fontFamily
    fg: tab.fg
  }

  // ---------------------------------------------------------------- full clean
  CleanView {
    id: clean
    width: parent.width
    visible: tab.mode === "clean"
    service: tab.s
    ui: tab.ui
    fontFamily: tab.fontFamily
    fg: tab.fg
  }

  // ---------------------------------------------------------------- one more look before a bigger reset
  ConfirmReset {
    id: confirm
    width: parent.width
    visible: tab.mode === "confirm"
    service: tab.s
    ui: tab.ui
    fontFamily: tab.fontFamily
    fg: tab.fg
  }
}
