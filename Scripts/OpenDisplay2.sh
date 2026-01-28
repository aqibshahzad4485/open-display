#!/bin/bash

# --- 1. CONFIGURATION ---
W=1200
H=1920
LAPTOP_W=1920
MODE_NAME="tablet_mode"

# --- 2. CLEANUP ---
echo "[*] Purging old sessions and display modes..."
killall x11vnc 2>/dev/null
# Turn off all disconnected ports and try to remove the mode if it exists
for out in $(xrandr | grep "disconnected" | awk '{print $1}'); do
    xrandr --output "$out" --off 2>/dev/null
done
xrandr --delmode DP-1 $MODE_NAME 2>/dev/null
xrandr --rmmode $MODE_NAME 2>/dev/null

# --- 3. CREATE VIRTUAL MONITOR ---
TARGET_OUT=$(xrandr | grep "disconnected" | head -n 1 | awk '{print $1}')
if [ -z "$TARGET_OUT" ]; then TARGET_OUT="VIRTUAL1"; fi

echo "[*] Setting up $TARGET_OUT as extended monitor..."

# Generate Modeline and extract only the timing parameters
MODELINE=$(gtf $W $H 60 | grep "Modeline" | sed "s/Modeline \"1200x1920_60.00\"//")

xrandr --newmode $MODE_NAME $MODELINE
xrandr --addmode "$TARGET_OUT" $MODE_NAME
xrandr --output "$TARGET_OUT" --mode $MODE_NAME --right-of eDP-1

# --- 4. NETWORK SELECTION ---
echo ""
echo "--- Network Selection ---"
IFS=$'\n'
# Exclude loopback for clarity
INTERFACES=($(ip -o -4 addr show | grep -v " lo " | awk '{print $2 " - " $4}' | cut -d/ -f1))

for i in "${!INTERFACES[@]}"; do
    echo "  $((i+1))) ${INTERFACES[$i]}"
done

read -p "Select the network index: " INDEX
SELECTED_IP=$(echo "${INTERFACES[$((INDEX-1))]}" | awk '{print $3}')

# --- 5. START VNC SERVER ---
echo ""
echo "------------------------------------------------"
echo "  CONNECT TO: $SELECTED_IP:5900"
echo "  (Ensure Tablet is on this network)"
echo "------------------------------------------------"



# Targeting display :0 specifically
x11vnc -clip ${W}x${H}+${LAPTOP_W}+0 -listen "$SELECTED_IP" -forever -nopw -noxdamage -shared -display :0
