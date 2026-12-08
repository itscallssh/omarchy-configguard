import QtQuick
import qs.Commons
import qs.Commons as Commons

// A few lines of a file with their numbers, the line Hyprland named marked.
// Left-to-right in every language.
Rectangle {
  id: block

  property var lines: []               // [{n, s, hit}]
  property color fg: Commons.Color.foreground
  property string fontFamily: Style.font.family

  readonly property color dim: Qt.darker(fg, 1.45)
  readonly property int digits: lines.length ? String(lines[lines.length - 1].n).length : 1

  width: parent ? parent.width : implicitWidth
  implicitHeight: col.implicitHeight + Style.space(12)
  radius: Style.cornerRadius
  color: Qt.rgba(0, 0, 0, 0.22)
  clip: true
  LayoutMirroring.enabled: false
  LayoutMirroring.childrenInherit: true

  FontMetrics { id: fm; font.family: block.fontFamily; font.pixelSize: Style.font.caption }

  Column {
    id: col
    x: Style.space(8)
    y: Style.space(6)
    width: parent.width - Style.space(16)
    Repeater {
      model: block.lines
      delegate: Rectangle {
        id: row
        required property var modelData
        width: col.width
        implicitHeight: code.implicitHeight + Style.space(2)
        radius: 2
        color: modelData.hit ? Qt.rgba(Commons.Color.urgent.r, Commons.Color.urgent.g, Commons.Color.urgent.b, 0.16) : "transparent"
        Text {
          id: num
          x: Style.space(4)
          y: Style.space(1)
          width: fm.advanceWidth("0") * block.digits
          textFormat: Text.PlainText
          horizontalAlignment: Text.AlignRight
          text: String(row.modelData.n)
          color: row.modelData.hit ? Commons.Color.urgent : block.dim
          font.family: block.fontFamily
          font.pixelSize: Style.font.caption
          font.bold: !!row.modelData.hit
        }
        Text {
          id: code
          anchors.left: num.right
          anchors.leftMargin: Style.space(8)
          anchors.right: parent.right
          anchors.rightMargin: Style.space(4)
          y: Style.space(1)
          textFormat: Text.PlainText
          horizontalAlignment: Text.AlignLeft
          text: String(row.modelData.s === undefined ? "" : row.modelData.s)
          color: row.modelData.hit ? block.fg : Qt.darker(block.fg, 1.2)
          font.family: block.fontFamily
          font.pixelSize: Style.font.caption
          wrapMode: Text.WrapAnywhere
          maximumLineCount: 2
          elide: Text.ElideRight
        }
      }
    }
  }
}
