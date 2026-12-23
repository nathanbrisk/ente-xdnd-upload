#!/usr/bin/env python3
"""
Programmatic XDnD file drop onto a target X11 window.

Implements the X11 drag-and-drop protocol to simulate a real drag-and-drop
from a file manager. This is the only reliable way to trigger file uploads
in web apps (like Ente Photos) that require real OS-level file drops —
programmatic approaches via JavaScript DataTransfer or React internals
fail because the browser's encryption/upload pipeline requires files
from a trusted drag-and-drop or file picker flow.

Requirements:
  - X11 display server (Wayland not supported)
  - python3-xlib: pip install python-xlib
  - xdotool: sudo apt install xdotool

Usage:
  xdnd-drop.py <file_or_dir> [file_or_dir ...] [--target 'Window Name'] [--wid <window_id>]

Examples:
  # Drop all files in a directory onto a window found by name
  xdnd-drop.py ~/photos/vacation/ --target "Ente Photos"

  # Drop specific files onto a window by X11 window ID
  xdnd-drop.py photo1.jpg photo2.jpg --wid 121634819

  # Find the Chrome window ID first
  xdotool search --name "Ente Photos"
"""
import sys
import os
import struct
import time
import subprocess
from Xlib import X, display, Xatom
from Xlib.protocol import event


def find_window_by_name(d, root, name_substr):
    """Find a window whose name contains the given substring."""
    try:
        wm_name = root.get_wm_name()
        if wm_name and name_substr.lower() in wm_name.lower():
            return root
    except Exception:
        pass
    try:
        children = root.query_tree().children
    except Exception:
        return None
    for child in children:
        result = find_window_by_name(d, child, name_substr)
        if result:
            return result
    return None


def get_window_geometry(window):
    """Get absolute position and size of a window."""
    geo = window.get_geometry()
    coords = window.translate_coords(window.query_tree().root, 0, 0)
    return -coords.x, -coords.y, geo.width, geo.height


