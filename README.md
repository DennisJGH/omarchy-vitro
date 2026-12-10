# Vitro for Omarchy

A glass theme for [Omarchy](https://omarchy.org/). Vitro gives the desktop a
macOS-style look and keeps Omarchy's tiling as it is.

![Vitro desktop with four tiled windows](preview.png)

## What you get

- **Windows:** large rounded corners, a thin light edge, soft shadows and
  frosted glass. Video, games and fullscreen windows stay solid.
- **Bar, menus and notifications:** a clear top bar and frosted popups, drawn
  in the Inter font.
- **Dark and light appearance:** each with its own colors and wallpapers.
- **Six 4K wallpapers:** silk ribbons, rendered by `bin/render-wallpaper.py`.
- **App icons:** every app keeps its own icon and colors, cut to one shared
  rounded shape. A newly installed app gets its icon automatically.
- **About screen:** `fastfetch` shows a centered summary with the Omarchy logo.
- **Terminal prompts:** Omarchy's terminal questions, like "Continue with
  update?", use a blue default button and a grey second button.
- **Optional dock, launcher, alerts and popups:** a dock with a glass platter,
  a launcher in the style of Raycast, a rounded alert for every confirmation
  pop-up, and pill-shaped volume and brightness popups.
- **Optional pill buttons in the terminal:** see `vitro pills` below.

## Requirements

- Omarchy 4.6 or newer.
- These packages: `inter-font`, `python-pillow`, `python-numpy`, `fastfetch`
  and `jq`. The installer tells you which ones are missing.

## Install

```bash
git clone https://github.com/DennisJGH/omarchy-vitro.git
cd omarchy-vitro
./install.sh
omarchy theme set Vitro
```

To also install the dock, the launcher and the alerts:

```bash
./install.sh --plugins
```

Run `./install.sh` again after a `git pull` to update.

### Colors and wallpapers only

```bash
omarchy theme install https://github.com/DennisJGH/omarchy-vitro.git
omarchy theme set Vitro
```

This way is quick, but it is not the full theme. Omarchy removes all Lua files
and scripts from a theme that it installs from a repository. You get the
colors, the wallpapers and the bar style. You do not get the window style, the
`vitro` command, the Inter font in the bar or the app icons.

## Settings

Open the Omarchy menu and go to **Style > Vitro**, or use the `vitro` command:

| Command | What it does |
| --- | --- |
| `vitro appearance dark` or `light` | Switches between the dark and light look |
| `vitro glass off`, `subtle` or `frosted` | Sets how see-through windows, menus and notifications are |
| `vitro frost off`, `light`, `medium` or `strong` | Sets how strong the blur behind glass is |
| `vitro icons on` or `off` | Turns the Vitro app icons on or off |
| `vitro icons color` or `mono` | Keeps each app's colors, or draws all icons in one color |
| `vitro dialogs on` or `off` | Uses Vitro's alert, or Omarchy's own pop-up, when a plugin asks you to confirm |
| `vitro pills on` or `off` | Pill buttons and round boxes in Omarchy's terminal prompts, or Omarchy's square ones |

Each command without a value prints the current setting.

For a clear bar like in the preview, run:

```bash
omarchy bar background none
```

## Dock, launcher and popups

`./install.sh --plugins` makes your own copy of Omarchy's dock, menu and
on-screen display (OSD, the volume and brightness popup) plugins with
`omarchy plugin clone`, and puts the Vitro versions of the files into them.
The copies are named `<your-user>.dock`, `<your-user>.menu` and
`<your-user>.osd`.

The Vitro files are based on the plugins in Omarchy 4.6.0. A later Omarchy
version can change these plugins. If the dock or the launcher stops working
after an Omarchy update, remove the copies. Omarchy then uses its own plugins
again:

```bash
omarchy plugin remove "$USER.dock"
omarchy plugin remove "$USER.menu"
omarchy plugin remove "$USER.osd"
```

## Pill buttons in the terminal

A terminal draws every character as a rectangle, so `gum`, the tool behind
Omarchy's terminal prompts, can only draw square buttons. `vitro pills on`
copies a small wrapper to `/usr/local/bin/gum`. While Vitro is the current
theme, the wrapper does two things:

- `gum confirm` gets a half-circle character from the Nerd Font on each end of
  a button, so the button looks like a pill.
- `gum style` draws boxes with round corners.

The keys and exit codes stay the same as in `gum`. For every other theme and
every other `gum` command, the wrapper runs the real `gum` unchanged. Omarchy
starts these prompts outside your shell, so the wrapper must be in
`/usr/local/bin`. That is why `vitro pills on` and `off` ask for your password.
It needs a Nerd Font as the terminal font, which is Omarchy's default.

## Alerts

Omarchy draws its confirmation pop-up, for example "Remove Claude?" in the
Agents panel, from one shared file that a plugin cannot replace. `vitro dialogs
on` therefore makes a copy of each Omarchy plugin that shows this pop-up and
puts Vitro's alert in it. Today these are the Agents panel, the clipboard and
the image picker.

A copy differs from the original only in the name of the pop-up. After every
Omarchy update a hook makes the copies again from the new originals, so they do
not fall behind. `vitro dialogs off` removes the copies.

## What the installer changes

`install.sh` only writes inside your home folder:

- `~/.config/omarchy/themes/vitro/`: the theme.
- `~/.config/omarchy/bin/vitro` and `vitro-about`: links to the commands.
- `~/.config/omarchy/hooks/theme-set.d/` and `font-set.d/`: `vitro-hook.sh`.
  The hook turns the bar font, the `fastfetch` layout and the glass settings on
  while Vitro is active, and off for every other theme.
- `~/.config/omarchy/extensions/omarchy-menu.jsonc`: a marked block with the
  Vitro menu rows.
- `~/.config/systemd/user/vitro-icons.path` and `vitro-icons.service`: a
  service that makes an icon for a newly installed app.
- `~/.config/omarchy/hooks/post-update.d/vitro-dialogs.hook`: makes the alert
  copies again after an Omarchy update. It does nothing while the alerts are
  off.

`vitro pills on` is the only command that writes outside your home folder: it
adds the file `/usr/local/bin/gum`. `vitro pills off` removes it.

With `--plugins`, it also adds plugin copies named `<your-user>.<plugin>` in
`~/.config/omarchy/plugins/`.

## Uninstall

Switch to another theme first. Then run:

```bash
./uninstall.sh
```

## Credits

- The dock and launcher files in `plugins/` are changed copies of plugins from
  [Omarchy](https://github.com/omacom/omarchy), MIT License, copyright David
  Heinemeier Hansson. See `plugins/LICENSE-omarchy.txt`.
- `sources/synara.png` is the Synara app icon, MIT License. See
  `sources/LICENSE-synara.txt`.
- The launcher layout is inspired by
  [TinyCast](https://github.com/abue-ammar/tinycast) and Raycast.

Vitro is not made by Apple and has no connection to Apple. It uses no Apple
artwork, icons or fonts.

## License

MIT. See [LICENSE](LICENSE).
