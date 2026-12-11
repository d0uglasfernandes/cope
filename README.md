# Cope

**English** · [Português (BR)](README.pt-BR.md) · [Español](README.es.md)

Speed and counter-strafe overlay on top of a CS2 **demo replay**.
Shows a speed graph (±2 s) with the weapon's 34% line, the WASD/Shift/Ctrl/Space keys and the mouse, and marks every shot (accurate or inaccurate) and every hit.

Windows only. Personal/offline use.

## Requirements

- Windows 10/11
- Python **3.11** ([python.org](https://www.python.org/downloads/)). During installation, check "Add python.exe to PATH".
- CS2 installed

## Installation (once)

In `cmd.exe`, inside the project folder:

```
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

## Set up CS2

In Steam: CS2 → Properties → Launch Options:

```
-insecure -netconport 2121
```

- `-insecure` is **required**. The tool reads the game's memory and refuses to run without this option.
  **With `-insecure` you can't join VAC-secured servers.** Remove the option before playing online.
- `-netconport 2121` is optional. With it, clicking the graph jumps the demo to that tick. Without it, everything else works.
- Display mode: **"Fullscreen Windowed"** or windowed. In exclusive fullscreen the overlay doesn't show up.

## Usage

1. Open CS2 and play the demo (`playdemo replays/NAME`).
2. In `cmd.exe`, in the project folder:
   ```
   .venv\Scripts\python cope.py
   ```
3. In the control window, click **Folder…** and pick the CS2 replays folder. It's saved in `cope_config.json`, so you only do this the first time.
   Steam's default is `C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive\game\csgo\replays`.
4. Pick the same demo and click **Load**. The first time each demo is opened is slow (parsing); after that it's cached in a `.cope.parquet` next to the `.dem`.

Shortcuts:

| Key | Action |
|---|---|
| F8 | show/hide the overlay |
| F9 | switch between following the spectated player and a fixed player |
| Alt + mouse wheel (over the overlay) | make the overlay bigger/smaller |
| Drag | move the overlay |

To quit, close the control window or press Ctrl+C in the console.

Premier demos only. Weapons: rifles and Deagle.

## Language

English by default; Portuguese (BR) and Spanish are also available. Change it in the **Language** field of the control window —
it applies immediately (window and overlay) and is saved in `cope_config.json`.

## After a CS2 patch

If the tool stops reading data (zeroed values or errors), the memory offsets changed. Update them with:

```
.venv\Scripts\python update_offsets.py
```

It downloads the offsets from the public [cs2-dumper](https://github.com/a2x/cs2-dumper) project into `offsets.json`.

## Other scripts

Without the `demo.dem` argument, the scripts below look in the fixed `REPLAYS` folder set in `parse_demo.py`.

- `parse_demo.py [demo.dem] [--player NAME] [--round N] [--csv output.csv]`: demo analysis in the console, without the game.
- Tests: `.venv\Scripts\python -m unittest`
