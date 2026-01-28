#!/bin/bash

# --- 1. PRE-FLIGHT CHECKS & INSTALLATION ---
REQUIRED_PKGS=("x11-xserver-utils" "x11vnc" "net-tools" "gawk")
MISSING_PKGS=()

echo "[*] Checking dependencies..."
for pkg in "${REQUIRED_PKGS[@]}"; do
    if ! dpkg -l | grep -q "^ii  $pkg "; then
        MISSING_PKGS+=("$pkg")
    fi
done

if [ ${#MISSING_PKGS[@]} -gt 0 ]; then
    echo "[!] Missing: ${MISSING_PKGS[*]}. Installing..."
    sudo apt update && sudo apt install -y "${MISSING_PKGS[@]}"
fi

# --- 2. CLEANUP OLD SETUP ---
echo "[*] Cleaning up previous sessions and virtual modes..."
killall x11vnc 2>/dev/null
# Turn off any potential virtual or disconnected outputs that were forced on
for out in $(xrandr | grep " connected" | awk '{print $1}'); do
    if [[ $out != "eDP-1" ]]; then xrandr --output "$out" --off 2>/dev/null; fi
done

# --- 3. DETECT TABLET SPECS ---
echo "------------------------------------------------"
read -p "Enter Tablet Width (e.g. 1200): " W
read -p "Enter Tablet Height (e.g. 1920): " H
echo "------------------------------------------------"

# --- 4. CONFIGURING DISPLAY ---
# Find the first disconnected port to use as a bridge (HDMI-1, DP-1, etc.)
TARGET_OUT=$(xrandr | grep "disconnected" | head -n 1 | awk '{print $1}')
if [ -z "$TARGET_OUT" ]; then
    echo "[!] No available video ports found. Trying VIRTUAL1..."
    TARGET_OUT="VIRTUAL1"
fi

MODE_NAME="${W}x${H}_tablet"
MODELINE=$(gtf $W $H 60 | grep "Modeline" | sed 's/Modeline//')

echo "[*] Using output: $TARGET_OUT"
xrandr --newmode $MODELINE 2>/dev/null
xrandr --addmode "$TARGET_OUT" $(echo $MODE_NAME | tr -d '"') 2>/dev/null
xrandr --output "$TARGET_OUT" --mode $(echo $MODE_NAME | tr -d '"') --left-of eDP-1

# --- 5. NETWORK SELECTION ---
echo "[*] Available Networks:"
INTERFACES=($(ip -o -4 addr show | awk '{print $2}' | grep -v "lo"))
i=1
for iface in "${INTERFACES[@]}"; do
    ADDR=$(ip -o -4 addr show "$iface" | awk '{print $4}' | cut -d/ -f1)
    echo "  $i) $iface - $ADDR"
    IP_LIST[$i]=$ADDR
    let i++
done

read -p "Choose network index (1-${#INTERFACES[@]}): " CHOICE
SELECTED_IP=${IP_LIST[$CHOICE]}

# --- 6. START VNC ---
echo "------------------------------------------------"
echo "[SUCCESS] Setup complete!"
echo "[INFO] On Tablet VNC App, connect to: $SELECTED_IP:5900"
echo "[TIP] Press Ctrl+C here to stop the session."
echo "------------------------------------------------"

# -noxdamage & -rawfb are key for fixing black screens on newer Debian/KDE
x11vnc -clip ${W}x${H}+0+0 -listen "$SELECTED_IP" -forever -nopw -noxdamage -shared -bg -display :0