def xdnd_drop(file_paths, target_name="Ente Photos", target_wid=None):
    """Perform an XDnD drop of files onto the target window."""
    d = display.Display()
    root = d.screen().root

    if target_wid:
        target = d.create_resource_object('window', target_wid)
        target_id = target_wid
        print(f"Using window ID: 0x{target_id:x}")
    else:
        target = find_window_by_name(d, root, target_name)
        if not target:
            print(f"Window '{target_name}' not found")
            sys.exit(1)
        target_id = target.id
        print(f"Found target window: {target_name} (0x{target_id:x})")

    x, y, w, h = get_window_geometry(target)
    drop_x = x + w // 2
    drop_y = y + h // 2
    print(f"Drop target: ({drop_x}, {drop_y})")

    source = root.create_window(
        0, 0, 1, 1, 0,
        X.CopyFromParent, X.InputOutput, X.CopyFromParent,
        event_mask=X.PropertyChangeMask | X.StructureNotifyMask
    )

    XdndAware = d.intern_atom('XdndAware')
    XdndEnter = d.intern_atom('XdndEnter')
    XdndPosition = d.intern_atom('XdndPosition')
    XdndStatus = d.intern_atom('XdndStatus')
    XdndDrop = d.intern_atom('XdndDrop')
    XdndFinished = d.intern_atom('XdndFinished')
    XdndActionCopy = d.intern_atom('XdndActionCopy')
    XdndSelection = d.intern_atom('XdndSelection')
    XdndTypeList = d.intern_atom('XdndTypeList')
    text_uri_list = d.intern_atom('text/uri-list')

    try:
        prop = target.get_full_property(XdndAware, Xatom.ATOM)
        if prop:
            version = struct.unpack('I', prop.value[:4])[0] if len(prop.value) >= 4 else prop.value[0]
            print(f"Target supports XDnD version {version}")
        else:
            print("Warning: Target may not support XDnD (no XdndAware property)")
    except Exception as e:
        print(f"Warning: Could not check XdndAware: {e}")

    uris = "\r\n".join(f"file://{os.path.abspath(p)}" for p in file_paths) + "\r\n"
    uri_bytes = uris.encode('utf-8')

    source.change_property(XdndTypeList, Xatom.ATOM, 32, [text_uri_list])
    source.change_property(XdndSelection, text_uri_list, 8, uri_bytes)
    source.set_selection_owner(XdndSelection, X.CurrentTime)
    d.sync()

    xdnd_version = 5

    # Move real pointer to target — Chrome uses pointer position for hit-testing
    subprocess.run(['xdotool', 'mousemove', str(drop_x), str(drop_y)], check=True)
    time.sleep(0.2)

    # Grab pointer to simulate drag-in-progress
    source.grab_pointer(
        True,
        X.ButtonPressMask | X.ButtonReleaseMask | X.PointerMotionMask,
        X.GrabModeAsync, X.GrabModeAsync,
        X.NONE, X.NONE, X.CurrentTime
    )
    d.sync()

    def handle_selection_request(ev):
        """Respond to SelectionRequest with URI data."""
        requestor = d.create_resource_object('window', ev.requestor)
        requestor.change_property(ev.property, text_uri_list, 8, uri_bytes)
        resp = event.SelectionNotify(
            time=ev.time, requestor=ev.requestor,
            selection=ev.selection, target=ev.target, property=ev.property
        )
        requestor.send_event(resp, event_mask=X.NoEventMask)
        d.sync()

    # Send XdndEnter (only advertise text/uri-list)
    flags = (xdnd_version << 24) | 0
    cm = event.ClientMessage(
        window=target_id, client_type=XdndEnter,
        data=(32, [source.id, flags, text_uri_list, 0, 0])
    )
    target.send_event(cm, event_mask=X.NoEventMask)
    d.sync()
    print("Sent XdndEnter")
    time.sleep(0.1)

    # Send multiple XdndPosition messages to simulate drag movement
    for offset in [(-50, -50), (-25, -25), (0, 0)]:
        px = drop_x + offset[0]
        py = drop_y + offset[1]
        coords = (px << 16) | (py & 0xFFFF)
        cm = event.ClientMessage(
            window=target_id, client_type=XdndPosition,
            data=(32, [source.id, 0, coords, X.CurrentTime, XdndActionCopy])
        )
        target.send_event(cm, event_mask=X.NoEventMask)
        d.sync()
        time.sleep(0.1)
        while d.pending_events():
            ev = d.next_event()
            if ev.type == X.ClientMessage and ev.client_type == XdndStatus:
                accept_flag = ev.data[1][1] & 1
                print(f"  XdndStatus at ({px},{py}): accept={accept_flag}")
            elif ev.type == X.SelectionRequest:
                handle_selection_request(ev)

    print("Sent XdndPosition (3 positions)")

    # Wait for final XdndStatus
    accepted = False
    timeout = time.time() + 3
    while time.time() < timeout:
        if d.pending_events():
            ev = d.next_event()
            if ev.type == X.ClientMessage and ev.client_type == XdndStatus:
                accept_flag = ev.data[1][1] & 1
                print(f"Received XdndStatus: accept={accept_flag}")
                accepted = bool(accept_flag)
                break
            elif ev.type == X.SelectionRequest:
                handle_selection_request(ev)
        else:
            time.sleep(0.05)

    if not accepted:
        print("Target did not accept the drop position. Trying drop anyway...")

    time.sleep(0.5)

    # Send XdndDrop
    cm = event.ClientMessage(
        window=target_id, client_type=XdndDrop,
        data=(32, [source.id, 0, X.CurrentTime, 0, 0])
    )
    target.send_event(cm, event_mask=X.NoEventMask)
    d.sync()
    print("Sent XdndDrop")

    # Wait for XdndFinished, handling SelectionRequests
    finished = False
    timeout = time.time() + 5
    while time.time() < timeout:
        if d.pending_events():
            ev = d.next_event()
            if ev.type == X.ClientMessage and ev.client_type == XdndFinished:
                print("Received XdndFinished — drop complete!")
                finished = True
                break
            elif ev.type == X.SelectionRequest:
                print(f"SelectionRequest for {d.get_atom_name(ev.target)}")
                handle_selection_request(ev)
        else:
            time.sleep(0.05)

    if not finished:
        print("Did not receive XdndFinished within timeout (may still have worked)")

    d.ungrab_pointer(X.CurrentTime)
    d.sync()
    source.destroy()
    d.sync()
    d.close()


def main():
    if len(sys.argv) < 2:
        print("Usage: xdnd-drop.py <file_or_dir> [file_or_dir ...] [--target 'Window Name'] [--wid <window_id>]")
        sys.exit(1)

    target_name = "Ente Photos"
    target_wid = None
    paths = []
    i = 1
    while i < len(sys.argv):
        if sys.argv[i] == '--target' and i + 1 < len(sys.argv):
            target_name = sys.argv[i + 1]
            i += 2
            continue
        if sys.argv[i] == '--wid' and i + 1 < len(sys.argv):
            target_wid = int(sys.argv[i + 1])
            i += 2
            continue
        arg = sys.argv[i]
        if os.path.isdir(arg):
            for f in sorted(os.listdir(arg)):
                fp = os.path.join(arg, f)
                if os.path.isfile(fp):
                    paths.append(fp)
        elif os.path.isfile(arg):
            paths.append(arg)
        else:
            print(f"Warning: {arg} not found")
        i += 1

    if not paths:
        print("No files found.")
        sys.exit(1)

    print(f"Dropping {len(paths)} file(s) onto '{target_name}':")
    for p in paths[:5]:
        print(f"  {os.path.basename(p)}")
    if len(paths) > 5:
        print(f"  ... and {len(paths) - 5} more")

    xdnd_drop(paths, target_name, target_wid)


if __name__ == "__main__":
    main()
