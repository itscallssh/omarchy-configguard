import QtQuick
import qs.Commons
import qs.Commons as Commons

// One Hyprland config error: where (file, line), what it means in plain
// words, the line itself, what changed since the last healthy version, and
// the way back. Hyprland's own words are one click away.
Rectangle {
  id: card

  property var error: ({})
  property var service: null
  property var ui: null
  property string fontFamily: Style.font.family
  property color fg: Commons.Color.foreground
  property bool showDiff: false
  property bool showRaw: false

  readonly property color dim: Qt.darker(fg, 1.45)
  readonly property bool mine: error.owner === "user" && !!error.rel
  readonly property var healthy: error.healthy || null
  readonly property var diffLines: healthy ? (healthy.diff || []) : []

  width: parent ? parent.width : implicitWidth
  implicitHeight: body.implicitHeight + Style.space(24)
  radius: Style.cornerRadius
  color: Qt.rgba(fg.r, fg.g, fg.b, 0.035)

  Rectangle {
    anchors.left: parent.left
    anchors.top: parent.top
    anchors.bottom: parent.bottom
    width: Style.space(3)
    color: Commons.Color.urgent
  }

  Column {
    id: body
    x: Style.space(12)
    y: Style.space(12)
    width: parent.width - Style.space(24)
    spacing: Style.space(8)

    Column {
      width: parent.width
      spacing: Style.space(4)
      GuardText {
        width: parent.width
        family: card.fontFamily
        font.bold: true
        text: card.ui ? card.ui.errorWhere(card.error) : ""
      }
      GuardText {
        width: parent.width
        family: card.fontFamily
        color: card.dim
        font.pixelSize: Style.font.caption
        visible: text !== ""
        text: card.mine ? card.ui.ltr("~/.config/" + card.error.rel) + (card.error.via ? "  \u00b7  " + card.ui.tr("err.via") : "") : ""
      }
    }

    GuardText {
      width: parent.width
      family: card.fontFamily
      text: card.ui ? card.ui.explainText(card.error) : ""
    }
    GuardText {
      width: parent.width
      visible: !!card.error.explain && !!card.error.explain.suggest
      family: card.fontFamily
      color: Commons.Color.accent
      text: card.ui && card.error.explain ? card.ui.fmt("err.suggest", card.ui.ltr(card.error.explain.suggest)) : ""
    }

    CodeBlock {
      width: parent.width
      visible: (card.error.code || []).length > 0
      lines: card.error.code || []
      fg: card.fg
      fontFamily: card.fontFamily
    }

    GuardText {
      width: parent.width
      family: card.fontFamily
      color: card.error.unchanged ? Commons.Color.warning : card.dim
      font.pixelSize: Style.font.caption
      visible: text !== ""
      text: card.ui ? card.ui.causeText(card.error) : ""
    }

    // what changed since the version Hyprland last read cleanly
    GuardButton {
      visible: card.diffLines.length > 0
      kind: "link"
      fontFamily: card.fontFamily
      fontSize: Style.font.caption
      bold: true
      iconText: card.ui ? card.ui.fold(card.showDiff) : ""
      text: card.ui && card.healthy ? card.ui.fmt("err.sinceHealthy", card.ui.when(card.healthy.ts)) : ""
      onClicked: card.showDiff = !card.showDiff
    }
    DiffBlock {
      width: parent.width
      visible: card.showDiff && card.diffLines.length > 0
      lines: card.diffLines
      ui: card.ui
      fg: card.fg
      fontFamily: card.fontFamily
    }

    Flow {
      width: parent.width
      spacing: Style.space(8)
      GuardButton {
        visible: !!card.healthy
        kind: "primary"
        tone: Commons.Color.urgent
        foreground: Commons.Color.urgent
        fontFamily: card.fontFamily
        enabled: !!card.service && !card.service.actionBusy
        iconText: "\u{F099B}"
        text: card.ui ? card.ui.tr("action.goBack") : ""
        onClicked: card.service.restoreHealthy(card.error.rel, card.healthy.cur)
      }
      GuardButton {
        visible: !card.healthy && !!card.error.missing && card.mine
        kind: "primary"
        tone: Commons.Color.urgent
        foreground: Commons.Color.urgent
        fontFamily: card.fontFamily
        iconText: "\u{F0670}"
        text: card.ui ? card.ui.tr("action.restoreDefault") : ""
        onClicked: card.service.reset([card.error.rel], ({}), ({}), false)
      }
      GuardButton {
        visible: card.mine && !card.error.missing
        fontFamily: card.fontFamily
        iconText: "\u{F03EB}"
        text: card.ui ? card.ui.tr("action.openAt") : ""
        onClicked: card.service.openAt(card.error.rel, card.error.line)
      }
      GuardButton {
        kind: "link"
        fontFamily: card.fontFamily
        foreground: card.dim
        iconText: card.ui ? card.ui.fold(card.showRaw) : ""
        text: card.ui ? card.ui.tr("err.hyprlandSays") : ""
        onClicked: card.showRaw = !card.showRaw
      }
    }
    Rectangle {
      width: parent.width
      visible: card.showRaw
      implicitHeight: raw.implicitHeight + Style.space(12)
      radius: Style.cornerRadius
      color: Qt.rgba(0, 0, 0, 0.22)
      LayoutMirroring.enabled: false
      LayoutMirroring.childrenInherit: true
      Text {
        id: raw
        x: Style.space(8)
        y: Style.space(6)
        width: parent.width - Style.space(16)
        textFormat: Text.PlainText
        horizontalAlignment: Text.AlignLeft
        wrapMode: Text.WrapAnywhere
        color: card.dim
        font.family: card.fontFamily
        font.pixelSize: Style.font.caption
        text: card.ui ? [card.ui.plain(card.error.raw)].concat((card.error.trace || []).map(card.ui.plain)).join("\n") : ""
      }
    }
  }
}
