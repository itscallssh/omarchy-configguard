import QtQuick
import qs.Commons
import qs.Commons as Commons

// What the last action did, in one line, with Undo right there; or why it
// didn't happen. A reset Hyprland refused says so: nothing was changed.
Rectangle {
  id: bar

  property var service: null
  property var ui: null
  property color fg: Commons.Color.foreground
  property string fontFamily: Style.font.family

  readonly property var r: service ? service.lastResult : null
  readonly property bool working: !!service && service.actionBusy
  readonly property bool good: !!r && r.ok === true
  readonly property color tone: working ? Commons.Color.accent : good ? Commons.Color.accent : Commons.Color.urgent
  readonly property var files: r ? (r.written || r.files || (r.moved ? [r.moved] : [])) : []

  function names(list) {
    var n = (list || []).map(function(x) { return ui.fileName(x) })
    return n.length > 3 ? n.slice(0, 3).join(", ") + " +" + ui.num(n.length - 3) : n.join(", ")
  }
  function cleaned(c) {
    if (!c || !c.ok) return ""
    var w = (c.written || []).length, m = (c.moved || []).length
    return ui.fmt("result.cleaned", ui.num(w), ui.num(m))
  }
  readonly property string message: {
    if (!ui) return ""
    if (working) return ui.tr("result.working." + (service.actionKind || "reset"))
    if (!r) return ""
    if (r.kind === "system-wait") return (r.clean ? cleaned(r.clean) + "\n" : "") + ui.tr(r.undo ? "result.sysUndoWait" : "result.sysWait")
    if (r.kind === "system") {
      if (r.ok) return ui.trn("result.sysDone", r.restored || 0)
      var head = r.clean ? cleaned(r.clean) + "\n" : ""
      if (r.error === "not-cached") return head + ui.tr("result.sysNotCached")
      if (r.error === "nothing") return head + ui.tr("result.sysNothing")
      if (r.error === "cancelled") return head + ui.tr("result.sysCancelled")
    }
    if (r.ok) {
      if (r.kind === "clean") return cleaned(r)
      if (r.kind === "undo" && r.undo) return ui.tr("result.sysUndone")
      if (r.kind === "undo") return ui.fmt("result.undone", names((r.files || []).concat(Array.isArray(r.moved) ? r.moved : [])))
      if (r.kind === "healthy") return ui.fmt("result.healthy", names(r.written), ui.when(r.healthyTs))
      if (r.kind === "merge") return ui.fmt("result.merged", names(r.written))
      if (r.kind === "move") return ui.fmt("result.moved", names([r.moved]))
      if (!files.length) return ui.tr("result.nothing")
      return ui.fmt("result.reset", names(files))
    }
    if (r.error === "hyprland-refused") return ui.tr("result.refused") + (r.errors && r.errors.length ? "\n" + ui.ltr(ui.plain(r.errors[0]).replace(/^\/home\/[^\/]+\//, "~/")) : "")
    var k = "refused." + (r.error || "internal")
    var why = ui.tr(k)
    return why === k ? ui.fmt("refused.other", ui.plain(r.error || "")) : why
  }

  width: parent ? parent.width : implicitWidth
  implicitHeight: Math.max(row.implicitHeight, undoBtn.visible ? undoBtn.height : 0) + Style.space(16)
  radius: Style.cornerRadius
  color: Qt.rgba(tone.r, tone.g, tone.b, 0.08)
  border.width: 1
  border.color: Qt.rgba(tone.r, tone.g, tone.b, 0.35)

  Row {
    id: row
    x: Style.space(12)
    anchors.verticalCenter: parent.verticalCenter
    width: parent.width - Style.space(24) - (undoBtn.visible ? undoBtn.width + Style.space(8) : 0) - closeBtn.width
    spacing: Style.space(8)
    Item {
      width: Style.font.body + 2
      height: msg.implicitHeight
      GuardSpinner {
        anchors.centerIn: parent
        visible: bar.working
        running: bar.working
        family: bar.fontFamily
        color: Commons.Color.accent
      }
      Text {
        anchors.horizontalCenter: parent.horizontalCenter
        y: 0
        visible: !bar.working
        textFormat: Text.PlainText
        text: bar.good ? "\u{F012C}" : "\u{F0028}"
        color: bar.tone
        font.family: bar.fontFamily
        font.pixelSize: Style.font.body
      }
    }
    GuardText {
      id: msg
      width: row.width - Style.font.body - 2 - Style.space(8)
      family: bar.fontFamily
      color: bar.fg
      font.pixelSize: Style.font.caption
      maximumLineCount: 4
      elide: Text.ElideRight
      text: bar.message
    }
  }
  GuardButton {
    id: undoBtn
    anchors.right: closeBtn.left
    anchors.rightMargin: Style.space(4)
    anchors.verticalCenter: parent.verticalCenter
    visible: !bar.working && bar.good && !!bar.r.restore && bar.r.kind !== "system-wait" && !bar.r.undo
    fontFamily: bar.fontFamily
    iconText: "\u{F054C}"
    text: bar.ui ? bar.ui.tr("action.undo") : ""
    onClicked: if (bar.service) bar.service.undo(bar.r.restore)
  }
  GuardButton {
    id: closeBtn
    anchors.right: parent.right
    anchors.rightMargin: Style.space(4)
    anchors.verticalCenter: parent.verticalCenter
    kind: "link"
    width: Style.spacing.controlHeight
    visible: !bar.working
    fontFamily: bar.fontFamily
    foreground: Qt.darker(bar.fg, 1.45)
    iconText: "\u{F0156}"
    tooltipText: bar.ui ? bar.ui.tr("action.dismiss") : ""
    onClicked: if (bar.service) bar.service.lastResult = null
  }
}
