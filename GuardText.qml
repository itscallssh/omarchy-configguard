import QtQuick
import qs.Commons
import qs.Commons as Commons

// Plain text in the panel's font. File contents, Hyprland's messages and
// paths come from the system, so nothing here ever renders markup.
Text {
  property string family: Style.font.family
  textFormat: Text.PlainText
  color: Commons.Color.foreground
  font.family: family
  font.pixelSize: Style.font.body
  wrapMode: Text.Wrap
  // follows the layout (right-aligned when the shell runs right to left)
  horizontalAlignment: Text.AlignLeft
}
