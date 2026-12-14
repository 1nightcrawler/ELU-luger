#!/bin/sh
# Started by cage (see kiosk-profile.sh). Copy to ~/kiosk-start.sh and chmod +x.
# Rotate every connected screen 180°, whichever HDMI port it's on, then open the app.
for o in $(wlr-randr | awk '/^[A-Z]/{print $1}'); do
    wlr-randr --output "$o" --transform 180
done
exec chromium --kiosk --ozone-platform=wayland --noerrdialogs --no-first-run http://127.0.0.1:5000
