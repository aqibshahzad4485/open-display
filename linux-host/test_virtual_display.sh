#!/bin/bash
# Test script to demonstrate virtual display is working

echo "Opening a test window on the virtual display..."
echo "This window should appear on your Android tablet!"

# Open xterm positioned on the virtual display (x=1920+100, y=100)
xterm -geometry 80x24+2020+100 -bg black -fg green -fa 'Monospace' -fs 14 -T "Virtual Display Test" -e bash -c '
echo "╔════════════════════════════════════════╗"
echo "║   VIRTUAL DISPLAY TEST                 ║"
echo "║                                        ║"
echo "║   If you can see this on your Android ║"
echo "║   tablet, the virtual display is       ║"
echo "║   working correctly!                   ║"
echo "║                                        ║"
echo "║   This window is at position (2020,100)║"
echo "║   which is on the VIRTUAL1 monitor.    ║"
echo "╚════════════════════════════════════════╝"
echo ""
echo "Press Ctrl+C to close this window"
while true; do
    sleep 1
done
' &

echo "Test window opened! Check your Android tablet."
echo "The window is positioned at x=2020 (on the virtual display)"
