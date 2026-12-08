import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui

// Sliders in the bar: calm when your config is healthy, a red dot (and the
// bar's urgent color) when Hyprland or the shell can't read it, an amber dot
// when Omarchy changed a default you override. Click for the panel;
// right-click to check again.
// `omarchy-shell shell toggle io.github.itscallssh.configguard` opens it from a key.
BarWidget {
  id: root
  moduleName: "io.github.itscallssh.configguard"
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  readonly property var service: bar && bar.shell && typeof bar.shell.serviceFor === "function" ? bar.shell.serviceFor(moduleName) : null
  onSettingsChanged: if (service && service.configure) service.configure(settings)
  onServiceChanged: if (service && service.configure) service.configure(settings)

  property bool panelOpen: false
  readonly property bool opened: panelOpen
  function open() { panelOpen = true }
  function close() { panelOpen = false }
  function toggle() { panelOpen = !panelOpen }
  onPanelOpenChanged: {
    if (!service) return
    service.panelOpen = panelOpen
    if (panelOpen) {
      if (service.requestedView) { view.openView(service.requestedView); service.requestedView = "" }
      else view.resetView()
      service.scan()
    }
  }
  Connections {
    target: root.service
    function onPanelOpenChanged() { if (!root.service.panelOpen) root.panelOpen = false }
  }

  readonly property string mood: service ? service.mood : "checking"
  readonly property bool alwaysShow: String(settings && settings.alwaysShow !== undefined ? settings.alwaysShow : "true") !== "false"
  visible: alwaysShow || mood === "broken" || mood === "stale" || panelOpen

  readonly property string tip: {
    if (!service) return "Config Guard"
    var t = service.strings
    if (mood === "broken") return service.shellBroken && !service.errors.length ? t.t("tooltip.shell")
        : t.tn("tooltip.broken", service.errors.length).split("%1").join(Commons.I18n.formatNumber(service.errors.length))
    if (mood === "stale") return t.tn("tooltip.stale", service.staleList.length).split("%1").join(Commons.I18n.formatNumber(service.staleList.length))
    if (mood === "changed") return t.tn("tooltip.changed", service.changedFiles.length + service.missingFiles.length)
        .split("%1").join(Commons.I18n.formatNumber(service.changedFiles.length + service.missingFiles.length))
    return t.t("tooltip.calm")
  }

  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "\u{F066A}"
    active: root.mood === "broken"
    tooltipText: root.tip
    onPressed: function(b) {
      if (!root.service) return
      if (b === Qt.RightButton) root.service.refresh()
      else root.toggle()
    }
  }

  // the dot: red when broken, amber when a default moved; nothing when calm
  Rectangle {
    readonly property bool shown: root.mood === "broken" || root.mood === "stale"
    width: Style.space(6)
    height: width
    radius: width / 2
    x: LayoutMirroring.enabled ? Math.round(button.width * 0.22) : Math.round(button.width * 0.78 - width)
    y: Math.round(button.height * 0.22)
    color: root.mood === "broken" ? Commons.Color.urgent : Commons.Color.warning
    opacity: shown ? 1 : 0
    scale: shown ? 1 : 0.96
    Behavior on opacity { NumberAnimation { duration: Style.duration(180); easing.type: Easing.OutCubic } }
    Behavior on scale { NumberAnimation { duration: Style.duration(180); easing.type: Easing.Bezier; easing.bezierCurve: Style.easeOut } }
  }

  KeyboardPanel {
    id: panel
    anchorItem: button
    owner: root
    bar: root.bar
    open: root.panelOpen
    centerOnBar: false
    focusTarget: view.focusItem
    contentWidth: panel.fittedContentWidth(Style.space(440))
    contentHeight: panel.fittedContentHeight(view.implicitHeight)

    GuardView {
      id: view
      width: parent ? parent.width : implicitWidth
      service: root.service
      fg: root.bar ? root.bar.foreground : Commons.Color.foreground
      fontFamily: root.bar ? root.bar.fontFamily : Style.font.family
      onCloseRequested: root.panelOpen = false
    }
  }
}
