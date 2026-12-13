# Key map

The device's buttons and rotary encoder are read by an Arduino UNO R4,
which acts as a USB keyboard. Each input sends an ordinary key press, and
the app turns the key into a named action. Pages listen for the action,
not the key, so changing a key or pin never affects them.

| Control               | Pin            | Key          | Action  |
| --------------------- | -------------- | ------------ | ------- |
| Next button           | D2             | `ArrowRight` | `next`  |
| Back button           | D3             | `ArrowLeft`  | `prev`  |
| Button 3              | D4             | `PageUp`     | `aux1`  |
| Button 4              | D5             | `PageDown`   | `aux2`  |
| Encoder press         | D6             | `Enter`      | `press` |
| Encoder clockwise     | D7 (A), D8 (B) | `ArrowUp`    | `up`    |
| Encoder anticlockwise | D7 (A), D8 (B) | `ArrowDown`  | `down`  |

By default `aux1` goes back to the previous web page and `aux2` goes forward,
like a browser's back and forward buttons. A page can override this by
handling the event itself. What `press`, `up` and `down` do is up to each
page.

## Wiring

Each button is wired between its pin and GND. The encoder's middle pin (C)
goes to GND. The Arduino's internal pull-up resistors are used, so no
external resistors are needed.

## Why these keys

Only layout-independent keys are used (arrows, Page Up/Down, Enter). A USB
keyboard sends key positions, not characters, so a key like `+` could come
out differently if the Pi uses the Estonian layout.

A laptop keyboard sends the same keys, so the app can be developed and
tested without the hardware. On a Mac, Page Up/Down is `fn + ↑` / `fn + ↓`.

## Using the actions in a page

Listen for the action, not the key. Call `preventDefault()` when the page
handled it; the key's normal browser behaviour (e.g. arrows scrolling the
page) is then cancelled too. Actions no page handles keep the normal
behaviour.

    document.addEventListener("device:next", (event) => {
        showNextParagraph();
        event.preventDefault();
    });

- `press`, `aux1` and `aux2` fire once per press; holding the key does not
  repeat them. `next`, `prev`, `up` and `down` repeat while held.
- While a text field has focus (e.g. PIN entry), no actions fire; keys work
  in the field as usual.
- Key combinations with Ctrl, Alt, Shift or Cmd are ignored.

The mapping is in `app/static/js/device-keys.js`.

## Encoder wiring

The EC11 encoder has 5 legs:

- Rotation side (3 legs): A → D7, middle C → GND, B → D8.
  If clockwise sends ArrowDown, swap A and B.
- Push switch side (2 legs): one → D6, the other → GND
  (can be bridged to C to save a wire).

## Uploading the firmware

While the firmware runs, the board acts as a keyboard and has no serial
port, so PlatformIO can't find it. To upload:

1. Double-press the reset button; the LED starts pulsing (bootloader).
2. Click Upload in PlatformIO.

If PlatformIO picks the wrong port (e.g. Bluetooth), run
`command ls /dev/cu.*` to find the board's `cu.usbmodem…` port and add
`upload_port = /dev/cu.usbmodem…` to `platformio.ini` locally. Don't
commit that line; the port name differs per board and computer.