import QtQuick
import qs.Commons as Commons

// A thin line between groups of menu rows, like macOS.
Item {
  width: parent ? parent.width : 0
  height: visible ? 11 : 0

  Rectangle {
    anchors.verticalCenter: parent.verticalCenter
    x: 10
    width: parent.width - 20
    height: 1
    color: Qt.rgba(Commons.Color.popups.text.r, Commons.Color.popups.text.g, Commons.Color.popups.text.b, 0.12)
  }
}
