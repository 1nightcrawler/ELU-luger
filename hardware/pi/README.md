# Raspberry Pi setup

Turns a Raspberry Pi 400 into the device: at power-on it starts the app and
shows it full-screen on the touchscreen.

- The app runs with **waitress** as a systemd service, reachable only from the Pi (`127.0.0.1:5000`).
- The Pi logs in automatically on its screen and starts **Chromium in kiosk mode** inside **cage**.
- If the app or the browser crashes, it restarts by itself.

## 1. Flash the SD card

Raspberry Pi Imager → device **Raspberry Pi 400**, OS **Raspberry Pi OS Lite (64-bit)**. In the custom settings:

- hostname `lugemisseade`, a username and password
- Wi-Fi (country EE), time zone `Europe/Tallinn`
- **enable SSH** (password); leave Raspberry Pi Connect off

Screen: micro-HDMI into the port next to the USB-C power port; the screen's micro-USB into a USB port (touch + power).

## 2. Log in and update

```bash
ssh user@lugemisseade.local
sudo apt update && sudo apt full-upgrade -y
sudo reboot
```

## 3. Install the app

```bash
sudo apt install -y git python3-venv nodejs npm cage chromium wlr-randr
git clone https://github.com/1nightcrawler/ELU-luger.git
cd ELU-luger
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
FLASK_CONFIG=production flask db upgrade
FLASK_CONFIG=production flask seed
npm ci
npx vite build
npx tailwindcss -i ./app/static/css/style.css -o ./app/static/dist/tailwind.css --config ./tailwind.config.js
```

The device uses the **production** config, with its own database `data.sqlite`.
`npx vite build` builds the icon bundle (`app/static/dist/app.js`); without it,
icons such as the back arrow are missing.

### Word lookup (Ekilex API key)

Holding a word on the reading page looks it up in Ekilex. Put the API key in
`.env` in the repository root (never commit it):

```bash
echo 'EKILEX_API_KEY=your-key' > .env
chmod 600 .env
```

The service reads this file (`EnvironmentFile=` in `lugemisseade.service`).
`flask run` and the scripts load it themselves via python-dotenv.

Lookups need internet. To make the demo text work offline (and instantly),
pre-fetch every word of it once while the Pi is online:

```bash
python scripts/build_word_cache.py content/demo/libahunt-act1.txt
```

This writes `content/demo/word_cache.json` (not in Git). Restart the service
afterwards. Running it again only fetches words that are still missing.

## 4. App service

```bash
sudo cp hardware/pi/lugemisseade.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now lugemisseade
systemctl status lugemisseade     # should be "active (running)"
```

If your username isn't `user`, change it in the service file first (3 places).

## 5. Kiosk

```bash
sudo raspi-config nonint do_boot_behaviour B2     # console auto-login
cat hardware/pi/kiosk-profile.sh >> ~/.profile
cp hardware/pi/kiosk-start.sh ~/ && chmod +x ~/kiosk-start.sh
sudo cp hardware/pi/90-ignore-hdmi-cec-input.rules /etc/udev/rules.d/   # no mouse cursor
sudo cp hardware/pi/91-touchscreen-rotate-180.rules /etc/udev/rules.d/  # touch matches the rotated screen
sudo reboot
```

After the reboot the app appears full-screen by itself.

`~/.profile` starts **cage**, which runs `~/kiosk-start.sh`: it rotates the
screen and opens Chromium. To show a different page at start-up, change the
URL at the end of `~/kiosk-start.sh` and run `pkill cage`. Keeping these
steps in a script avoids nested quotes in `~/.profile`, where a quoting
mistake leaves a black screen.

## Why there is no mouse cursor

The Pi's HDMI ports show up as HDMI-CEC input devices (`vc4-hdmi-0/1`, for TV
remote control) with "pointer" capability. That made cage and Chromium show a
cursor in the middle of the screen that touch never moves. The udev rule
`90-ignore-hdmi-cec-input.rules` makes libinput ignore those devices, so there
is no pointer and no cursor. A real USB mouse plugged in for debugging still
works.

Check the input devices with:

```bash
sudo apt install -y libinput-tools
sudo libinput list-devices | grep -E "^(Device|Capabilities)"
```

## Screen rotation

The screen is mounted upside down, so the kiosk rotates the picture 180°
(`wlr-randr --transform 180` in `kiosk-start.sh`, applied to every
connected output, so it works on either micro-HDMI port) and the udev rule
`91-touchscreen-rotate-180.rules` rotates the touch input to match. Both are
needed: rotating only the picture makes taps land in the opposite corner.
There is no automatic rotation (the device has no accelerometer).

For a different orientation, change `--transform` (`normal`, `90`, `180`,
`270`) and the touch matrix in the rule:

| Rotation | `LIBINPUT_CALIBRATION_MATRIX` |
| -------- | ----------------------------- |
| 0°       | `1 0 0 0 1 0`                 |
| 90°      | `0 -1 1 1 0 0`                |
| 180°     | `-1 0 1 0 -1 1`               |
| 270°     | `0 1 0 -1 0 1`                |

For 90° and 270°, if taps land in the wrong place, swap the two matrices
(the direction of a 90° turn differs between the tools).

After changing the rule: `sudo udevadm control --reload`,
`sudo udevadm trigger --action=change --subsystem-match=input`, then
`pkill cage`.

## Emergency access without SSH

If the Pi can't be reached over the network, put the SD card in a computer,
create an empty file named `nokiosk` on the `bootfs` partition, and boot the
Pi: it skips the kiosk and leaves a normal prompt on the screen. Delete the
file again to bring the kiosk back.

Without a card reader: press Ctrl+C repeatedly on the Pi's keyboard while it
boots, until a prompt appears instead of the kiosk.

Always shut down with `sudo poweroff` or Fn+F10 on the Pi 400 keyboard;
pulling the power can corrupt the SD card.

If Git on the Pi fails with errors like `bad object` or `object file ... is
empty`, the repository was damaged (usually by a power cut). Don't repair it;
move it aside and clone again:

```bash
sudo systemctl stop lugemisseade
cd ~ && mv ELU-luger ELU-luger-old
git clone https://github.com/1nightcrawler/ELU-luger.git
cp ELU-luger-old/data.sqlite ELU-luger-old/.env ELU-luger/
```

Then repeat section 3 from `python3 -m venv venv` (fresh venv and
`node_modules`), rebuild the word cache if used, and start the service.

## Updating the device

```bash
ssh user@lugemisseade.local
cd ELU-luger
git pull
source venv/bin/activate
pip install -r requirements.txt
FLASK_CONFIG=production flask db upgrade
npm ci
npx vite build
npx tailwindcss -i ./app/static/css/style.css -o ./app/static/dist/tailwind.css --config ./tailwind.config.js
sudo systemctl restart lugemisseade
pkill cage                        # kiosk restarts and reloads the page
```

If the service file in the repository changed, copy it again first
(section 4) and run `sudo systemctl daemon-reload`.

## Getting out of the kiosk

The screen has no way out by design. Use SSH: `pkill cage` restarts the
kiosk, and `sudo systemctl stop lugemisseade` stops the app.