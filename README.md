# ente-xdnd-upload

A Claude Code skill for uploading photos and videos to [Ente Photos](https://ente.io) via the X11 drag-and-drop (XDnD) protocol.

## Why

Ente Photos uses end-to-end encryption. Files must come through a trusted browser flow — the native file picker or a real OS-level drag-and-drop. JavaScript-based approaches (synthetic `DataTransfer`, React `onChange`, `onDrop` with programmatic `File` objects) all fail silently: the upload dialog may appear, but the encryption pipeline never fires.

This skill solves the problem by implementing the XDnD protocol directly via `python-xlib`, performing a real X11 drag-and-drop that Chrome treats identically to a user dragging files from a file manager.

## Requirements

- Linux with X11 (not Wayland)
- Python 3 with `python-xlib` (`pip install python-xlib`)
- `xdotool` (`sudo apt install xdotool`)
- Google Chrome with [Claude in Chrome](https://chromewebstore.google.com/detail/claude-in-chrome/jnldmkjfaopjnaopfkjipckhbklfoapd) extension
- An Ente Photos account, logged in at https://photos.ente.com

## Installation

### As a Claude Code skill

Add this repo as a project dependency or clone it into your skill path:

```bash
git clone https://github.com/nathanbrisk/ente-xdnd-upload.git
cd ente-xdnd-upload
pip install python-xlib
sudo apt install xdotool
```

Then in Claude Code, use `/ente-upload` or ask Claude to upload photos to Ente.

### Standalone

```bash
# Drop a folder of photos onto Chrome (Ente Photos tab)
python3 xdnd-drop.py ~/photos/vacation/ --target "Ente Photos"

# Or by window ID (more reliable)
WID=$(xdotool search --name "Ente Photos" | head -1)
python3 xdnd-drop.py ~/photos/vacation/ --wid $WID
```

## How It Works

1. `xdnd-drop.py` creates an X11 source window and owns the `XdndSelection`
2. It moves the real pointer to Chrome's center via `xdotool` (Chrome uses pointer position for hit-testing)
3. Sends XDnD protocol messages: `XdndEnter` → `XdndPosition` (3 positions, simulating drag movement) → `XdndDrop`
4. Chrome requests the selection data (`text/uri-list`) and creates real `File` objects from the `file://` URIs
5. Ente's `react-dropzone` handler fires with trusted files, showing the "Upload to Ente" dialog
6. Claude (or the user) clicks "Start upload" to begin encryption and upload

## Limitations

- **X11 only** — Wayland does not support the XDnD protocol. Use XWayland or the Ente desktop app instead.
- **Chrome only** — tested with Google Chrome. Firefox uses a different internal drag-and-drop implementation and may not work.
- **Very large drops** (1000+ files) may need to be split into batches.

## License

MIT
