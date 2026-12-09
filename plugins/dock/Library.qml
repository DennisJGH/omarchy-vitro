import QtQuick

// Vitro: never shown. The shell only hands its app library to plugins of the
// "menu" kind, and the dock needs it for the app list and the app icons. This
// empty entry point is what makes the dock that kind.
Item {
  property var shell: null
  property var manifest: null
}
