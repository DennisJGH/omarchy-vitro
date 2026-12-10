"""A drop-in `gum confirm` with pill-shaped buttons, for the Vitro theme.

A terminal draws every cell as a rectangle, so gum's buttons are square. This
draws each button with a half-circle character from the Nerd Font on both ends,
in the button's color, which reads as a pill. Keys, flags, colors and exit codes
follow gum confirm: 0 for the affirmative button, 1 for the negative one or
Esc, 130 for Ctrl+C.

Anything it does not understand (no terminal, an unknown flag) is handed to the
real gum, so a script never breaks.
"""
import os
import select
import sys
import termios
import time
import tty

REAL_GUM = "/usr/bin/gum"
LEFT_CAP, RIGHT_CAP = "", ""


def real_gum():
    os.execv(REAL_GUM, ["gum", "confirm", *sys.argv[1:]])


def parse(argv):
    opts = {"prompt": "Are you sure?", "yes": "Yes", "no": "No", "default": True,
            "timeout": 0.0, "show_output": False, "show_help": True}
    valued = {"--affirmative": "yes", "--negative": "no", "--timeout": "timeout"}
    i = 0
    positional = []
    while i < len(argv):
        arg = argv[i]
        name, eq, value = arg.partition("=")
        if name in valued:
            if not eq:
                i += 1
                if i >= len(argv):
                    return None
                value = argv[i]
            opts[valued[name]] = value
        elif name == "--default":
            opts["default"] = value.lower() not in ("false", "0", "no") if eq else True
        elif arg == "--show-output":
            opts["show_output"] = True
        elif arg in ("--show-help", "--no-show-help"):
            opts["show_help"] = arg == "--show-help"
        elif name.startswith(("--prompt.", "--selected.", "--unselected.", "--padding")):
            if not eq:
                i += 1  # Colors come from the theme's environment.
        elif arg.startswith("-"):
            return None
        else:
            positional.append(arg)
        i += 1
    if positional:
        opts["prompt"] = positional[0]
    timeout = str(opts["timeout"]).strip()
    try:
        if timeout.endswith("ms"):
            opts["timeout"] = float(timeout[:-2]) / 1000
        elif timeout.endswith("s"):
            opts["timeout"] = float(timeout[:-1])
        else:
            opts["timeout"] = float(timeout or 0)
    except ValueError:
        return None
    return opts


def rgb(value, fallback):
    value = (value or fallback).lstrip("#")
    if len(value) != 6:
        value = fallback.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def fg(c):
    return f"\x1b[38;2;{c[0]};{c[1]};{c[2]}m"


def bg(c):
    return f"\x1b[48;2;{c[0]};{c[1]};{c[2]}m"


RESET = "\x1b[0m"
env = os.environ.get
prompt_fg = rgb(env("GUM_CONFIRM_PROMPT_FOREGROUND"), "#f5f5f7")
on_fg = rgb(env("GUM_CONFIRM_SELECTED_FOREGROUND"), "#ffffff")
on_bg = rgb(env("GUM_CONFIRM_SELECTED_BACKGROUND"), "#0a84ff")
off_fg = rgb(env("GUM_CONFIRM_UNSELECTED_FOREGROUND"), "#f5f5f7")
off_bg = rgb(env("GUM_CONFIRM_UNSELECTED_BACKGROUND"), "#3a3a3c")
muted = rgb(env("GUM_FILTER_PLACEHOLDER_FOREGROUND"), "#636366")


def pill(label, active):
    f, b = (on_fg, on_bg) if active else (off_fg, off_bg)
    return f"{fg(b)}{LEFT_CAP}{bg(b)}{fg(f)}  {label}  {RESET}{fg(b)}{RIGHT_CAP}{RESET}"


def frame(opts, yes_selected, remaining):
    yes = opts["yes"]
    if remaining is not None:
        yes = f"{yes} ({int(remaining) + 1}s)" if yes_selected else yes
    lines = [
        f"\x1b[1m{fg(prompt_fg)}{opts['prompt']}{RESET}",
        "",
        f"{pill(yes, yes_selected)}  {pill(opts['no'], not yes_selected)}",
    ]
    if opts["show_help"]:
        y, n = opts["yes"], opts["no"]
        lines += ["", f"{fg(muted)}←→ toggle • enter submit • y {y} • n {n}{RESET}"]
    return lines


def main():
    opts = parse(sys.argv[1:])
    if opts is None:
        real_gum()
    try:
        tty_fd = os.open("/dev/tty", os.O_RDWR)
    except OSError:
        real_gum()
    out = os.fdopen(tty_fd, "w", buffering=1, closefd=False)
    saved = termios.tcgetattr(tty_fd)
    yes_selected = opts["default"]
    deadline = time.monotonic() + opts["timeout"] if opts["timeout"] > 0 else None
    drawn = 0
    result = None

    def draw():
        nonlocal drawn
        remaining = max(0.0, deadline - time.monotonic()) if deadline else None
        lines = frame(opts, yes_selected, remaining)
        if drawn:
            out.write(f"\x1b[{drawn - 1}F")
        out.write("\r" + "\r\n".join("\x1b[2K" + line for line in lines))
        out.flush()
        drawn = len(lines)

    try:
        tty.setraw(tty_fd)
        out.write("\x1b[?25l")
        draw()
        pending = b""
        while result is None:
            wait = 0.25 if deadline else None
            ready, _, _ = select.select([tty_fd], [], [], wait)
            if deadline and time.monotonic() >= deadline:
                result = 0 if yes_selected else 1
                break
            if not ready:
                draw()
                continue
            pending += os.read(tty_fd, 16)
            while pending and result is None:
                if pending.startswith((b"\x1b[C", b"\x1b[D", b"\x1bOC", b"\x1bOD")):
                    yes_selected = not yes_selected
                    pending = pending[3:]
                elif pending == b"\x1b":
                    ready, _, _ = select.select([tty_fd], [], [], 0.05)
                    if ready:
                        pending += os.read(tty_fd, 16)
                        continue
                    result = 1
                elif pending.startswith(b"\x1b"):
                    pending = pending[1:]
                else:
                    key, pending = pending[:1], pending[1:]
                    if key == b"\x03":
                        result = 130
                    elif key in (b"\r", b"\n"):
                        result = 0 if yes_selected else 1
                    elif key in (b"h", b"l", b"\t"):
                        yes_selected = not yes_selected
                    elif key.lower() == b"y":
                        yes_selected, result = True, 0
                    elif key.lower() == b"n":
                        yes_selected, result = False, 1
                    elif key == b"q":
                        result = 1
            draw()
    finally:
        termios.tcsetattr(tty_fd, termios.TCSADRAIN, saved)
        if drawn:
            out.write(f"\x1b[{drawn - 1}F\x1b[J")
        out.write("\x1b[?25h")
        out.flush()
    if opts["show_output"] and result != 130:
        print(opts["prompt"])
        print(opts["yes"] if result == 0 else opts["no"])
    sys.exit(result)


if __name__ == "__main__":
    main()
