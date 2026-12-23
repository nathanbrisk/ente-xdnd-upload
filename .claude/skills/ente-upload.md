---
name: ente-upload
description: Upload photos and videos to Ente Photos via XDnD protocol and Chrome browser automation. Use when asked to upload files to Ente, create Ente albums, or batch-upload photos/videos to Ente Photos.
---

# Ente Photos Upload via XDnD

Upload photos and videos to Ente Photos using the X11 drag-and-drop (XDnD) protocol to simulate real file drops onto the Chrome browser. This is the only reliable automated method — JavaScript-based approaches fail because Ente's end-to-end encryption pipeline requires files from a trusted OS-level drag-and-drop or native file picker.

## Prerequisites

- **X11 display server** (not Wayland)
- **python-xlib**: `pip install python-xlib`
- **xdotool**: `sudo apt install xdotool`
- **Chrome** with Ente Photos open and logged in
- **Claude in Chrome** extension connected

## How It Works

1. The `xdnd-drop.py` script creates an X11 source window, owns the `XdndSelection`, and sends XDnD protocol messages (Enter → Position → Drop) to Chrome's window
2. Chrome receives real `file://` URIs via the selection mechanism, creating genuine `File` objects
3. Ente's react-dropzone handler fires with trusted files, triggering the "Upload to Ente" dialog
4. Claude clicks "Start upload" via JavaScript, and Ente's encryption + upload pipeline processes the files

## Upload Flow

For each album/folder:

### Step 1: Ensure the album exists in Ente

Navigate to the Albums view and check if the album exists. If not, create it:

```javascript
// In Claude-in-Chrome javascript_tool
// Click "New album" in the albums sidebar, then:
const input = document.querySelector('input[type="text"]');
const nativeSetter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
nativeSetter.call(input, 'Album Name');
input.dispatchEvent(new Event('input', { bubbles: true }));
document.querySelector('button').click(); // Click Create
```

### Step 2: Navigate to the album

Click the album in the sidebar or navigate directly by URL.

### Step 3: Find Chrome's X11 window ID

```bash
xdotool search --name "Ente Photos"
```

### Step 4: Drop files via XDnD

```bash
python3 xdnd-drop.py /path/to/photos/folder/ --wid <CHROME_WINDOW_ID>
```

### Step 5: Click "Start upload" in the dialog

Wait 3 seconds for the dialog to appear, then:

```javascript
// In Claude-in-Chrome javascript_tool
const btn = Array.from(document.querySelectorAll('button'))
  .find(b => b.textContent.trim() === 'Start upload');
if (btn) { btn.click(); 'Clicked Start upload'; }
```

### Step 6: Wait for upload to complete

Take a screenshot after 10-30 seconds (depending on file count/size). Look for the "Upload complete" toast at bottom-right. The album header will show the updated memory count.

## Important Notes

- **Only advertise `text/uri-list`** in XdndEnter — do not include `text/plain`, or Chrome may treat the drop as a URL navigation instead of a file drop
- **Move the real pointer** with `xdotool mousemove` before sending XDnD messages — Chrome uses the actual pointer position for hit-testing
- **Grab the pointer** to simulate a drag-in-progress state
- **Send 3 XdndPosition messages** with offsets simulating movement toward center — the first may be rejected
- **Large folders** (1000+ files): the XDnD drop may need to be split into batches of ~500 files
- **Duplicate detection**: Ente automatically skips files it has already uploaded (shown as "X skipped" in the upload toast)
- **Album naming**: Use `&` → `and` in album names for cleaner URLs

## Troubleshooting

- **Dialog appears but upload doesn't start**: Make sure you click "Start upload" via JavaScript (`button.click()`), not by coordinate click — the XDnD may have moved the mouse
- **No dialog appears**: The drop was accepted but Chrome treated it as a URL. Ensure only `text/uri-list` is in the XdndEnter types list (not `text/plain`)
- **"Drop to backup your files" overlay stuck**: Click the X at top-right or reload the page
- **Window not found**: Use `--wid` with the numeric window ID from `xdotool search --name`
