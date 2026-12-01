# Kiosk: start the app full-screen on the Pi's own screen (not in SSH sessions).
# Append this to ~/.profile on the Pi.
if [ -z "$WAYLAND_DISPLAY" ] && [ "$(tty)" = "/dev/tty1" ]; then
    until curl -s -o /dev/null http://127.0.0.1:5000; do sleep 1; done
    exec cage -- chromium --kiosk --ozone-platform=wayland --noerrdialogs --no-first-run "http://127.0.0.1:5000/?kiosk=1"
fi