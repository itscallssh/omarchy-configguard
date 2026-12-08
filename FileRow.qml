import QtQuick
import qs.Commons
import qs.Commons as Commons

// One file in the map: its path under ~/.config and a chip for its state.
Rectangle {
  id: row

  property var file: ({})
  property var ui: null
  property string fontFamily: Style.font.family
  property color fg: Commons.Color.foreground
  property bool extraAction: false
  signal activated()
  signal moveAside()

  readonly property string st: String(file.state || "")
  readonly property bool active: st === "customized" || st === "missing" || st === "old-default" || st === "whitespace"
  readonly property bool openable: st !== "extra" && st !== "unshipped"
  readonly property color dim: Qt.darker(fg, 1.45)
  readonly property color tone: st === "missing" ? Commons.Color.warning : file.stale ? Commons.Color.warning : Commons.Color.accent

  implicitHeight: Math.max(path.implicitHeight, chip.height) + Style.space(8)
  radius: Style.cornerRadius
  color: area.containsMouse && openable ? Style.hoverFillFor(fg, Commons.Color.accent) : "transparent"
  Behavior on color { ColorAnimation { duration: Style.duration(120) } }

  Text {
    id: path
    anchors.left: parent.left
    anchors.leftMargin: Style.space(8)
    anchors.right: chip.left
    anchors.rightMargin: Style.space(8)
    anchors.verticalCenter: parent.verticalCenter
    textFormat: Text.PlainText
    elide: Text.ElideMiddle
    horizontalAlignment: Text.AlignLeft
    text: row.ui ? row.ui.ltr(row.file.rel) : ""
    color: row.active || row.st === "extra" ? row.fg : row.dim
    font.family: row.fontFamily
    font.pixelSize: Style.font.caption
  }
  GuardChip {
    id: chip
    anchors.right: moveBtn.visible ? moveBtn.left : parent.right
    anchors.rightMargin: moveBtn.visible ? Style.space(4) : Style.space(8)
    anchors.verticalCenter: parent.verticalCenter
    fontFamily: row.fontFamily
    foreground: row.active ? row.fg : row.dim
    alert: row.active
    alertColor: row.tone
    faded: !row.active && row.st !== "extra"
    glyph: row.file.guarded === "monitors" && row.active ? "\u{F0379}" : row.st === "missing" ? "\u{F0026}" : row.st === "default" ? "\u{F012C}" : row.st === "linked" ? "\u{F0339}"
         : row.st === "extra" ? "\u{F0752}" : row.st === "app-owned" ? "\u{F033E}" : row.file.stale ? "\u{F11A2}" : "\u{F03EB}"
    text: row.ui ? (row.st === "extra" ? row.ui.tr("state.extra") : row.ui.stateLabel(row.file)) : ""
  }
  GuardButton {
    id: moveBtn
    visible: row.extraAction
    anchors.right: parent.right
    anchors.verticalCenter: parent.verticalCenter
    kind: "link"
    fontFamily: row.fontFamily
    foreground: row.dim
    iconText: "\u{F0252}"
    tooltipText: row.ui ? row.ui.tr("action.moveAside") : ""
    onClicked: row.moveAside()
  }
  MouseArea {
    id: area
    anchors.fill: parent
    anchors.rightMargin: moveBtn.visible ? moveBtn.width : 0
    hoverEnabled: true
    enabled: row.openable
    cursorShape: row.openable ? Qt.PointingHandCursor : Qt.ArrowCursor
    onClicked: row.activated()
  }
}
