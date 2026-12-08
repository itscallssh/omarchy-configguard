import QtQuick
import qs.Commons
import qs.Commons as Commons

// Full clean: back to a fresh Omarchy in one step. Each group has its own
// tick and shows what it will do before anything happens; system files are
// a separate, unticked choice that opens a terminal for sudo. One Undo puts
// everything back.
Column {
  id: view

  property var service: null
  property var ui: null
  property string fontFamily: Style.font.family
  property color fg: Commons.Color.foreground

  readonly property var s: service
  readonly property var doc: s ? s.cleanDoc : null
  readonly property color dim: Qt.darker(fg, 1.45)
  readonly property int total: (doc ? doc.total || 0 : 0) + (s ? s.systemCount : 0)
  property bool confirming: false
  property var openGroups: ({})

  function groupOf(id) {
    var gs = doc ? doc.groups || [] : []
    for (let i = 0; i < gs.length; i++) if (gs[i].id === id) return gs[i]
    return null
  }
  function ticked(id) { return !!s && s.cleanGroups.indexOf(id) !== -1 }
  function toggleOpen(id) { var o = Object.assign({}, openGroups); o[id] = !o[id]; openGroups = o }
  function itemLine(it) {
    var where = it.area === "local" ? "~/.local/" : it.area === "dev" ? "" : "~/.config/"
    var name = it.plugin ? it.plugin.name : it.rel
    var verb = it.op === "move" ? (it.plugin ? "clean.verb.disable" : it.why === "toggle-on" ? "clean.verb.off" : "clean.verb.move")
        : it.state === "missing" ? "clean.verb.restore" : "clean.verb.reset"
    return ui.tr(verb) + "  " + ui.ltr(it.plugin ? name : where + name)
  }
  function keptLine() {
    var sk = doc ? doc.skipped || [] : []
    if (!sk.length) return ""
    return ui.tr("clean.kept") + " " + sk.slice(0, 4).map(function(x) {
      return ui.ltr(ui.fileName(x.rel)) + " (" + ui.tr("clean.why." + x.why) + ")"
    }).join(ui.tr("list.sep")) + (sk.length > 4 ? " +" + ui.num(sk.length - 4) : "")
  }
  function aloneLine() {
    var ls = doc ? doc.listed || ({}) : ({})
    var parts = []
    if ((ls.apps || []).length) parts.push(ui.trn("clean.alone.apps", ls.apps.length))
    if ((ls.bin || []).length) parts.push(ui.trn("clean.alone.bin", ls.bin.length))
    if ((ls.toggles || []).length) parts.push(ui.trn("clean.alone.toggles", ls.toggles.length))
    if (ls.state) parts.push(ui.tr("clean.alone.state"))
    return parts.length ? ui.tr("clean.alone") + " " + parts.join(ui.tr("list.sep")) : ""
  }

  spacing: Style.space(12)

  GuardButton {
    kind: "link"
    fontFamily: view.fontFamily
    foreground: view.dim
    iconText: view.ui ? view.ui.backGlyph : ""
    text: view.ui ? view.ui.tr("action.back") : ""
    onClicked: view.ui.back()
  }

  Column {
    width: parent.width
    spacing: Style.space(4)
    GuardText {
      width: parent.width
      family: view.fontFamily
      font.pixelSize: Style.font.heading
      font.bold: true
      text: view.ui ? view.ui.tr("clean.title") : ""
    }
    GuardText {
      width: parent.width
      family: view.fontFamily
      font.pixelSize: Style.font.caption
      color: view.dim
      text: view.ui ? view.ui.tr("clean.sub") : ""
    }
  }

  GuardChip {
    visible: !!view.s && view.s.cleanBusy && !view.doc
    spinning: true
    fontFamily: view.fontFamily
    foreground: view.fg
    text: view.ui ? view.ui.tr("clean.looking") : ""
  }

  // ---------------------------------------------------------------- the groups
  Column {
    width: parent.width
    spacing: Style.space(2)
    visible: !!view.doc
    Repeater {
      model: view.s ? view.s.cleanGroupIds : []
      delegate: Rectangle {
        id: row
        required property var modelData
        readonly property var g: view.groupOf(modelData)
        readonly property bool on: view.ticked(modelData)
        readonly property int count: g ? g.count : 0
        readonly property bool open: !!view.openGroups[modelData]
        width: view.width
        implicitHeight: rowCol.implicitHeight + Style.space(12)
        radius: Style.cornerRadius
        color: headArea.containsMouse ? Style.hoverFillFor(view.fg, Commons.Color.accent) : "transparent"
        Behavior on color { ColorAnimation { duration: Style.duration(120) } }

        Column {
          id: rowCol
          x: Style.space(8)
          y: Style.space(6)
          width: parent.width - Style.space(16)
          spacing: Style.space(4)
          Item {
            width: parent.width
            implicitHeight: Math.max(tick.height, title.implicitHeight)
            GuardCheck {
              id: tick
              anchors.left: parent.left
              anchors.verticalCenter: parent.verticalCenter
              checked: row.on
              foreground: view.fg
              fontFamily: view.fontFamily
              onToggled: function(value) { if (view.s) view.s.setCleanGroup(row.modelData, value) }
            }
            GuardText {
              id: title
              anchors.left: tick.right
              anchors.leftMargin: Style.space(8)
              anchors.right: countText.left
              anchors.rightMargin: Style.space(8)
              anchors.verticalCenter: parent.verticalCenter
              family: view.fontFamily
              font.bold: row.on && row.count > 0
              color: row.count > 0 ? view.fg : view.dim
              elide: Text.ElideRight
              maximumLineCount: 1
              text: view.ui ? view.ui.tr("clean.g." + row.modelData) : ""
            }
            Text {
              id: countText
              anchors.right: chevron.left
              anchors.rightMargin: Style.space(6)
              anchors.verticalCenter: parent.verticalCenter
              textFormat: Text.PlainText
              horizontalAlignment: Text.AlignRight
              color: row.count > 0 && row.on ? Commons.Color.accent : view.dim
              font.family: view.fontFamily
              font.pixelSize: Style.font.caption
              font.bold: row.count > 0 && row.on
              text: view.ui ? (row.count > 0 ? view.ui.num(row.count) : view.ui.tr("clean.none")) : ""
            }
            Text {
              id: chevron
              anchors.right: parent.right
              anchors.verticalCenter: parent.verticalCenter
              width: Style.font.body
              horizontalAlignment: Text.AlignRight
              textFormat: Text.PlainText
              visible: row.count > 0
              text: view.ui ? view.ui.fold(row.open) : ""
              color: view.dim
              font.family: view.fontFamily
              font.pixelSize: Style.font.body
            }
            MouseArea {
              id: headArea
              anchors.fill: parent
              anchors.leftMargin: tick.width + Style.space(4)
              hoverEnabled: true
              cursorShape: row.count > 0 ? Qt.PointingHandCursor : Qt.ArrowCursor
              onClicked: if (row.count > 0) view.toggleOpen(row.modelData)
            }
          }
          GuardText {
            x: tick.width + Style.space(8)
            width: parent.width - x
            family: view.fontFamily
            font.pixelSize: Style.font.caption
            color: view.dim
            text: view.ui ? view.ui.tr("clean.d." + row.modelData) : ""
          }
          Column {
            x: tick.width + Style.space(8)
            width: parent.width - x
            visible: row.open && row.count > 0
            spacing: Style.space(2)
            Repeater {
              model: row.open && row.g ? row.g.items.slice(0, 8) : []
              delegate: GuardText {
                required property var modelData
                width: parent.width
                family: view.fontFamily
                font.pixelSize: Style.font.caption
                color: view.fg
                opacity: row.on ? 0.9 : 0.5
                maximumLineCount: 1
                elide: Text.ElideMiddle
                text: view.ui ? view.itemLine(modelData) : ""
              }
            }
            GuardText {
              width: parent.width
              visible: row.count > 8
              family: view.fontFamily
              font.pixelSize: Style.font.caption
              color: view.dim
              text: view.ui ? view.ui.trn("clean.more", Math.max(0, row.count - 8)) : ""
            }
          }
        }
      }
    }
  }

  GuardText {
    width: parent.width
    visible: !!view.doc && !!view.doc.shell
    family: view.fontFamily
    font.pixelSize: Style.font.caption
    color: view.dim
    text: {
      if (!view.ui || !view.doc || !view.doc.shell) return ""
      var n = (view.doc.shell.removed || []).length
      return n ? view.ui.trn("clean.shellPlugins", n) : view.ui.tr("clean.shell")
    }
  }
  GuardText {
    width: parent.width
    visible: text !== ""
    family: view.fontFamily
    font.pixelSize: Style.font.caption
    color: view.dim
    text: view.ui && view.doc ? view.keptLine() : ""
  }
  GuardText {
    width: parent.width
    visible: text !== ""
    family: view.fontFamily
    font.pixelSize: Style.font.caption
    color: view.dim
    text: view.ui && view.doc ? view.aloneLine() : ""
  }

  // ---------------------------------------------------------------- system files (needs sudo)
  Rectangle {
    width: parent.width
    implicitHeight: sysCol.implicitHeight + Style.space(24)
    radius: Style.cornerRadius
    color: Qt.rgba(view.fg.r, view.fg.g, view.fg.b, 0.035)
    border.width: 1
    border.color: view.s && view.s.systemOn ? Qt.rgba(Commons.Color.warning.r, Commons.Color.warning.g, Commons.Color.warning.b, 0.45)
                                             : Qt.rgba(view.fg.r, view.fg.g, view.fg.b, 0.10)
    Behavior on border.color { ColorAnimation { duration: Style.duration(160) } }

    Column {
      id: sysCol
      x: Style.space(12)
      y: Style.space(12)
      width: parent.width - Style.space(24)
      spacing: Style.space(8)

      Item {
        width: parent.width
        implicitHeight: Math.max(sysTick.height, sysTitle.implicitHeight, sudoChip.height)
        GuardCheck {
          id: sysTick
          anchors.left: parent.left
          anchors.verticalCenter: parent.verticalCenter
          checked: !!view.s && view.s.systemOn
          foreground: view.fg
          fontFamily: view.fontFamily
          onToggled: function(value) { if (view.s) view.s.setSystem(value) }
        }
        GuardText {
          id: sysTitle
          anchors.left: sysTick.right
          anchors.leftMargin: Style.space(8)
          anchors.right: sudoChip.left
          anchors.rightMargin: Style.space(8)
          anchors.verticalCenter: parent.verticalCenter
          family: view.fontFamily
          font.bold: true
          text: view.ui ? view.ui.tr("clean.sys.title") : ""
        }
        GuardChip {
          id: sudoChip
          anchors.right: parent.right
          anchors.verticalCenter: parent.verticalCenter
          fontFamily: view.fontFamily
          foreground: view.fg
          alert: !!view.s && view.s.systemOn
          alertColor: Commons.Color.warning
          glyph: "\u{F033E}"
          text: view.ui ? view.ui.tr("clean.sys.sudo") : ""
        }
      }
      GuardText {
        width: parent.width
        family: view.fontFamily
        font.pixelSize: Style.font.caption
        color: view.s && view.s.systemOn ? Commons.Color.warning : view.dim
        text: view.ui ? view.ui.tr("clean.sys.warn") : ""
      }

      // checking, with progress
      GuardChip {
        visible: !!view.s && view.s.systemOn && view.s.systemBusy
        spinning: true
        fontFamily: view.fontFamily
        foreground: view.fg
        text: {
          if (!view.ui || !view.s) return ""
          var p = view.s.systemProgress
          return p ? view.ui.fmt("clean.sys.progress", view.ui.num(p.progress), view.ui.num(p.total)) : view.ui.tr("clean.sys.checking")
        }
      }

      Column {
        width: parent.width
        spacing: Style.space(6)
        visible: !!view.s && view.s.systemOn && !view.s.systemBusy && !!view.s.systemDoc
        GuardText {
          width: parent.width
          family: view.fontFamily
          font.pixelSize: Style.font.caption
          color: view.s && view.s.systemDoc && view.s.systemPackages.length === 0 && !(view.s.systemDoc.added || []).length ? Commons.Color.accent : view.fg
          text: {
            if (!view.ui || !view.s || !view.s.systemDoc) return ""
            var d = view.s.systemDoc
            var head = view.ui.fmt("clean.sys.scanned", view.ui.num(d.scanned.packages), view.ui.num(d.scanned.files))
            if (!view.s.systemPackages.length && !(d.added || []).length) return head + " " + view.ui.tr("clean.sys.allGood")
            return head + " " + view.ui.trn("clean.sys.differ", view.s.systemPackages.length)
          }
        }
        Repeater {
          model: view.s ? view.s.systemPackages.slice(0, 8) : []
          delegate: Item {
            id: pkgRow
            required property var modelData
            readonly property int n: modelData.files.filter(function(f) { return view.s.offered(f) }).length
            width: parent.width
            implicitHeight: Math.max(pkgTick.height, pkgName.implicitHeight, cacheChip.visible ? cacheChip.height : 0)
            GuardCheck {
              id: pkgTick
              anchors.left: parent.left
              anchors.verticalCenter: parent.verticalCenter
              checked: !view.s.systemOff[pkgRow.modelData.name]
              foreground: view.fg
              fontFamily: view.fontFamily
              onToggled: function(value) { view.s.setSystemPkg(pkgRow.modelData.name, value) }
            }
            GuardText {
              id: pkgName
              anchors.left: pkgTick.right
              anchors.leftMargin: Style.space(8)
              anchors.right: cacheChip.visible ? cacheChip.left : parent.right
              anchors.rightMargin: Style.space(8)
              anchors.verticalCenter: parent.verticalCenter
              family: view.fontFamily
              font.pixelSize: Style.font.caption
              maximumLineCount: 1
              elide: Text.ElideRight
              text: view.ui ? view.ui.ltr(pkgRow.modelData.name + " " + pkgRow.modelData.version) + "  \u00b7  "
                  + view.ui.trn("count.sysFiles", pkgRow.n) : ""
            }
            GuardChip {
              id: cacheChip
              anchors.right: parent.right
              anchors.verticalCenter: parent.verticalCenter
              visible: !pkgRow.modelData.cached
              fontFamily: view.fontFamily
              foreground: view.fg
              alert: true
              alertColor: Commons.Color.warning
              glyph: "\u{F0026}"
              text: view.ui ? view.ui.tr("clean.sys.notCached") : ""
            }
          }
        }
        GuardText {
          width: parent.width
          visible: !!view.s && view.s.systemPackages.length > 8
          family: view.fontFamily
          font.pixelSize: Style.font.caption
          color: view.dim
          text: view.ui && view.s ? view.ui.trn("clean.morePkgs", Math.max(0, view.s.systemPackages.length - 8)) : ""
        }
        GuardText {
          width: parent.width
          visible: !!view.s && !!view.s.systemDoc && !!view.s.systemDoc.kept
          family: view.fontFamily
          font.pixelSize: Style.font.caption
          color: view.dim
          text: {
            if (!view.ui || !view.s || !view.s.systemDoc || !view.s.systemDoc.kept) return ""
            var k = view.s.systemDoc.kept
            if (!(k.packages || []).length) return view.ui.tr("clean.sys.keptNone")
            var names = k.packages.map(function(p) { return view.ui.ltr(p.name + " " + p.version) }).join(view.ui.tr("list.sep"))
            return view.ui.fmt("clean.sys.kept", names, view.ui.fmt("size.mb", view.ui.num(Math.max(0.1, Math.round(k.bytes / 104857.6) / 10))))
          }
        }
        GuardText {
          width: parent.width
          visible: !!view.s && !!view.s.systemDoc && (view.s.systemDoc.added || []).length > 0
          family: view.fontFamily
          font.pixelSize: Style.font.caption
          text: view.ui && view.s && view.s.systemDoc ? view.ui.fmt("clean.sys.added", view.ui.trn("count.sysFiles", view.s.systemDoc.addedCount || 0),
                                                                     view.ui.ltr(view.s.systemDoc.omarchyPath || "")) : ""
        }
        GuardText {
          width: parent.width
          visible: !!view.s && view.s.hasDev
          family: view.fontFamily
          font.pixelSize: Style.font.caption
          text: view.ui && view.s && view.s.hasDev ? view.ui.fmt("clean.sys.dev", view.ui.trn("count.sysFiles", view.s.systemDoc.dev.count),
                                                                 view.ui.ltr(view.s.systemDoc.dev.head)) : ""
        }
        Item {
          width: parent.width
          visible: !!view.s && view.s.systemPackages.some(function(p) { return p.files.some(function(f) { return f.backup && !f.protected && f.state !== "omarchy" }) })
          implicitHeight: Math.max(etcTick.height, etcText.implicitHeight)
          GuardCheck {
            id: etcTick
            anchors.left: parent.left
            anchors.top: parent.top
            checked: !!view.s && view.s.systemEtc
            foreground: view.fg
            fontFamily: view.fontFamily
            onToggled: function(value) { view.s.setSystemEtc(value) }
          }
          GuardText {
            id: etcText
            anchors.left: etcTick.right
            anchors.leftMargin: Style.space(8)
            anchors.right: parent.right
            family: view.fontFamily
            font.pixelSize: Style.font.caption
            color: view.dim
            text: view.ui ? view.ui.tr("clean.sys.etc") : ""
          }
        }
        // the exact package isn't cached: say so, and offer the network way
        Column {
          width: parent.width
          spacing: Style.space(6)
          visible: !!view.s && view.s.systemUncached.length > 0
          GuardText {
            width: parent.width
            family: view.fontFamily
            font.pixelSize: Style.font.caption
            color: Commons.Color.warning
            text: view.ui && view.s ? view.ui.fmt("clean.sys.uncached", view.s.systemUncached.slice(0, 4).map(function(p) {
              return view.ui.ltr(p.name + " " + p.version) }).join(view.ui.tr("list.sep"))) : ""
          }
          GuardButton {
            fontFamily: view.fontFamily
            iconText: "\u{F0162}"
            text: view.ui ? view.ui.tr("clean.sys.reinstall") : ""
            onClicked: view.s.reinstall(view.s.systemUncached.map(function(p) { return p.name }))
          }
        }
        GuardButton {
          kind: "link"
          fontFamily: view.fontFamily
          foreground: view.dim
          text: view.ui ? view.ui.tr("clean.sys.deep") : ""
          onClicked: view.s.checkSystem(true)
        }
      }
    }
  }

  // ---------------------------------------------------------------- go
  Column {
    width: parent.width
    spacing: Style.space(8)
    visible: !view.confirming
    GuardText {
      width: parent.width
      family: view.fontFamily
      font.pixelSize: Style.font.caption
      color: view.dim
      text: view.ui ? (view.total > 0 ? view.ui.tr("clean.safe") : view.ui.tr("clean.nothing")) : ""
    }
    GuardButton {
      kind: "primary"
      fontFamily: view.fontFamily
      enabled: view.total > 0 && !!view.s && !view.s.actionBusy && !view.s.cleanBusy && !view.s.systemBusy
      iconText: "\u{F00E2}"
      text: view.ui ? view.ui.trn("clean.button", view.total) : ""
      onClicked: view.confirming = true
    }
  }

  // one more look: what happens, and how to come back
  Rectangle {
    width: parent.width
    visible: view.confirming
    implicitHeight: confirmCol.implicitHeight + Style.space(24)
    radius: Style.cornerRadius
    color: Qt.rgba(Commons.Color.warning.r, Commons.Color.warning.g, Commons.Color.warning.b, 0.07)
    border.width: 1
    border.color: Qt.rgba(Commons.Color.warning.r, Commons.Color.warning.g, Commons.Color.warning.b, 0.40)
    Column {
      id: confirmCol
      x: Style.space(12)
      y: Style.space(12)
      width: parent.width - Style.space(24)
      spacing: Style.space(8)
      GuardText {
        width: parent.width
        family: view.fontFamily
        font.bold: true
        text: view.ui ? view.ui.tr("clean.confirm.title") : ""
      }
      GuardText {
        width: parent.width
        family: view.fontFamily
        font.pixelSize: Style.font.caption
        text: {
          if (!view.ui || !view.s) return ""
          var lines = []
          var gs = view.s.cleanGroups
          for (let i = 0; i < gs.length; i++) {
            let g = view.groupOf(gs[i])
            if (g && g.count) lines.push("\u2022 " + view.ui.tr("clean.g." + gs[i]) + ": " + view.ui.num(g.count))
          }
          if (view.s.systemCount) lines.push("\u2022 " + view.ui.tr("clean.sys.title") + ": " + view.ui.num(view.s.systemCount))
          return lines.join("\n")
        }
      }
      GuardText {
        width: parent.width
        family: view.fontFamily
        font.pixelSize: Style.font.caption
        color: view.dim
        text: view.ui && view.s ? view.ui.tr("clean.confirm.undo") + (view.s.systemCount ? " " + view.ui.tr("clean.confirm.terminal") : "") : ""
      }
      Flow {
        width: parent.width
        spacing: Style.space(8)
        GuardButton {
          kind: "primary"
          tone: Commons.Color.warning
          fontFamily: view.fontFamily
          enabled: !!view.s && !view.s.actionBusy
          iconText: "\u{F00E2}"
          text: view.ui ? view.ui.tr("clean.confirm.go") : ""
          onClicked: { view.confirming = false; view.s.applyClean() }
        }
        GuardButton {
          fontFamily: view.fontFamily
          text: view.ui ? view.ui.tr("action.cancel") : ""
          onClicked: view.confirming = false
        }
      }
    }
  }
}
