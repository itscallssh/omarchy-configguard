import QtQuick
import qs.Commons
import qs.Commons as Commons

// History: every change Config Guard made, newest first, each one undoable;
// and the healthy versions kept of your Hyprland and bar config.
Column {
  id: tab

  property var service: null
  property var ui: null
  property string fontFamily: Style.font.family
  property color fg: Commons.Color.foreground

  readonly property var s: service
  readonly property var points: s ? (s.scanDoc.restore || []) : []
  readonly property var healthy: s ? (s.scanDoc.healthy || []).slice().sort(function(a, b) { return (a.current ? 1 : 0) - (b.current ? 1 : 0) }) : []
  readonly property var newest: points.filter(function(p) { return !p.undone })[0] || null
  readonly property color dim: Qt.darker(fg, 1.45)

  spacing: Style.space(16)

  Column {
    width: parent.width
    spacing: Style.space(8)
    GuardText {
      width: parent.width
      family: tab.fontFamily
      font.bold: true
      text: tab.ui ? tab.ui.tr("history.points") : ""
    }
    GuardText {
      width: parent.width
      visible: tab.points.length === 0
      family: tab.fontFamily
      font.pixelSize: Style.font.caption
      color: tab.dim
      text: tab.ui ? tab.ui.tr("history.none") : ""
    }
    Column {
      width: parent.width
      spacing: 0
      Repeater {
        model: tab.points
        delegate: Item {
          id: ev
          required property var modelData
          required property int index
          readonly property bool isNewest: tab.newest && tab.newest.id === modelData.id
          readonly property color dot: modelData.undone ? tab.dim : modelData.action === "undo" ? Commons.Color.warning : Commons.Color.accent
          function fromStart(px, w) { return LayoutMirroring.enabled ? width - px - w : px }
          width: tab.width
          implicitHeight: evCol.implicitHeight + Style.space(12)

          Rectangle {
            x: ev.fromStart(Style.space(7), width)
            y: ev.index === 0 ? Style.space(8) : 0
            width: 2
            height: ev.index === tab.points.length - 1 ? Style.space(8) : parent.height - (ev.index === 0 ? Style.space(8) : 0)
            color: Qt.rgba(tab.fg.r, tab.fg.g, tab.fg.b, 0.22)
          }
          Rectangle {
            x: ev.fromStart(Style.space(8) - width / 2, width)
            y: Style.space(4)
            width: Style.space(9)
            height: width
            radius: width / 2
            color: ev.modelData.undone ? "transparent" : ev.dot
            border.width: 1.5
            border.color: ev.dot
          }
          GuardButton {
            id: undoBtn
            anchors.right: parent.right
            y: Math.max(0, Math.round((evCol.implicitHeight - height) / 2))
            visible: ev.isNewest
            fontFamily: tab.fontFamily
            enabled: !!tab.s && !tab.s.actionBusy
            iconText: "\u{F054C}"
            text: tab.ui ? tab.ui.tr("action.undo") : ""
            onClicked: tab.s.undo(ev.modelData.id)
          }
          Column {
            id: evCol
            x: ev.fromStart(Style.space(24), width)
            width: parent.width - Style.space(24) - (undoBtn.visible ? undoBtn.width + Style.space(8) : 0)
            spacing: Style.space(4)
            GuardText {
              width: parent.width
              family: tab.fontFamily
              color: ev.modelData.undone ? tab.dim : tab.fg
              text: tab.ui ? tab.ui.when(ev.modelData.time) + "  \u00b7  " + tab.ui.tr("history.action." + (ev.modelData.action || "reset")) : ""
            }
            GuardText {
              width: parent.width
              family: tab.fontFamily
              font.pixelSize: Style.font.caption
              color: tab.dim
              maximumLineCount: 2
              elide: Text.ElideRight
              text: {
                if (!tab.ui) return ""
                var m = ev.modelData
                var line = (m.moves || m.system)
                    ? tab.ui.fmt("history.cleanLine", tab.ui.num((m.files || []).length), tab.ui.num(m.moves || 0))
                      + (m.system ? "  \u00b7  " + tab.ui.fmt("history.sysPart", tab.ui.num(m.counts && m.counts.system ? m.counts.system : 0)) : "")
                    : (m.files || []).map(function(f) { return tab.ui.ltr(f) }).join(", ")
                return line + (m.undone ? "  \u00b7  " + tab.ui.tr("history.undone") : "")
              }
            }
          }
        }
      }
    }
  }

  // healthy versions: what "go back" goes back to
  Column {
    width: parent.width
    spacing: Style.space(8)
    visible: tab.healthy.length > 0
    GuardText {
      width: parent.width
      family: tab.fontFamily
      font.bold: true
      text: tab.ui ? tab.ui.tr("history.healthy") : ""
    }
    GuardText {
      width: parent.width
      family: tab.fontFamily
      font.pixelSize: Style.font.caption
      color: tab.dim
      text: tab.ui ? tab.ui.tr("history.healthyHow") : ""
    }
    Repeater {
      model: tab.healthy
      delegate: Item {
        id: hv
        required property var modelData
        width: tab.width
        implicitHeight: Math.max(hvText.implicitHeight, backBtn.visible ? backBtn.height : 0) + Style.space(4)
        Column {
          id: hvText
          anchors.left: parent.left
          anchors.right: backBtn.visible ? backBtn.left : parent.right
          anchors.rightMargin: Style.space(8)
          anchors.verticalCenter: parent.verticalCenter
          spacing: Style.space(2)
          Item {
            width: parent.width
            implicitHeight: hvPath.implicitHeight
            Text {
              id: hvPath
              anchors.left: parent.left
              anchors.right: hvCount.left
              anchors.rightMargin: Style.space(8)
              textFormat: Text.PlainText
              elide: Text.ElideMiddle
              horizontalAlignment: Text.AlignLeft
              text: tab.ui ? tab.ui.ltr(hv.modelData.rel) : ""
              color: tab.fg
              font.family: tab.fontFamily
              font.pixelSize: Style.font.caption
            }
            Text {
              id: hvCount
              anchors.right: parent.right
              textFormat: Text.PlainText
              text: tab.ui ? tab.ui.trn("history.versions", hv.modelData.count) : ""
              color: tab.dim
              font.family: tab.fontFamily
              font.pixelSize: Style.font.caption
            }
          }
          GuardText {
            width: parent.width
            visible: !hv.modelData.current
            family: tab.fontFamily
            font.pixelSize: Style.font.caption
            color: Commons.Color.warning
            text: tab.ui ? tab.ui.fmt("history.changedSince", tab.ui.when(hv.modelData.ts)) : ""
          }
        }
        GuardButton {
          id: backBtn
          anchors.right: parent.right
          anchors.verticalCenter: parent.verticalCenter
          visible: !hv.modelData.current && hv.modelData.cur !== "missing"
          fontFamily: tab.fontFamily
          enabled: !!tab.s && !tab.s.actionBusy
          iconText: "\u{F099B}"
          text: tab.ui ? tab.ui.tr("action.goBackShort") : ""
          onClicked: tab.s.restoreHealthy(hv.modelData.rel, hv.modelData.cur)
        }
      }
    }
  }
}
