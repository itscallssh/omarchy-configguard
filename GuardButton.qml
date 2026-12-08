import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui

// The panel's one button. Every action in Config Guard is one of three kinds,
// all the same height, padding and corner, so nothing looks out of step:
//   primary    the one thing to do next: tinted fill and a border in `tone`
//   secondary  any other action: a quiet border, no fill
//   link       inline and unboxed (Back, What's new, fold toggles); no
//              side padding, so its text lines up with the text around it
// With only an icon it is a square of the same height.
// The icon is placed by its ink, not its box: its middle sits on the middle
// of the label's capitals, and both on the middle of the button.
Rectangle {
  id: btn

  property string text: ""
  property string iconText: ""
  property string kind: "secondary"          // primary | secondary | link
  property color foreground: Commons.Color.foreground
  property color tone: Commons.Color.accent  // primary's fill and border
  property string fontFamily: Style.font.family
  property real fontSize: Style.font.body
  property bool iconSpinning: false
  property bool bold: false
  property string tooltipText: ""
  signal clicked()

  readonly property bool isLink: kind === "link"
  readonly property bool iconOnly: text === "" && iconText !== ""
  readonly property bool hot: mouse.containsMouse && enabled
  readonly property real padX: isLink || iconOnly ? 0 : Style.spacing.controlPaddingX
  readonly property real gap: Style.spacing.sm + Style.spacing.xs   // 7: icon to label

  // where the middle of the label's capitals is, measured from its top
  readonly property real capMiddle: label.baselineOffset - labelMetrics.tightBoundingRect("H").height / 2
  readonly property rect iconInk: iconMetrics.tightBoundingRect(iconText)

  implicitHeight: Style.spacing.controlHeight
  implicitWidth: iconOnly ? implicitHeight
      : padX * 2 + (iconText !== "" ? Math.ceil(iconInk.width) + gap : 0) + label.implicitWidth
  // at the start of a Column in either direction (a Row, a Flow or anchors
  // place it themselves)
  x: LayoutMirroring.enabled && parent ? parent.width - width : 0
  width: Math.min(implicitWidth, parent ? Math.max(implicitHeight, parent.width) : implicitWidth)
  height: implicitHeight

  radius: Style.cornerRadius
  color: isLink ? "transparent"
      : kind === "primary" ? Qt.rgba(tone.r, tone.g, tone.b, hot ? 0.22 : 0.12)
      : hot ? Style.hoverFillFor(foreground, Commons.Color.accent) : "transparent"
  border.width: isLink ? 0 : 1
  border.color: kind === "primary" ? Qt.rgba(tone.r, tone.g, tone.b, hot ? 0.85 : 0.55)
      : hot ? Commons.Color.accent : Qt.rgba(foreground.r, foreground.g, foreground.b, 0.22)
  opacity: enabled ? 1 : 0.5
  Behavior on color { ColorAnimation { duration: Style.duration(120) } }
  Behavior on border.color { ColorAnimation { duration: Style.duration(120) } }

  scale: mouse.pressed ? 0.97 : 1
  Behavior on scale { NumberAnimation { duration: Style.duration(160); easing.type: Easing.Bezier; easing.bezierCurve: Style.easeOut } }

  FontMetrics { id: labelMetrics; font: label.font }
  FontMetrics { id: iconMetrics; font: icon.font }

  Row {
    id: row
    x: btn.iconOnly ? 0 : btn.padX
    width: btn.width - x * 2
    height: btn.height
    spacing: btn.gap

    // the ink box of the glyph, so a glyph with side bearings still sits
    // exactly `gap` from the label
    Item {
      visible: btn.iconText !== ""
      width: btn.iconOnly ? btn.width : Math.ceil(btn.iconInk.width)
      height: btn.height
      Text {
        id: icon
        textFormat: Text.PlainText
        text: btn.iconText
        font.family: btn.fontFamily
        font.pixelSize: btn.fontSize + 2
        color: btn.isLink && btn.hot ? Commons.Color.accent : btn.foreground
        x: (parent.width - btn.iconInk.width) / 2 - btn.iconInk.x
        y: Math.round(btn.height / 2 - (baselineOffset + btn.iconInk.y + btn.iconInk.height / 2))
        // turn around the ink's middle
        transformOrigin: Item.TopLeft
        transform: Rotation {
          origin.x: btn.iconInk.x + btn.iconInk.width / 2
          origin.y: icon.baselineOffset + btn.iconInk.y + btn.iconInk.height / 2
          angle: spin.angle
        }
      }
    }
    Text {
      id: label
      textFormat: Text.PlainText
      visible: btn.text !== ""
      text: btn.text
      width: Math.max(0, Math.min(implicitWidth, row.width - (btn.iconText !== "" ? Math.ceil(btn.iconInk.width) + btn.gap : 0)))
      elide: Text.ElideRight
      y: Math.round(btn.height / 2 - btn.capMiddle)
      font.family: btn.fontFamily
      font.pixelSize: btn.fontSize
      font.bold: btn.bold
      color: btn.isLink && btn.hot ? Commons.Color.accent : btn.foreground
    }
  }

  QtObject {
    id: spin
    property real angle: 0
  }
  NumberAnimation {
    target: spin
    property: "angle"
    from: 0
    to: 360
    duration: Style.duration(900)
    loops: Animation.Infinite
    running: btn.iconSpinning && btn.visible && !Style.reduceMotion
    onRunningChanged: if (!running) spin.angle = 0
  }

  MouseArea {
    id: mouse
    anchors.fill: parent
    hoverEnabled: true
    cursorShape: btn.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
    onClicked: btn.clicked()
  }

  PanelToolTip {
    visible: btn.tooltipText !== "" && mouse.containsMouse
    text: btn.tooltipText
    fontFamily: btn.fontFamily
  }
}
