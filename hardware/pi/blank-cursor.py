#!/usr/bin/env python3
"""Install an invisible mouse cursor for the kiosk.

cage draws its own default cursor in the middle of the screen, and touch
input never moves or hides it. cage looks up cursor images in
~/.local/share/icons/default/cursors/ before the system themes, so a fully
transparent cursor there makes the cursor invisible for this user only.

Run once on the Pi (as the kiosk user), then restart the kiosk: pkill cage
To undo: rm -r ~/.local/share/icons/default
"""
import struct
from pathlib import Path

XCURSOR_IMAGE = 0xFFFD0002
SIZE = 24  # nominal cursor size; any image is fine since it is invisible


def blank_xcursor() -> bytes:
    """A 1x1 fully transparent cursor in the Xcursor file format."""
    file_header = struct.pack("<4sIII", b"Xcur", 16, 0x10000, 1)  # magic, header size, version, entries
    toc_entry = struct.pack("<III", XCURSOR_IMAGE, SIZE, 16 + 12)  # type, size, offset of the image
    image_header = struct.pack(
        "<9I", 36, XCURSOR_IMAGE, SIZE, 1,  # header size, type, size, version
        1, 1,                               # width, height
        0, 0,                               # hotspot x, y
        0,                                  # animation delay
    )
    pixel = struct.pack("<I", 0x00000000)   # ARGB, alpha 0 = transparent
    return file_header + toc_entry + image_header + pixel


def main() -> None:
    cursors = Path.home() / ".local/share/icons/default/cursors"
    cursors.mkdir(parents=True, exist_ok=True)
    data = blank_xcursor()
    # "default" is the name newer compositors use, "left_ptr" the older one.
    for name in ("default", "left_ptr"):
        (cursors / name).write_bytes(data)
    print(f"Invisible cursor installed in {cursors}")


if __name__ == "__main__":
    main()
