# OpenDisplay

OpenDisplay is an open-source, low-latency secondary display solution that turns your Android tablet or phone into a second monitor for your Linux machine.

## Features
- **Low Latency**: Uses hardware-accelerated H.264 encoding (VAAPI/NVENC where available) and zero-copy decoding on Android.
- **USB & WiFi**: Prioritizes stable USB connections via ADB, with WiFi support.
- **Cross-Compositor**: Works on Wayland (via Pipewire) and X11.

## structure
- `linux-host/`: Python/GTK4/GStreamer host application.
- `android-client/`: Kotlin Android application.
- `scripts/`: Packaging and build scripts.

## Getting Started

### Linux Host
See [linux-host/README.md](linux-host/README.md) for installation and usage.

### Android Client
1. Open `android-client` in Android Studio.
2. Build and install inside your Android Device (Android 13+).

## Building Packages
To build a .deb package for Debian/Ubuntu based systems:
```bash
cd scripts
chmod +x build_deb.sh
./build_deb.sh
```
The resulting `.deb` file will be generated in `scripts/`.
