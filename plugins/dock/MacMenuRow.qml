import QtQuick
import qs.Commons
import qs.Commons as Commons

// One row of a macOS-style menu: a label, a checkmark on the left when
// `checked`, a chevron on the right for a submenu, and the accent-blue
// highlight with white text on hover. Same API as the shell's PopupMenuRow.
Item {
  id: row

  property string text: ""
  property bool checked: false
  // Rows of a menu with checkmarks keep room for the mark, so labels line up.
  property bool checkable: false
  property bool highlighted: false
  property bool submenu: false
  property bool submenuBefore: Commons.I18n.rightToLeft
  readonly property bool hovered: rowMouse.containsMouse
  readonly property bool lit: rowMouse.containsMouse || highlighted
  readonly property real inset: checkable ? 24 : 10
  readonly property real contentWidth: label.implicitWidth + inset + (submenu ? 30 : 16)
  signal triggered()

  implicitWidth: contentWidth
  width: parent ? parent.width : 0
  height: visible ? 24 : 0

  Rectangle {
    anchors.fill: parent
    radius: 6
    color: Commons.Color.accent
    visible: row.lit
  }

  Text {
    visible: row.checked
    anchors.verticalCenter: parent.verticalCenter
    x: 8
    textFormat: Text.PlainText
    text: "✓"
    color: row.lit ? "#ffffff" : Commons.Color.popups.text
    font.family: Style.font.menuFamily
    font.pixelSize: 12
    font.weight: Font.DemiBold
  }

  Text {
    id: label
    anchors.verticalCenter: parent.verticalCenter
    x: row.inset
    textFormat: Text.PlainText
    text: row.text
    color: row.lit ? "#ffffff" : Commons.Color.popups.text
    font.family: Style.font.menuFamily
    font.pixelSize: 13
  }

  Text {
    visible: row.submenu
    anchors.verticalCenter: parent.verticalCenter
    anchors.right: parent.right
    anchors.rightMargin: 8
    textFormat: Text.PlainText
    text: row.submenuBefore ? "‹" : "›"
    color: row.lit ? "#ffffff" : Qt.rgba(Commons.Color.popups.text.r, Commons.Color.popups.text.g, Commons.Color.popups.text.b, 0.6)
    font.family: Style.font.menuFamily
    font.pixelSize: 15
  }

  MouseArea {
    id: rowMouse
    anchors.fill: parent
    hoverEnabled: true
    onClicked: row.triggered()
  }
}
