#!/bin/bash
# Install the Vitro theme for Omarchy. Run it again to update.
#
#   ./install.sh             Theme, `vitro` command, hooks, menu rows, icon service
#   ./install.sh --plugins   The same, plus the Vitro dock, launcher, alerts and pill popups

set -euo pipefail

repo=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
cfg="$HOME/.config/omarchy"
theme="$cfg/themes/vitro"
state="${XDG_STATE_HOME:-$HOME/.local/state}/vitro"
theme_items=(backgrounds bin sources systemd variants btop.theme colors.toml fastfetch.jsonc gum_env.lua hyprland.lua preview.png shell.toml vitro-hook.sh)

fail() {
  echo "install.sh: $*" >&2
  exit 1
}

with_plugins=false
case "${1:-}" in
  "") ;;
  --plugins) with_plugins=true ;;
  -h | --help)
    sed -n '2,5p' "$0" | sed 's/^# \{0,1\}//'
    exit 0
    ;;
  *) fail "unknown option: $1" ;;
esac

command -v omarchy >/dev/null || fail "Omarchy is not installed. Vitro needs Omarchy 4.6 or newer."
[[ $repo != "$theme" ]] || fail "run this from a clone outside $cfg/themes."
if [[ -d $theme/.git ]]; then
  fail "$theme was made by 'omarchy theme install'. Remove that folder first, then run this again."
fi

missing=()
[[ "$(fc-match -f '%{family}' Inter 2>/dev/null)" == Inter* ]] || missing+=(inter-font)
python3 -I -c 'import PIL' 2>/dev/null || missing+=(python-pillow)
python3 -I -c 'import numpy' 2>/dev/null || missing+=(python-numpy)
command -v fastfetch >/dev/null || missing+=(fastfetch)
command -v jq >/dev/null || missing+=(jq)

# --- theme ---------------------------------------------------------------------
mkdir -p "$theme"
for item in "${theme_items[@]}"; do
  rm -rf "${theme:?}/$item"
  cp -a "$repo/$item" "$theme/"
done

# An update keeps the appearance you chose before.
appearance=""
[[ -r $state/appearance ]] && read -r appearance <"$state/appearance" || true
if [[ $appearance == light ]]; then
  cp "$theme"/variants/light/{colors.toml,shell.toml,btop.theme,gum_env.lua} "$theme/"
fi

# --- commands and hooks --------------------------------------------------------
mkdir -p "$cfg/bin" "$cfg/hooks/theme-set.d" "$cfg/hooks/font-set.d" "$cfg/hooks/post-update.d"
ln -sfn "$theme/bin/vitro" "$cfg/bin/vitro"
ln -sfn "$theme/bin/vitro-about" "$cfg/bin/vitro-about"
install -m 755 "$theme/vitro-hook.sh" "$cfg/hooks/theme-set.d/vitro-hook.sh"
install -m 755 "$theme/vitro-hook.sh" "$cfg/hooks/font-set.d/vitro-hook.sh"
printf '#!/bin/bash\nexec "$HOME/.config/omarchy/themes/vitro/bin/vitro-dialogs" update\n' >"$cfg/hooks/post-update.d/vitro-dialogs.hook"
chmod 755 "$cfg/hooks/post-update.d/vitro-dialogs.hook"

# --- menu rows -----------------------------------------------------------------
python3 -I "$repo/menu/merge-menu.py" add "$repo/menu/vitro-menu.jsonc" "$cfg/extensions/omarchy-menu.jsonc"

# --- icon service --------------------------------------------------------------
mkdir -p "$HOME/.config/systemd/user"
ln -sfn "$theme/systemd/vitro-icons.path" "$HOME/.config/systemd/user/vitro-icons.path"
ln -sfn "$theme/systemd/vitro-icons.service" "$HOME/.config/systemd/user/vitro-icons.service"
systemctl --user daemon-reload
systemctl --user enable --now vitro-icons.path >/dev/null 2>&1

# --- dock and launcher ---------------------------------------------------------
install_plugin() {
  local name=$1 dir
  dir="$cfg/plugins/${USER:-$(id -un)}.$name"
  if [[ ! -d $dir ]]; then
    omarchy plugin clone "omarchy.$name" >/dev/null
  fi
  cp -a "$repo/plugins/$name/." "$dir/"
  cp "$repo/sources/MacAlert.qml" "$dir/MacAlert.qml"
  # This copy now holds Vitro's own files, so `vitro dialogs` must not rebuild it.
  jq 'del(.omarchy.vitroDialogs)' "$dir/manifest.json" >"$dir/manifest.json.tmp"
  mv "$dir/manifest.json.tmp" "$dir/manifest.json"
}

if $with_plugins; then
  command -v jq >/dev/null || fail "the plugins need jq. Install it with: omarchy pkg add jq"
  install_plugin dock
  install_plugin menu
  install_plugin osd
  # The app grid needs Omarchy's app library, which only "menu" plugins receive.
  manifest="$cfg/plugins/${USER:-$(id -un)}.dock/manifest.json"
  jq 'if (.kinds | index("menu")) then . else .kinds += ["menu"] end | .entryPoints.menu = "Library.qml"' \
    "$manifest" >"$manifest.tmp"
  mv "$manifest.tmp" "$manifest"
  omarchy restart shell >/dev/null 2>&1 || true
  "$theme/bin/vitro-dialogs" on >/dev/null
fi

echo "Vitro is installed in $theme"
if (( ${#missing[@]} > 0 )); then
  echo
  echo "Some packages are missing. Install them with:"
  echo "  omarchy pkg add ${missing[*]}"
fi
echo
echo "Next steps:"
if [[ "$(cat "$HOME/.local/state/omarchy/current/theme.name" 2>/dev/null)" == vitro ]]; then
  echo "  vitro appearance $(cat "$state/appearance" 2>/dev/null || echo dark)        # load the update"
else
  echo "  omarchy theme set Vitro"
fi
echo "  vitro icons on               # optional: app icons in the Vitro shape"
echo "  vitro --help                 # appearance, glass and frost settings"
