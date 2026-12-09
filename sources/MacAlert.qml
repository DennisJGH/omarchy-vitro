import QtQuick
import qs.Commons
import qs.Commons as Commons

// A macOS-style alert: the app's icon, a bold question, a short note, and two
// rounded buttons side by side. Same keys as the shell's ConfirmDialog:
// Left/Right/Tab move, Enter picks, Escape cancels. Cancel is the default,
// because the other button cannot be undone.
Item {
  id: root

  property bool opened: false
  property string message: ""
  property string detail: ""
  property string iconSource: ""
  property string cancelText: Commons.I18n.t("common.cancel")
  property string confirmText: Commons.I18n.t("common.confirm")
  property int selectedIndex: 0
  property color background: Commons.Color.menu.background
  property color foreground: Commons.Color.menu.text
  property color accent: Commons.Color.accent
  property color destructive: Commons.Color.urgent
  property string fontFamily: Style.font.menuFamily
  // Omarchy's ConfirmDialog has these too. Plugins set them, the alert does not use them.
  property color scrim: "transparent"
  property color selectedBackground: "transparent"
  property color selectedText: accent
  property int cornerRadius: Style.cornerRadius

  // The card sits on glass that cannot blur it a second time, so it is solid.
  readonly property color cardColor: Qt.rgba(background.r, background.g, background.b, 1)
  readonly property bool lightCard: (0.299 * cardColor.r + 0.587 * cardColor.g + 0.114 * cardColor.b) > 0.6

  signal canceled()
  signal confirmed()

  function handleKey(event) {
    if (!root.opened) return false

    if (event.key === Qt.Key_Escape) {
      root.canceled()
      return true
    } else if (event.key === Qt.Key_Left || event.key === Qt.Key_Right || event.text === "h" || event.text === "l" || event.key === Qt.Key_Tab || event.key === Qt.Key_Backtab) {
      root.selectedIndex = root.selectedIndex === 0 ? 1 : 0
      return true
    } else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
      if (root.selectedIndex === 0) root.canceled()
      else root.confirmed()
      return true
    }

    return false
  }

  visible: opacity > 0
  opacity: opened ? 1 : 0
  Behavior on opacity { NumberAnimation { duration: root.opened ? 160 : 110; easing.type: Easing.OutCubic } }

  // Dims the grid behind the alert; a click outside cancels.
  Rectangle {
    anchors.fill: parent
    radius: Style.cornerRadius
    color: Qt.rgba(0, 0, 0, root.lightCard ? 0.18 : 0.32)

    MouseArea { anchors.fill: parent; onClicked: root.canceled() }
  }

  Item {
    id: alert
    width: Math.round(Style.space(280))
    height: column.implicitHeight + 2 * pad
    anchors.centerIn: parent
    scale: root.opened ? 1 : 1.06
    Behavior on scale { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }

    readonly property real pad: Style.space(20)

    // A soft shadow from a few widening, fading layers (cheaper than a blur).
    Repeater {
      model: 4
      Rectangle {
        required property int index
        readonly property real grow: (index + 1) * 4
        x: -grow
        y: -grow + 8
        width: alert.width + 2 * grow
        height: alert.height + 2 * grow
        radius: card.radius + grow
        color: Qt.rgba(0, 0, 0, (root.lightCard ? 0.05 : 0.10) / (index + 1))
      }
    }

    Rectangle {
      id: card
      anchors.fill: parent
      radius: Style.space(26)
      color: root.cardColor
      border.width: 1
      border.color: root.lightCard ? Qt.rgba(0, 0, 0, 0.10) : Qt.rgba(1, 1, 1, 0.16)
    }

    MouseArea { anchors.fill: parent; onClicked: {} }

    Column {
      id: column
      x: alert.pad
      y: alert.pad
      width: alert.width - 2 * alert.pad
      spacing: Style.space(10)

      Image {
        visible: root.iconSource !== ""
        anchors.horizontalCenter: parent.horizontalCenter
        width: Style.space(64)
        height: width
        sourceSize.width: width * 2
        sourceSize.height: height * 2
        source: root.iconSource
        smooth: true
        mipmap: true
      }

      Text {
        width: parent.width
        textFormat: Text.PlainText
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
        text: root.message
        color: root.foreground
        font.family: root.fontFamily
        font.pixelSize: Style.font.title
        font.weight: Font.Bold
      }

      Text {
        visible: root.detail !== ""
        width: parent.width
        textFormat: Text.PlainText
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
        text: root.detail
        color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.62)
        font.family: root.fontFamily
        font.pixelSize: Style.font.bodySmall
      }

      Item { width: 1; height: Style.space(4) }

      Row {
        width: parent.width
        spacing: Style.space(10)

        Repeater {
          model: [root.cancelText, root.confirmText]

          Rectangle {
            id: button
            required property int index
            required property string modelData

            readonly property bool danger: index === 1
            readonly property bool selected: root.selectedIndex === index

            width: (parent.width - parent.spacing) / 2
            height: Style.space(32)
            radius: height / 2
            color: danger
              ? (pressArea.pressed ? Qt.darker(root.destructive, 1.15) : root.destructive)
              : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, pressArea.pressed ? 0.18 : (pressArea.containsMouse ? 0.14 : 0.10))

            // Keyboard focus ring, like macOS.
            Rectangle {
              anchors.fill: parent
              anchors.margins: -3
              radius: height / 2
              color: "transparent"
              border.width: 2
              border.color: Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.6)
              visible: button.selected
            }

            Text {
              anchors.centerIn: parent
              textFormat: Text.PlainText
              text: button.modelData
              color: button.danger ? "#ffffff" : root.foreground
              font.family: root.fontFamily
              font.pixelSize: Style.font.body
              font.weight: Font.Medium
            }

            MouseArea {
              id: pressArea
              anchors.fill: parent
              hoverEnabled: true
              cursorShape: Qt.PointingHandCursor
              onEntered: root.selectedIndex = button.index
              onClicked: {
                if (button.index === 0) root.canceled()
                else root.confirmed()
              }
            }
          }
        }
      }
    }
  }
}
