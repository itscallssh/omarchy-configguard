import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui

// The panel. A hero card says where your config stands in one line (broken,
// a default moved, changed, all default) with the one thing to do next;
// three tabs hold the rest: Health, Your changes, History.
// Keys: Esc back/close, r check again, u undo the last change.
Item {
  id: root

  property var service: null
  property color fg: Commons.Color.foreground
  property string fontFamily: Style.font.family
  property real maxBodyHeight: Style.space(440)
  signal closeRequested()

  readonly property var s: service
  readonly property var t: service ? service.strings : null
  readonly property bool rtl: Commons.I18n.rightToLeft || LayoutMirroring.enabled

  // ---------------------------------------------------------------- strings
  function tr(k) { return t ? t.t(k) : k }
  function fmt(k) {
    var out = tr(k)
    for (let i = 1; i < arguments.length; i++) out = out.split("%" + i).join(String(arguments[i]))
    return out
  }
  function trn(k, n) { return t ? t.tn(k, n).split("%1").join(Commons.I18n.formatNumber(n)) : String(n) }
  function num(n) { return Commons.I18n.formatNumber(n) }
  function plain(x) { return service ? service.plain(x) : String(x || "") }
  // paths, code and names stay left-to-right inside Persian text
  function ltr(x) { return "\u2066" + plain(x) + "\u2069" }
  function fileName(rel) { return service ? service.fileName(rel) : String(rel || "") }
  function clock(ms) { return ms ? Qt.locale(Commons.I18n.formatLocale).toString(new Date(ms), "HH:mm") : "" }
  function when(ts) {
    if (!ts) return ""
    var d = new Date(ts * 1000)
    var today = new Date()
    var loc = Qt.locale(Commons.I18n.formatLocale)
    if (d.toDateString() === today.toDateString()) return fmt("when.today", loc.toString(d, "HH:mm"))
    return loc.toString(d, "d MMM HH:mm").replace(/ /g, "\u00a0")
  }
  function fold(open) { return open ? "\u{F0140}" : (rtl ? "\u{F0141}" : "\u{F0142}") }
  readonly property string backGlyph: rtl ? "\u{F0054}" : "\u{F004D}"
  function appName(id) { return tr("app." + id) }
  function appGlyph(id) {
    var g = { hyprland: "\u{F056E}", nightlight: "\u{F0594}", screenshare: "\u{F0118}", shell: "\u{F1513}", omarchy: "\u{F0493}",
              terminal: "\u{F018D}", tmux: "\u{F07B7}", prompt: "\u{F0734}", git: "\u{F02A2}", input: "\u{F030C}",
              browser: "\u{F059F}", btop: "\u{F0128}", audio: "\u{F057E}", apps: "\u{F0675}" }
    return g[id] || "\u{F0493}"
  }
  function stateLabel(f) {
    if (f.state === "customized") return trn("state.changes", Math.max(1, f.changes || 0))
    return tr("state." + f.state)
  }
  // the plain-language sentence for one Hyprland error
  function explainText(e) {
    var ex = e.explain || {}
    var k = "explain." + (ex.kind || "other")
    var out = tr(k)
    if (out === k) out = tr("explain.other")
    out = out.split("%1").join(ltr(ex.name || "?")).split("%2").join(ex.near ? ltr(ex.near) : "")
    return out
  }
  function causeText(e) {
    if (e.unchanged) {
      let u = s && s.healthDoc ? s.healthDoc.updated : null
      return u && u.to ? fmt("cause.update", u.what, ltr(u.to)) : tr("cause.unchanged")
    }
    if (e.healthy) return fmt("cause.edit", when(e.healthy.ts))
    if (e.owner === "omarchy") return tr("cause.omarchy")
    return ""
  }
  function errorWhere(e) {
    if (e.owner === "user" && e.rel) return ltr(fileName(e.rel)) + (e.line ? "  \u00b7  " + fmt("err.line", num(e.line)) : "")
    if (e.owner === "omarchy") return tr("err.omarchyFile") + (e.line ? "  \u00b7  " + fmt("err.line", num(e.line)) : "")
    return tr("err.unknownPlace")
  }

  // ---------------------------------------------------------------- state
  readonly property color dim: Qt.darker(fg, 1.45)
  readonly property string mood: s ? s.mood : "checking"
  readonly property color moodColor: mood === "broken" ? Commons.Color.urgent
      : mood === "stale" ? Commons.Color.warning : Commons.Color.accent
  readonly property var errors: s ? s.errors : []
  readonly property var firstError: errors.length ? errors[0] : null
  // every broken file of yours with a healthy version to go back to, once each
  readonly property var healable: {
    var seen = ({}), res = []
    for (let i = 0; i < errors.length; i++) {
      let e = errors[i]
      if (e.owner === "user" && e.rel && e.healthy && !seen[e.rel]) { seen[e.rel] = true; res.push({ rel: e.rel, cur: e.healthy.cur }) }
    }
    return res
  }

  property int tab: 0                     // 0 health, 1 your changes, 2 history
  property string changesMode: "list"     // list | file | confirm | clean
  property var confirmSpecs: []           // what the confirm step resets
  property bool confirmMonitors: false

  function showTab(i) { tab = i; flick.contentY = 0 }
  function resetView() {
    if (changesMode === "file" && s && s.fileRel) { showTab(1); return }
    if (changesMode === "clean") { showTab(1); return }
    changesMode = "list"
    showTab(mood === "broken" ? 0 : mood === "stale" || mood === "changed" ? 1 : 0)
  }
  function openView(v) {
    changesMode = "list"
    showTab(v === "changes" ? 1 : v === "history" ? 2 : 0)
  }
  function openFile(rel) {
    if (!s) return
    s.openFile(rel)
    changesMode = "file"
    showTab(1)
  }
  function openClean() {
    if (!s) return
    changesMode = "clean"
    showTab(1)
    s.cleanPreview()
  }
  function back() {
    if (tab === 1 && changesMode === "clean") { changesMode = "list"; flick.contentY = 0; return true }
    if (tab === 1 && changesMode === "confirm") { changesMode = s && s.fileRel ? "file" : "list"; flick.contentY = 0; return true }
    if (tab === 1 && changesMode === "file") { changesMode = "list"; if (s) s.closeFile(); flick.contentY = 0; return true }
    return false
  }
  // `specs`: files, app ids or "all"; monitors needs its own yes
  function askReset(specs, monitors) {
    confirmSpecs = specs
    confirmMonitors = !!monitors
    changesMode = "confirm"
    showTab(1)
  }
  Connections {
    target: root.s
    function onViewRequestsChanged() { root.openView(root.s.requestedView) }
  }

  readonly property Item focusItem: keys
  readonly property real scrollLane: bodyScrolls ? Style.space(10) : 0
  property bool bodyScrolls: false
  implicitWidth: Style.space(440)
  implicitHeight: column.implicitHeight

  // ---------------------------------------------------------------- keys
  Item {
    id: keys
    focus: true
    Keys.onPressed: function(event) {
      var k = event.key
      if (k === Qt.Key_Escape || k === Qt.Key_Backspace) {
        if (!root.back() && k === Qt.Key_Escape) root.closeRequested()
        event.accepted = true
      }
      else if (k === Qt.Key_R && root.s) { root.s.refresh(); event.accepted = true }
      else if (k === Qt.Key_U && root.s && root.s.lastRestore) { root.s.undo(); event.accepted = true }
      else if (k === Qt.Key_Down || k === Qt.Key_J) { flick.contentY = Math.min(Math.max(0, flick.contentHeight - flick.height), flick.contentY + Style.space(40)); event.accepted = true }
      else if (k === Qt.Key_Up || k === Qt.Key_K) { flick.contentY = Math.max(0, flick.contentY - Style.space(40)); event.accepted = true }
    }
  }

  Column {
    id: column
    width: parent.width
    spacing: Style.space(12)

    // ---------------------------------------------------------------- hero
    Rectangle {
      id: hero
      width: parent.width
      implicitHeight: heroCol.implicitHeight + Style.space(24)
      radius: Style.cornerRadius
      color: Qt.rgba(root.moodColor.r, root.moodColor.g, root.moodColor.b, 0.07)
      border.width: 1
      border.color: Qt.rgba(root.moodColor.r, root.moodColor.g, root.moodColor.b, 0.30)
      Behavior on color { ColorAnimation { duration: Style.duration(220) } }
      Behavior on border.color { ColorAnimation { duration: Style.duration(220) } }

      Column {
        id: heroCol
        x: Style.space(12)
        y: Style.space(12)
        width: parent.width - Style.space(24)
        spacing: Style.space(12)

        Item {
          width: parent.width
          implicitHeight: Math.max(heroGlyph.implicitHeight, heroText.implicitHeight)

          Text {
            id: heroGlyph
            anchors.left: parent.left
            anchors.top: parent.top
            textFormat: Text.PlainText
            text: root.mood === "broken" ? "\u{F0ECC}" : root.mood === "stale" ? "\u{F11A2}"
                : root.mood === "checking" ? "\u{F01E0}" : "\u{F0565}"
            color: root.moodColor
            font.family: root.fontFamily
            font.pixelSize: Style.font.displayLarge + 4
            Behavior on color { ColorAnimation { duration: Style.duration(220) } }
          }
          Column {
            id: heroText
            anchors.left: heroGlyph.right
            anchors.leftMargin: Style.space(12)
            anchors.right: parent.right
            spacing: Style.space(4)
            GuardText {
              width: parent.width
              family: root.fontFamily
              color: root.mood === "broken" || root.mood === "stale" ? root.moodColor : root.fg
              font.pixelSize: Style.font.heading
              font.bold: true
              text: {
                if (!root.s) return ""
                if (root.mood === "broken") return root.errors.length ? root.trn("hero.broken", root.errors.length) : root.tr("hero.shell")
                if (root.mood === "stale") return root.trn("hero.stale", root.s.staleList.length)
                if (root.mood === "checking") return root.tr("hero.checking")
                if (root.mood === "changed") return root.tr("hero.healthy")
                return root.tr("hero.calm")
              }
            }
            GuardText {
              width: parent.width
              family: root.fontFamily
              color: root.fg
              opacity: 0.9
              text: {
                if (!root.s) return ""
                if (root.mood === "broken") {
                  if (!root.firstError) return root.tr("hero.shellSub")
                  let places = root.errors.slice(0, 3).map(function(e) { return root.errorWhere(e) }).join("\n")
                  if (root.firstError.healthy) return places + "\n" + root.fmt("hero.brokenHealthy", root.when(root.firstError.healthy.ts))
                  return places
                }
                if (root.mood === "stale") return root.tr("hero.staleSub")
                var c = root.s.changedFiles.length, m = root.s.missingFiles.length
                if (c && m) return root.fmt("hero.changedMissing", root.trn("count.files", c), root.trn("count.missing", m))
                if (c) return root.fmt("hero.changedSub", root.trn("count.files", c))
                if (m) return root.fmt("hero.missingSub", root.trn("count.missing", m))
                return root.tr("hero.calmSub")
              }
            }
            Text {
              width: parent.width
              textFormat: Text.PlainText
              // explicit, so it follows the layout like every GuardText
              horizontalAlignment: Text.AlignLeft
              color: root.dim
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              font.bold: true
              // spaced capitals in Latin only; Persian is never spaced or upper-cased
              font.letterSpacing: root.rtl ? 0 : 1.0
              wrapMode: Text.Wrap
              maximumLineCount: 2
              elide: Text.ElideRight
              visible: text !== ""
              text: {
                if (!root.s) return ""
                var parts = []
                // isolated, so a Persian line still reads right to left
                if (root.s.scanDoc.omarchy) parts.push(root.ltr("Omarchy " + root.s.scanDoc.omarchy))
                if (root.s.checkedAt) parts.push(root.fmt("meta.checkedAt", root.clock(root.s.checkedAt)))
                var line = parts.join("  \u00b7  ")
                return root.rtl ? line : line.toUpperCase()
              }
            }
          }
        }

        Flow {
          width: parent.width
          spacing: Style.space(8)
          visible: !!root.s
          // the one thing to do next
          GuardButton {
            id: primary
            kind: "primary"
            fontFamily: root.fontFamily
            tone: root.moodColor
            foreground: root.mood === "broken" ? Commons.Color.urgent : root.fg
            enabled: !!root.s && !root.s.actionBusy
            iconText: {
              if (root.mood === "broken") return root.healable.length || (!root.firstError && root.s && root.s.shellBroken) ? "\u{F099B}" : "\u{F0349}"
              if (root.mood === "stale") return "\u{F08AA}"
              return "\u{F0450}"
            }
            iconSpinning: root.mood !== "broken" && root.mood !== "stale" && !!root.s && root.s.busy
            text: {
              if (!root.s) return ""
              if (root.mood === "broken") {
                if (root.healable.length > 1) return root.trn("action.goBackFiles", root.healable.length)
                if (root.healable.length === 1) return root.tr("action.goBack")
                if (!root.firstError && root.s.shellBroken) return root.tr("action.goBack")
                return root.tr("action.see")
              }
              if (root.mood === "stale") return root.tr("action.review")
              return root.s.busy ? root.tr("action.checking") : root.tr("action.check")
            }
            onClicked: {
              if (!root.s) return
              if (root.mood === "broken") {
                if (root.healable.length) root.s.restoreHealthyMany(root.healable)
                else if (!root.firstError && root.s.shellBroken) root.s.restoreHealthy("omarchy/shell.json", "")
                else root.showTab(0)
              } else if (root.mood === "stale") {
                if (root.s.staleList.length === 1) root.openFile(root.s.staleList[0])
                else { root.changesMode = "list"; root.showTab(1) }
              } else root.s.refresh()
            }
          }
          GuardButton {
            visible: root.mood === "broken"
            kind: "link"
            fontFamily: root.fontFamily
            foreground: root.dim
            text: root.tr("action.keepEditing")
            onClicked: { root.s.keepEditing(); root.closeRequested() }
          }
        }
      }
    }

    // ---------------------------------------------------------------- what just happened
    ResultBar {
      width: parent.width
      visible: !!root.s && (!!root.s.lastResult || root.s.actionBusy)
      service: root.s
      ui: root
      fontFamily: root.fontFamily
      fg: root.fg
    }

    // ---------------------------------------------------------------- tabs
    Item {
      width: parent.width
      implicitHeight: tabRow.implicitHeight + 2

      Row {
        id: tabRow
        anchors.left: parent.left
        spacing: Style.space(4)
        Repeater {
          id: tabRepeater
          model: [
            { label: "tab.health", glyph: "\u{F05F6}", badge: root.s ? root.errors.length + (root.s.shellBroken ? 1 : 0) : 0, tone: "bad" },
            { label: "tab.changes", glyph: "\u{F08AA}", badge: root.s ? root.s.changedFiles.length + root.s.missingFiles.length : 0, tone: root.s && root.s.staleList.length ? "warn" : "" },
            { label: "tab.history", glyph: "\u{F02DA}", badge: 0, tone: "" }
          ]
          delegate: Item {
            id: tb
            required property var modelData
            required property int index
            readonly property bool current: root.tab === index
            width: tbRow.implicitWidth + Style.space(16)
            height: tbRow.implicitHeight + Style.space(12)
            Rectangle {
              anchors.fill: parent
              radius: Style.cornerRadius
              color: tbArea.containsMouse && !tb.current ? Style.hoverFillFor(root.fg, Commons.Color.accent) : "transparent"
              Behavior on color { ColorAnimation { duration: Style.duration(120) } }
            }
            Row {
              id: tbRow
              anchors.centerIn: parent
              spacing: Style.space(6)
              Text {
                textFormat: Text.PlainText
                anchors.verticalCenter: parent.verticalCenter
                text: tb.modelData.glyph
                color: tb.current ? Commons.Color.accent : root.dim
                font.family: root.fontFamily
                font.pixelSize: Style.font.body
              }
              Text {
                textFormat: Text.PlainText
                anchors.verticalCenter: parent.verticalCenter
                text: root.tr(tb.modelData.label)
                color: tb.current ? root.fg : root.dim
                font.family: root.fontFamily
                font.pixelSize: Style.font.body
                font.bold: tb.current
              }
              Rectangle {
                visible: tb.modelData.badge > 0
                anchors.verticalCenter: parent.verticalCenter
                width: Math.max(height, badgeText.implicitWidth + Style.space(8))
                height: badgeText.implicitHeight + Style.space(2)
                radius: height / 2
                color: tb.modelData.tone === "bad" ? Commons.Color.urgent : tb.modelData.tone === "warn" ? Commons.Color.warning : Qt.rgba(root.fg.r, root.fg.g, root.fg.b, 0.18)
                Text {
                  id: badgeText
                  textFormat: Text.PlainText
                  anchors.centerIn: parent
                  text: root.num(tb.modelData.badge)
                  color: tb.modelData.tone ? Commons.Color.background : root.fg
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.caption
                  font.bold: true
                }
              }
            }
            MouseArea {
              id: tbArea
              anchors.fill: parent
              hoverEnabled: true
              cursorShape: Qt.PointingHandCursor
              onClicked: {
                if (tb.index === 1 && root.tab === 1) { root.changesMode = "list"; if (root.s) root.s.closeFile() }
                root.showTab(tb.index)
              }
            }
          }
        }
      }
      Rectangle {
        anchors.bottom: parent.bottom
        width: parent.width
        height: 1
        color: Qt.rgba(root.fg.r, root.fg.g, root.fg.b, 0.12)
      }
      Rectangle {
        id: marker
        anchors.bottom: parent.bottom
        height: 2
        color: Commons.Color.accent
        readonly property Item target: tabRepeater.count > root.tab ? tabRepeater.itemAt(root.tab) : null
        x: target ? tabRow.x + target.x : 0
        width: target ? target.width : 0
        Behavior on x { NumberAnimation { duration: Style.duration(200); easing.type: Easing.Bezier; easing.bezierCurve: Style.easeOut } }
        Behavior on width { NumberAnimation { duration: Style.duration(200); easing.type: Easing.Bezier; easing.bezierCurve: Style.easeOut } }
      }
    }

    // ---------------------------------------------------------------- the tab's content, scrolling inside
    Item {
      width: parent.width
      implicitHeight: Math.min(current.implicitHeight, root.maxBodyHeight)
      height: implicitHeight
      readonly property Item current: root.tab === 0 ? healthTab : root.tab === 1 ? changesTab : historyTab
      readonly property bool overflows: current.implicitHeight > root.maxBodyHeight
      onOverflowsChanged: root.bodyScrolls = overflows
      Component.onCompleted: root.bodyScrolls = overflows

      Flickable {
        id: flick
        anchors.fill: parent
        clip: true
        contentWidth: width
        readonly property real contentRoom: width - root.scrollLane
        contentHeight: parent.current.implicitHeight
        boundsBehavior: Flickable.StopAtBounds
        interactive: contentHeight > height

        HealthTab {
          id: healthTab
          x: root.rtl ? root.scrollLane : 0
          width: flick.contentRoom
          visible: root.tab === 0
          service: root.s
          ui: root
          fontFamily: root.fontFamily
          fg: root.fg
        }
        ChangesTab {
          id: changesTab
          x: root.rtl ? root.scrollLane : 0
          width: flick.contentRoom
          visible: root.tab === 1
          mode: root.changesMode
          service: root.s
          ui: root
          fontFamily: root.fontFamily
          fg: root.fg
        }
        HistoryTab {
          id: historyTab
          x: root.rtl ? root.scrollLane : 0
          width: flick.contentRoom
          visible: root.tab === 2
          service: root.s
          ui: root
          fontFamily: root.fontFamily
          fg: root.fg
        }
      }
      WheelScroll { flickable: flick }
      Rectangle {
        anchors.right: parent.right
        width: Style.space(3)
        radius: width / 2
        visible: flick.contentHeight > flick.height
        color: Qt.rgba(root.fg.r, root.fg.g, root.fg.b, 0.25)
        height: Math.max(Style.space(20), flick.height * flick.height / Math.max(1, flick.contentHeight))
        y: (flick.height - height) * (flick.contentY / Math.max(1, flick.contentHeight - flick.height))
      }
    }
  }
}
