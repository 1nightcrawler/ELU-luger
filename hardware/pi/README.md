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
sudo apt install -y git python3-venv nodejs npm cage chromium
git clone https://github.com/1nightcrawler/ELU-luger.git
cd ELU-luger
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt waitress
FLASK_CONFIG=production flask db upgrade
FLASK_CONFIG=production flask seed
npm ci
npx tailwindcss -i ./app/static/css/style.css -o ./app/static/dist/tailwind.css --config ./tailwind.config.js
```

The device uses the **production** config, with its own database `data.sqlite`.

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
sudo cp hardware/pi/90-ignore-hdmi-cec-input.rules /etc/udev/rules.d/   # no mouse cursor
sudo reboot
```

After the reboot the app appears full-screen by itself.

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

## Updating the device

```bash
ssh user@lugemisseade.local
cd ELU-luger
git pull
source venv/bin/activate
pip install -r requirements.txt
FLASK_CONFIG=production flask db upgrade
npm ci
npx tailwindcss -i ./app/static/css/style.css -o ./app/static/dist/tailwind.css --config ./tailwind.config.js
sudo systemctl restart lugemisseade
pkill cage                        # kiosk restarts and reloads the page
```

## Getting out of the kiosk

The screen has no way out by design. Use SSH: `pkill cage` restarts the
kiosk, and `sudo systemctl stop lugemisseade` stops the app.