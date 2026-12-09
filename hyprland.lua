-- Vitro: macOS-style windows on top of Omarchy's tiling.
--
-- Rounded continuous corners, a faint light edge instead of a colored ring,
-- deep soft shadows, frosted menus and popups, and calm, quick motion.
-- Window see-through is a separate switch: `vitro glass off|subtle|frosted`.
-- Omarchy's own `omarchy hyprland corners` and `window transparency` toggles
-- still win over this file, because they load after the theme.

local home = os.getenv("HOME") or ""
local state_dir = os.getenv("XDG_STATE_HOME") or (home .. "/.local/state")

-- Read the first line of a small state file, or nil when it is missing.
local function read_state(path)
  local f = io.open(path, "r")
  if not f then
    return nil
  end
  local value = (f:read("*l") or ""):gsub("%s+", "")
  f:close()
  return value
end

-- Light or dark, from the theme's own colors (set with `vitro appearance`).
local function is_light()
  local f = io.open(state_dir .. "/omarchy/current/theme/colors.toml", "r")
  if not f then
    return false
  end
  local text = f:read("*a")
  f:close()
  return text:match('\nmode%s*=%s*"light"') ~= nil or text:match('^mode%s*=%s*"light"') ~= nil
end

local light = is_light()

-- A faint edge: light on dark windows, dark on light windows, like macOS.
local active_border_color = light and "rgba(0000001f)" or "rgba(ffffff2e)"
local inactive_border_color = light and "rgba(00000012)" or "rgba(ffffff12)"

-- Frosting: how strong the blur behind glass is (set with `vitro frost`).
local frost = ({
  off = { enabled = false },
  light = { size = 4, passes = 1 },
  medium = { size = 6, passes = 2 },
  strong = { size = 10, passes = 3 },
})[read_state(state_dir .. "/vitro/frost") or "medium"] or { size = 6, passes = 2 }

-- The material behind see-through windows, menus and popups: a wide, smooth
-- blur that keeps the colors of what is behind it. Light mode keeps it bright.
local vitro_blur = {
  enabled = frost.enabled ~= false,
  size = frost.size or 6,
  passes = frost.passes or 2,
  new_optimizations = true,
  xray = false,
  noise = 0.012,
  contrast = 1.0,
  brightness = light and 1.0 or 0.85,
  vibrancy = 0.22,
  vibrancy_darkness = light and 0.0 or 0.1,
  popups = true,
  popups_ignorealpha = 0.2,
}

-- Omarchy's Glassy toggles (bar, dock, windows) load after the theme and set
-- their own lighter blur. Wrap that shared step so Vitro's material is applied
-- after it, keeping Omarchy's own checks (such as CPU rendering) in place.
do
  local omarchy_glass = require("default.hypr.glass")
  package.loaded["default.hypr.glass"] = function()
    omarchy_glass()
    if hl.get_config("decoration.blur.enabled") then
      hl.config({ decoration = { blur = vitro_blur } })
    elseif vitro_blur.enabled == false then
      hl.config({ decoration = { blur = { enabled = false } } })
    end
  end
end

hl.config({
  general = {
    border_size = 1,
    col = {
      active_border = active_border_color,
      inactive_border = inactive_border_color,
    },
  },

  group = {
    col = {
      border_active = active_border_color,
      border_inactive = inactive_border_color,
    },
  },

  decoration = {
    -- macOS windows have large, continuous (squircle-like) corners.
    rounding = 14,
    rounding_power = 3,

    -- A big, soft shadow lifts the focused window; others sit lower.
    shadow = {
      enabled = true,
      range = 42,
      render_power = 3,
      offset = "0 12",
      color = light and "rgba(00000038)" or "rgba(0000006b)",
      color_inactive = light and "rgba(0000001c)" or "rgba(00000038)",
    },

    blur = vitro_blur,
  },
})

-- Motion: windows grow in from 94% and fade, like a macOS window opening.
-- Short critically damped curves avoid long sub-pixel tails at high refresh rates.
hl.curve("vitroOut", { type = "bezier", points = { { 0.22, 0.88 }, { 0.38, 1 } } })
hl.curve("vitroMove", { type = "bezier", points = { { 0.2, 0.9 }, { 0.38, 1 } } })

hl.animation({ leaf = "windowsIn", enabled = true, speed = 2.2, bezier = "vitroOut", style = "popin 94%" })
hl.animation({ leaf = "windowsOut", enabled = true, speed = 1.3, bezier = "vitroOut", style = "popin 96%" })
hl.animation({ leaf = "windowsMove", enabled = true, speed = 2.4, bezier = "vitroMove" })
hl.animation({ leaf = "fadeIn", enabled = true, speed = 1.8, bezier = "vitroOut" })
hl.animation({ leaf = "fadeOut", enabled = true, speed = 1.2, bezier = "vitroOut" })
hl.animation({ leaf = "fade", enabled = true, speed = 1.8, bezier = "vitroOut" })
hl.animation({ leaf = "border", enabled = true, speed = 1.4, bezier = "vitroOut" })
hl.animation({ leaf = "layersIn", enabled = true, speed = 1.8, bezier = "vitroOut", style = "popin 96%" })
hl.animation({ leaf = "layersOut", enabled = true, speed = 1.1, bezier = "vitroOut", style = "fade" })

-- Menus, notifications and bar popups are frosted, like macOS menus. The bar
-- itself stays clear; only its popups are blurred.
hl.layer_rule({
  match = { namespace = "^(omarchy-menu|omarchy-notifications|omarchy-osd|omarchy-polkit|omarchy-reminders|omarchy-clipboard|omarchy-emojis|omarchy-keyboard-panel|omarchy-dock-apps)$" },
  blur = true,
  ignore_alpha = 0.3,
})
hl.layer_rule({
  match = { namespace = "^omarchy-bar$" },
  blur_popups = true,
  ignore_alpha = 0.3,
})

-- See-through windows, chosen with `vitro glass`. Saved in
-- ~/.local/state/vitro/glass so it survives theme switches back to Vitro.
local function glass_level()
  return read_state(state_dir .. "/vitro/glass") or "subtle"
end

local opacity = ({
  subtle = "0.96 0.92",
  frosted = "0.88 0.82",
})[glass_level()]

if opacity then
  o.window(".*", { opacity = opacity })
  -- Video, games, images, picture-in-picture and fullscreen windows stay solid and skip blur.
  local function keep_solid(match)
    o.window(match, { opacity = "1.0 override 1.0 override", no_blur = true })
  end
  keep_solid("(mpv|vlc|omaview|steam_app_.*|steam_proton|gamescope|imv|org\\.gnome\\.Loupe)")
  keep_solid("(^.+-youtube\\.com__.*$|^.+-www\\.netflix\\.com__.*$|^.+-www\\.bilibili\\.com__.*$|^.+-www\\.twitch\\.tv__.*$|^.+-app\\.zoom\\.us__wc_home.*$)")
  keep_solid({ tag = "game" })
  keep_solid({ tag = "pip" })
  keep_solid({ content = "video" })
  keep_solid({ content = "game" })
  keep_solid({ fullscreen = true })
end
