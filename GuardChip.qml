import QtQuick
import qs.Commons
import qs.Commons as Commons

// A small pill: a mark (a glyph, or a turning spinner while `spinning`) and
// a caption. Every state in the panel (changed, missing, healthy, a warning)
// uses the same one, so every chip has one height and one padding.
Rectangle {
  id: chip

  property string glyph: ""
  property string text: ""
  property color foreground: Commons.Color.foreground
  property bool alert: false       // filled and outlined in `alertColor`
  property color alertColor: Commons.Color.urgent
  property bool spinning: false
  property bool faded: false
  property string fontFamily: Style.font.family

  readonly property color tone: alert ? alertColor : foreground
  readonly property real padX: Style.spacing.lg     // 8
  readonly property real markSize: Style.font.caption + Style.spacing.xxs

  implicitHeight: Style.space(22)
  implicitWidth: padX * 2 + markSize + Style.spacing.sm + label.implicitWidth
  height: implicitHeight
  width: implicitWidth
  radius: height / 2
  color: alert ? Qt.rgba(alertColor.r, alertColor.g, alertColor.b, 0.10) : "transparent"
  border.width: 1
  border.color: alert ? alertColor : Qt.rgba(foreground.r, foreground.g, foreground.b, spinning ? 0.10 : 0.20)
  opacity: faded && !spinning ? 0.55 : 1
  Behavior on border.color { ColorAnimation { duration: Style.duration(220) } }

  Row {
    x: chip.padX
    height: parent.height
    spacing: Style.spacing.sm

    Item {
      width: chip.markSize
      height: parent.height
      GuardSpinner {
        anchors.centerIn: parent
        running: chip.spinning
        opacity: chip.spinning ? 1 : 0
        family: chip.fontFamily
        color: Qt.darker(chip.foreground, 1.3)
        font.pixelSize: Style.font.caption
        Behavior on opacity { NumberAnimation { duration: Style.duration(160); easing.type: Easing.OutCubic } }
      }
      Text {
        textFormat: Text.PlainText
        anchors.centerIn: parent
        text: chip.glyph
        color: chip.tone
        font.family: chip.fontFamily
        font.pixelSize: Style.font.caption
        opacity: chip.spinning ? 0 : 1
        scale: chip.spinning ? 0.4 : 1
        Behavior on opacity { NumberAnimation { duration: Style.duration(200); easing.type: Easing.OutCubic } }
        Behavior on scale { NumberAnimation { duration: Style.duration(200); easing.type: Easing.OutCubic } }
      }
    }
    Text {
      id: label
      textFormat: Text.PlainText
      anchors.verticalCenter: parent.verticalCenter
      text: chip.text
      color: chip.spinning ? Qt.darker(chip.foreground, 1.3) : chip.tone
      font.family: chip.fontFamily
      font.pixelSize: Style.font.caption
    }
  }
}
