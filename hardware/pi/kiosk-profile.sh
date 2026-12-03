# Kiosk: start the app full-screen on the Pi's own screen (not in SSH sessions).
# Emergency switch: an empty file "nokiosk" on the boot partition skips the kiosk.
# Append this to ~/.profile on the Pi.
if [ -z "$WAYLAND_DISPLAY" ] && [ "$(tty)" = "/dev/tty1" ] && [ ! -e /boot/firmware/nokiosk ]; then
    until curl -s -o /dev/null http://127.0.0.1:5000; do sleep 1; done
    exec cage -- sh -c 'wlr-randr --output HDMI-A-1 --transform 180; exec chromium --kiosk --ozone-platform=wayland --noerrdialogs --no-first-run http://127.0.0.1:5000'
fi
