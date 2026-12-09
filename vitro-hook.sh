#!/bin/bash
# Vitro theme hook. Installed as a theme-set and font-set hook.
#
# While the Vitro theme is active:
#   - fastfetch uses Vitro's "About This Mac" layout (a symlink at
#     ~/.config/fastfetch/config.jsonc). A config of your own is never touched.
#   - the Omarchy shell (bar, menus, popups) is drawn in Inter, the closest free
#     match to Apple's SF Pro. A fontconfig rule matches only the shell process
#     (prgname "quickshell"); terminals and other apps keep the monospace font.
#     The shell reads fonts once, so it restarts when the rule changes.
#   - menus, popups and notifications follow `vitro glass` (a marked block in
#     ~/.config/omarchy/shell.toml).
# For every other theme, all of this is removed again.
#
# Under every theme, while the Vitro icon set is on, the icons are rebuilt in
# the theme's light or dark mode in the background (see `vitro icons`).

set -euo pipefail

theme_dir="$HOME/.config/omarchy/themes/vitro"
rule="$HOME/.config/fontconfig/conf.d/60-vitro-shell-font.conf"
ff_link="$HOME/.config/fastfetch/config.jsonc"
ff_target="$theme_dir/fastfetch.jsonc"

theme=""
if [[ ${1:-} == "vitro" ]]; then
  theme="vitro"
elif [[ -r $HOME/.local/state/omarchy/current/theme.name ]]; then
  read -r theme <"$HOME/.local/state/omarchy/current/theme.name" || theme=""
else
  theme="$(omarchy theme current 2>/dev/null | tr '[:upper:] ' '[:lower:]-')"
fi

restart_shell() {
  # Fontconfig reads conf.d XML rules on process startup, so no fc-cache rebuild is needed.
  omarchy-restart-shell >/dev/null 2>&1 || omarchy restart shell >/dev/null 2>&1 || true
}

# --- fastfetch ---------------------------------------------------------------
if [[ $theme == "vitro" ]]; then
  if [[ ! -e $ff_link && ! -L $ff_link ]]; then
    mkdir -p "$(dirname "$ff_link")"
    ln -s "$ff_target" "$ff_link"
  fi
elif [[ -L $ff_link && "$(readlink "$ff_link")" == "$ff_target" ]]; then
  rm -f "$ff_link"
fi

# --- glass for menus, popups and notifications ---------------------------------
if [[ $theme == "vitro" ]]; then
  "$theme_dir/bin/vitro" apply || true
else
  "$theme_dir/bin/vitro" clear || true
fi

# --- icons ---------------------------------------------------------------------
# The Vitro icon set follows the theme's light or dark mode under every theme.
# It runs in the background so it never holds up the switch.
if [[ "$(omarchy-icons-current --id 2>/dev/null)" == vitro ]]; then
  setsid -f "$theme_dir/bin/vitro" icons refresh >/dev/null 2>&1 </dev/null || true
else
  # Apps whose entries were pointed at Vitro icons get their own icons back.
  python3 -I "$theme_dir/bin/vitro-autoicons.py" --restore >/dev/null 2>&1 || true
fi

# --- shell font ----------------------------------------------------------------
if [[ $theme != "vitro" ]]; then
  if [[ -f $rule ]]; then
    rm -f "$rule"
    restart_shell
  fi
  exit 0
fi

if [[ "$(fc-match -f '%{family}\n' Inter 2>/dev/null || true)" != Inter* ]]; then
  echo "Vitro: the Inter font is missing. Install it with: omarchy pkg add inter-font" >&2
  exit 0
fi

mono="$(fc-match monospace -f '%{family}\n' 2>/dev/null || true)"
mono="${mono%%$'\n'*}"
mono="${mono%%,*}"
mono="${mono:-JetBrainsMono Nerd Font}"
mono_xml="${mono//&/&amp;}"
mono_xml="${mono_xml//</&lt;}"
mono_xml="${mono_xml//>/&gt;}"

new="$(cat <<EOF
<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">
<!-- Written by the Vitro theme (vitro-hook.sh). Removed when you switch theme. -->
<fontconfig>
  <match target="pattern">
    <test name="prgname"><string>quickshell</string></test>
    <test name="family" qual="first"><string>$mono_xml</string></test>
    <edit name="family" mode="prepend_first" binding="strong"><string>Inter</string></edit>
  </match>
  <!-- Inter Regular looks thin next to Apple's menu bar text, so the shell's
       regular text is drawn a step heavier, in Inter Medium. -->
  <match target="pattern">
    <test name="prgname"><string>quickshell</string></test>
    <test name="family" qual="first"><string>Inter</string></test>
    <test name="weight" compare="eq"><const>regular</const></test>
    <edit name="weight" mode="assign" binding="strong"><const>medium</const></edit>
  </match>
</fontconfig>
EOF
)"

if [[ -f $rule ]] && [[ "$(<"$rule")" == "$new" ]]; then
  exit 0
fi

mkdir -p "$(dirname "$rule")"
printf '%s\n' "$new" >"$rule"
restart_shell
