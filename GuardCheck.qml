import QtQuick
import qs.Commons
import qs.Commons as Commons

// A small box to tick: "keep this change". Locked boxes show a lock and
// can't be unticked (a secret, your git identity).
Item {
  id: box

  property bool checked: false
  property bool locked: false
  property color foreground: Commons.Color.foreground
  property string fontFamily: Style.font.family
  signal toggled(bool value)

  readonly property bool hot: mouse.containsMouse && !locked
  implicitWidth: Style.space(16)
  implicitHeight: Style.space(16)
  width: implicitWidth
  height: implicitHeight

  Rectangle {
    anchors.fill: parent
    radius: Math.max(2, Style.cornerRadius / 3)
    color: box.checked ? Qt.rgba(Commons.Color.accent.r, Commons.Color.accent.g, Commons.Color.accent.b, box.locked ? 0.10 : 0.22) : "transparent"
    border.width: 1
    border.color: box.checked ? Qt.rgba(Commons.Color.accent.r, Commons.Color.accent.g, Commons.Color.accent.b, box.locked ? 0.45 : 0.85)
        : box.hot ? Commons.Color.accent : Qt.rgba(box.foreground.r, box.foreground.g, box.foreground.b, 0.35)
    Behavior on color { ColorAnimation { duration: Style.duration(120) } }
    Behavior on border.color { ColorAnimation { duration: Style.duration(120) } }
  }
  Text {
    anchors.centerIn: parent
    textFormat: Text.PlainText
    text: box.locked ? "\u{F033E}" : "\u{F012C}"
    visible: box.checked || box.locked
    color: box.locked ? Qt.darker(box.foreground, 1.3) : Commons.Color.accent
    font.family: box.fontFamily
    font.pixelSize: Style.font.caption
  }
  MouseArea {
    id: mouse
    anchors.fill: parent
    anchors.margins: -Style.space(4)
    hoverEnabled: true
    cursorShape: box.locked ? Qt.ArrowCursor : Qt.PointingHandCursor
    onClicked: if (!box.locked) box.toggled(!box.checked)
  }
}
