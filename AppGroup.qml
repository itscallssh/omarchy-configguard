import QtQuick
import qs.Commons
import qs.Commons as Commons

// One app in the map: its name and how its files stand, folding open to
// the files themselves (and any of your own files beside them).
Column {
  id: group

  property var app: ({})
  property var service: null
  property var ui: null
  property string fontFamily: Style.font.family
  property color fg: Commons.Color.foreground

  readonly property var files: app.files || []
  readonly property var extras: app.extras || []
  readonly property var changed: files.filter(function(f) { return f.state === "customized" || f.state === "old-default" || f.state === "whitespace" })
  readonly property var missing: files.filter(function(f) { return f.state === "missing" })
  readonly property bool stale: files.some(function(f) { return !!f.stale })
  readonly property bool quiet: changed.length === 0 && missing.length === 0
  readonly property color dim: Qt.darker(fg, 1.45)
  property bool open: !quiet
  onQuietChanged: open = !quiet
  // files still at Omarchy's default fold away under one line
  property bool showDefaults: false
  readonly property var rest: files.filter(function(f) { return group.changed.indexOf(f) === -1 && group.missing.indexOf(f) === -1 })
  readonly property var shownFiles: quiet || showDefaults ? files : changed.concat(missing)

  spacing: Style.space(4)

  Rectangle {
    width: group.width
    implicitHeight: head.implicitHeight + Style.space(12)
    radius: Style.cornerRadius
    color: headArea.containsMouse ? Style.hoverFillFor(group.fg, Commons.Color.accent) : "transparent"
    Behavior on color { ColorAnimation { duration: Style.duration(120) } }

    Item {
      id: head
      x: Style.space(8)
      width: parent.width - Style.space(16)
      anchors.verticalCenter: parent.verticalCenter
      implicitHeight: Math.max(name.implicitHeight, summary.implicitHeight)
      Text {
        id: glyph
        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter
        width: Style.font.body + Style.space(6)
        // explicit, so the icon sits at the start edge in either direction
        horizontalAlignment: Text.AlignLeft
        textFormat: Text.PlainText
        text: group.ui ? group.ui.appGlyph(group.app.id) : ""
        color: group.quiet ? group.dim : group.stale ? Commons.Color.warning : Commons.Color.accent
        font.family: group.fontFamily
        font.pixelSize: Style.font.body
      }
      Text {
        id: name
        anchors.left: glyph.right
        anchors.verticalCenter: parent.verticalCenter
        textFormat: Text.PlainText
        text: group.ui ? group.ui.appName(group.app.id) : ""
        color: group.quiet ? group.dim : group.fg
        font.family: group.fontFamily
        font.pixelSize: Style.font.body
        font.bold: !group.quiet
      }
      Text {
        id: summary
        anchors.right: chevron.left
        anchors.rightMargin: Style.space(8)
        anchors.left: name.right
        anchors.leftMargin: Style.space(8)
        anchors.verticalCenter: parent.verticalCenter
        horizontalAlignment: Text.AlignRight
        textFormat: Text.PlainText
        elide: Text.ElideRight
        color: group.missing.length ? Commons.Color.warning : group.dim
        font.family: group.fontFamily
        font.pixelSize: Style.font.caption
        text: {
          if (!group.ui) return ""
          var bits = []
          if (group.changed.length) bits.push(group.ui.trn("count.changed", group.changed.length))
          if (group.missing.length) bits.push(group.ui.trn("count.missing", group.missing.length))
          if (group.extras.length) bits.push(group.ui.trn("count.yours", group.extras.length))
          return bits.length ? bits.join(" \u00b7 ") : group.ui.tr("group.matches")
        }
      }
      Text {
        id: chevron
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        textFormat: Text.PlainText
        text: group.ui ? group.ui.fold(group.open) : ""
        color: group.dim
        font.family: group.fontFamily
        font.pixelSize: Style.font.caption
      }
    }
    MouseArea {
      id: headArea
      anchors.fill: parent
      hoverEnabled: true
      cursorShape: Qt.PointingHandCursor
      onClicked: group.open = !group.open
    }
  }

  // indented under the app's name, from the start edge in either direction
  Item {
    width: group.width
    visible: group.open
    implicitHeight: inner.implicitHeight
    Column {
      id: inner
      anchors.left: parent.left
      anchors.leftMargin: Style.space(12)
      anchors.right: parent.right
      spacing: Style.space(2)

      Repeater {
        model: group.open ? group.shownFiles : []
        delegate: FileRow {
          required property var modelData
          width: inner.width
          file: modelData
          ui: group.ui
          fontFamily: group.fontFamily
          fg: group.fg
          onActivated: group.ui.openFile(modelData.rel)
        }
      }
      Repeater {
        model: group.open ? group.extras : []
        delegate: FileRow {
          required property var modelData
          width: inner.width
          file: ({ rel: modelData.rel, state: "extra", sha: modelData.sha })
          ui: group.ui
          fontFamily: group.fontFamily
          fg: group.fg
          extraAction: true
          onMoveAside: group.service.moveExtra(modelData.rel, modelData.sha)
        }
      }
      GuardButton {
        visible: !group.quiet && group.rest.length > 0
        kind: "link"
        fontFamily: group.fontFamily
        fontSize: Style.font.caption
        foreground: group.dim
        iconText: group.ui ? group.ui.fold(group.showDefaults) : ""
        text: group.ui ? (group.showDefaults ? group.ui.tr("group.hideDefaults") : group.ui.trn("group.moreDefaults", group.rest.length)) : ""
        onClicked: group.showDefaults = !group.showDefaults
      }
      Item {
        width: inner.width
        implicitHeight: resetApp.height + Style.space(4)
        visible: group.changed.length + group.missing.length > 0
        GuardButton {
          id: resetApp
          y: Style.space(4)
          kind: "link"
          fontFamily: group.fontFamily
          fontSize: Style.font.caption
          foreground: group.dim
          iconText: "\u{F0450}"
          text: group.ui ? group.ui.fmt("action.resetApp", group.ui.appName(group.app.id)) : ""
          onClicked: group.ui.askReset([group.app.id], false)
        }
      }
    }
  }
}
