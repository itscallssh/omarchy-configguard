import QtQuick
import qs.Commons
import qs.Commons as Commons

// A diff, one row per line: added lines tinted with the accent, removed ones
// with the urgent color, context dimmed. Code stays left-to-right even in a
// right-to-left panel. Long diffs fold after `limit` lines.
Rectangle {
  id: block

  property var lines: []               // [{t: "+" | "-" | " " | "@" | "…", s}]
  property var ui: null
  property color fg: Commons.Color.foreground
  property string fontFamily: Style.font.family
  property int limit: 14
  property bool expanded: false

  readonly property var shown: expanded ? lines : lines.slice(0, limit)
  readonly property color dim: Qt.darker(fg, 1.45)

  width: parent ? parent.width : implicitWidth
  implicitHeight: col.implicitHeight + Style.space(12)
  radius: Style.cornerRadius
  color: Qt.rgba(0, 0, 0, 0.22)
  clip: true
  // code reads left to right in every language
  LayoutMirroring.enabled: false
  LayoutMirroring.childrenInherit: true

  Column {
    id: col
    x: Style.space(8)
    y: Style.space(6)
    width: parent.width - Style.space(16)
    spacing: 0
    Repeater {
      model: block.shown
      delegate: Rectangle {
        id: row
        required property var modelData
        width: col.width
        implicitHeight: lineText.implicitHeight + Style.space(2)
        radius: 2
        color: modelData.t === "+" ? Qt.rgba(Commons.Color.accent.r, Commons.Color.accent.g, Commons.Color.accent.b, 0.13)
            : modelData.t === "-" ? Qt.rgba(Commons.Color.urgent.r, Commons.Color.urgent.g, Commons.Color.urgent.b, 0.13)
            : "transparent"
        Text {
          id: sign
          x: Style.space(4)
          y: Style.space(1)
          width: Style.space(12)
          textFormat: Text.PlainText
          text: row.modelData.t === "@" ? "" : row.modelData.t === " " ? "" : row.modelData.t
          color: row.modelData.t === "+" ? Commons.Color.accent : row.modelData.t === "-" ? Commons.Color.urgent : block.dim
          font.family: block.fontFamily
          font.pixelSize: Style.font.caption
          font.bold: true
        }
        Text {
          id: lineText
          anchors.left: sign.right
          anchors.right: parent.right
          anchors.rightMargin: Style.space(4)
          y: Style.space(1)
          textFormat: Text.PlainText
          horizontalAlignment: Text.AlignLeft
          text: row.modelData.t === "@" ? "\u22ef" : String(row.modelData.s === undefined ? "" : row.modelData.s)
          color: row.modelData.t === "+" || row.modelData.t === "-" ? block.fg : block.dim
          font.family: block.fontFamily
          font.pixelSize: Style.font.caption
          wrapMode: Text.WrapAnywhere
          maximumLineCount: 3
          elide: Text.ElideRight
        }
      }
    }
    Item {
      width: col.width
      height: more.visible ? more.height + Style.space(2) : 0
      visible: block.lines.length > block.limit
      // the fold reads in the panel's direction again
      LayoutMirroring.enabled: block.ui ? block.ui.rtl : false
      GuardButton {
        id: more
        kind: "link"
        fontFamily: block.fontFamily
        fontSize: Style.font.caption
        foreground: block.dim
        iconText: block.ui ? block.ui.fold(block.expanded) : ""
        text: block.ui ? (block.expanded ? block.ui.tr("diff.less") : block.ui.trn("diff.more", block.lines.length - block.limit)) : ""
        onClicked: block.expanded = !block.expanded
      }
    }
  }
}
