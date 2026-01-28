#!/bin/bash

# Configuration
W=1200
H=1920
LAPTOP_W=1920
MODE_NAME="tablet_extend"

# 1. Cleanup
killall x11vnc 2>/dev/null
xrandr --output DP-1 --off 2>/dev/null

# 2. Add Mode
MODELINE=$(gtf $W $H 60 | grep "Modeline" | sed "s/Modeline \"1200x1920_60.00\"//")
xrandr --newmode $MODE_NAME $MODELINE 2>/dev/null
xrandr --addmode DP-1 $MODE_NAME 2>/dev/null

# 3. FORCE EXTENSION (This is the key part)
# This forces the laptop to stay at 0,0 and the tablet to move to 1920,0
xrandr --output eDP-1 --primary --mode 1920x1080 --pos 0x0 --rotate normal \
       --output DP-1 --mode $MODE_NAME --pos ${LAPTOP_W}x0 --rotate normal

# 4. Network
IP=$(ip -4 addr show | grep -v "lo" | grep "inet " | head -n 1 | awk '{print $2}' | cut -d/ -f1)

# 5. Start VNC
echo "------------------------------------------------"
echo "Connect to: $IP:5900"
echo "If still mirroring, use KDE System Settings to move DP-1 to the right."
echo "------------------------------------------------"

# The -clip +1920+0 is what ensures VNC only captures the SECOND monitor
x11vnc -clip ${W}x${H}+${LAPTOP_W}+0 -listen "$IP" -forever -nopw -noxdamage -display :0
