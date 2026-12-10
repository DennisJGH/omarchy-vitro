#!/bin/bash
# Remove the Vitro theme and everything install.sh added.
# The dock, launcher and popup plugins stay. Remove them with `omarchy plugin remove`.

set -euo pipefail

repo=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
cfg="$HOME/.config/omarchy"
theme="$cfg/themes/vitro"
state="${XDG_STATE_HOME:-$HOME/.local/state}/vitro"

if [[ "$(cat "$HOME/.local/state/omarchy/current/theme.name" 2>/dev/null)" == vitro ]]; then
  echo "Vitro is the active theme. Switch to another theme first, for example:" >&2
  echo "  omarchy theme set \"Tokyo Night\"" >&2
  exit 1
fi
if [[ "$(omarchy-icons-current --id 2>/dev/null)" == vitro ]]; then
  "$theme/bin/vitro" icons off >/dev/null
fi

systemctl --user disable --now vitro-icons.path >/dev/null 2>&1 || true
rm -f "$HOME/.config/systemd/user/vitro-icons.path" "$HOME/.config/systemd/user/vitro-icons.service"
systemctl --user daemon-reload

if [[ -x $theme/bin/vitro ]]; then
  "$theme/bin/vitro-dialogs" off >/dev/null || true
  [[ "$("$theme/bin/vitro" pills)" == off ]] || "$theme/bin/vitro" pills off || true
  "$theme/bin/vitro" clear || true
  python3 -I "$theme/bin/vitro-autoicons.py" --restore >/dev/null 2>&1 || true
fi
python3 -I "$repo/menu/merge-menu.py" remove "$cfg/extensions/omarchy-menu.jsonc"

ff_link="$HOME/.config/fastfetch/config.jsonc"
if [[ -L $ff_link && "$(readlink "$ff_link")" == "$theme/fastfetch.jsonc" ]]; then
  rm -f "$ff_link"
fi

rm -f "$cfg/bin/vitro" "$cfg/bin/vitro-about" \
  "$cfg/hooks/theme-set.d/vitro-hook.sh" "$cfg/hooks/font-set.d/vitro-hook.sh" \
  "$cfg/hooks/post-update.d/vitro-dialogs.hook" \
  "$HOME/.config/fontconfig/conf.d/60-vitro-shell-font.conf"
rm -rf "$theme" "$cfg/icons/vitro" "$state" "$HOME/.cache/vitro-icons"

echo "Vitro is removed."
