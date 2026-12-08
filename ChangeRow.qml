import QtQuick
import qs.Commons
import qs.Commons as Commons

// One change against Omarchy's default: a box to keep it, its first line,
// where it is and why it is kept by default. Click the text to see it whole.
Rectangle {
  id: row

  property var change: ({})
  property bool kept: false
  property var ui: null
  property string fontFamily: Style.font.family
  property color fg: Commons.Color.foreground
  property bool expanded: false
  signal toggled(bool on)

  readonly property color dim: Qt.darker(fg, 1.45)
  readonly property var lines: {
    var res = []
    var o = change.old || [], n = change.new || []
    for (let i = 0; i < o.length; i++) res.push({ t: "-", s: o[i] })
    for (let j = 0; j < n.length; j++) res.push({ t: "+", s: n[j] })
    return res
  }

  width: parent ? parent.width : implicitWidth
  implicitHeight: col.implicitHeight + Style.space(16)
  radius: Style.cornerRadius
  color: hover.hovered ? Style.hoverFillFor(fg, Commons.Color.accent) : Qt.rgba(fg.r, fg.g, fg.b, 0.035)
  Behavior on color { ColorAnimation { duration: Style.duration(120) } }
  HoverHandler { id: hover }

  GuardCheck {
    id: box
    anchors.left: parent.left
    anchors.leftMargin: Style.space(10)
    y: Style.space(8) + Math.round((summaryText.implicitHeight / Math.max(1, summaryText.lineCount) - height) / 2)
    checked: row.kept || !!row.change.locked
    locked: !!row.change.locked
    foreground: row.fg
    fontFamily: row.fontFamily
    onToggled: function(v) { row.toggled(v) }
  }

  Column {
    id: col
    anchors.left: box.right
    anchors.leftMargin: Style.space(10)
    anchors.right: parent.right
    anchors.rightMargin: Style.space(10)
    y: Style.space(8)
    spacing: Style.space(4)

    Text {
      id: summaryText
      width: parent.width
      textFormat: Text.PlainText
      horizontalAlignment: Text.AlignLeft
      text: row.ui ? row.ui.ltr(row.change.summary || (row.change.op === "delete" ? row.ui.tr("change.removedBlank") : "")) : ""
      color: row.kept || row.change.locked ? row.fg : Qt.darker(row.fg, 1.15)
      font.family: row.fontFamily
      font.pixelSize: Style.font.caption
      wrapMode: Text.WrapAnywhere
      maximumLineCount: 2
      elide: Text.ElideRight
      MouseArea {
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        onClicked: row.expanded = !row.expanded
      }
    }
    GuardText {
      width: parent.width
      family: row.fontFamily
      font.pixelSize: Style.font.caption
      color: row.change.why === "secret" || row.change.why === "personal" ? Commons.Color.accent
          : row.change.why === "upstream" ? Commons.Color.warning : row.dim
      text: {
        if (!row.ui) return ""
        var bits = []
        bits.push(row.ui.tr("change.op." + (row.change.op || "replace")))
        if (row.change.line) bits.push(row.ui.fmt("err.line", row.ui.num(row.change.line)))
        if (row.change.why) bits.push(row.ui.tr("why." + row.change.why))
        return bits.join("  \u00b7  ")
      }
    }
    DiffBlock {
      width: parent.width
      visible: row.expanded
      lines: row.expanded ? row.lines : []
      ui: row.ui
      fg: row.fg
      fontFamily: row.fontFamily
      limit: 12
    }
  }
}
