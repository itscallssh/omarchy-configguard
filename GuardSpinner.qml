import QtQuick
import qs.Commons
import qs.Commons as Commons

// A turning glyph for "still working". It turns only while `running`, so an
// idle panel has nothing animating.
Text {
  id: spin
  property bool running: false
  property string family: Style.font.family
  textFormat: Text.PlainText
  text: "\u{F0772}"
  font.family: family
  font.pixelSize: Style.font.body
  color: Commons.Color.foreground
  transformOrigin: Item.Center
  RotationAnimation on rotation {
    from: 0
    to: 360
    duration: Style.duration(900)
    loops: Animation.Infinite
    running: spin.running && spin.visible && !Style.reduceMotion
  }
}
