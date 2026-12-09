import QtQuick

// A soft shadow for a menu card, from a few widening, fading layers. Put it
// right before the card, with `target` set to the card.
Item {
  id: shadow
  property Item target
  property real radius: 12
  visible: !!target && target.visible
  x: target ? target.x : 0
  y: target ? target.y : 0
  width: target ? target.width : 0
  height: target ? target.height : 0

  Repeater {
    model: 4
    Rectangle {
      required property int index
      readonly property real grow: (index + 1) * 3
      x: -grow
      y: -grow + 5
      width: shadow.width + 2 * grow
      height: shadow.height + 2 * grow
      radius: shadow.radius + grow
      color: Qt.rgba(0, 0, 0, 0.08 / (index + 1))
    }
  }
}
