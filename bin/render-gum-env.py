"""Build Vitro's gum_env.lua (the colors of Omarchy's terminal prompts).

Omarchy's terminal prompts (the update question, pickers, inputs) are drawn by
gum, which reads its colors from gum_env.lua. This fills in Omarchy's own
template with a Vitro variant's colors, then restyles the buttons like a macOS
alert: the default button in the accent blue with white text, the other button
in a quiet grey, and the question in the normal text color.

Usage: python3 -I render-gum-env.py <omarchy-template> <colors.toml> <out.lua>
Rebuild both variants after a change to the template or the colors:
  for m in dark light; do python3 -I bin/render-gum-env.py \
    /usr/share/omarchy/default/themed/gum_env.lua.tpl variants/$m/colors.toml variants/$m/gum_env.lua; done
  cp variants/dark/gum_env.lua gum_env.lua
"""
import re
import sys
import tomllib
from pathlib import Path

template, colors_path, out = map(Path, sys.argv[1:4])
colors = tomllib.loads(colors_path.read_text())
dark = colors.get("mode", "dark") == "dark"

values = dict(colors)
values.setdefault("selection_background", colors["selection"])
values.setdefault("selection_foreground", colors["bright_foreground"] if dark else colors["foreground"])

# The quiet grey of a macOS secondary button.
quiet = "#3a3a3c" if dark else "#e5e5ea"
white = "#ffffff"

overrides = {
    "GUM_CONFIRM_PROMPT_FOREGROUND": colors["foreground"],
    "GUM_CONFIRM_SELECTED_FOREGROUND": white,
    "GUM_CONFIRM_SELECTED_BACKGROUND": colors["accent"],
    "GUM_CONFIRM_UNSELECTED_FOREGROUND": colors["foreground"],
    "GUM_CONFIRM_UNSELECTED_BACKGROUND": quiet,
    "GUM_CHOOSE_SELECTED_FOREGROUND": white,
    "GUM_CHOOSE_SELECTED_BACKGROUND": colors["accent"],
    "GUM_FILTER_SELECTED_FOREGROUND": white,
    "GUM_FILTER_SELECTED_BACKGROUND": colors["accent"],
    "GUM_FILTER_SELECTED_PREFIX_FOREGROUND": white,
    "GUM_FILTER_SELECTED_PREFIX_BACKGROUND": colors["accent"],
    "GUM_TABLE_SELECTED_FOREGROUND": white,
    "GUM_TABLE_SELECTED_BACKGROUND": colors["accent"],
    "GUM_FILE_SELECTED_FOREGROUND": white,
    "GUM_FILE_SELECTED_BACKGROUND": colors["accent"],
}


def fill(match):
    key = match.group(1)
    if key not in values:
        sys.exit(f"render-gum-env.py: the template uses {{{{ {key} }}}}, which Vitro does not define")
    return values[key]


text = re.sub(r"\{\{\s*([a-z_]+)\s*\}\}", fill, template.read_text())
seen = set()


def restyle(match):
    seen.add(match.group(1))
    return f'hl.env("{match.group(1)}", "{overrides[match.group(1)]}")'


pattern = r'hl\.env\("(' + "|".join(overrides) + r')", "[^"]*"\)'
text = re.sub(pattern, restyle, text)
if missing := set(overrides) - seen:
    sys.exit(f"render-gum-env.py: Omarchy's template no longer has {', '.join(sorted(missing))}")

out.write_text("-- Made by Vitro's bin/render-gum-env.py from Omarchy's gum_env.lua.tpl.\n" + text)
