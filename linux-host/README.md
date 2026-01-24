# OpenDisplay Linux Host

## Prerequisites

On Debian/Ubuntu/PopOS:

```bash
sudo apt update
sudo apt install python3-gi python3-gst-1.0 gir1.2-gtk-4.0 \
    gstreamer1.0-plugins-base gstreamer1.0-plugins-good \
    gstreamer1.0-plugins-bad gstreamer1.0-plugins-ugly \
    gstreamer1.0-vaapi adb android-tools-adb xrandr xserver-xorg-video-dummy
```

*Note: `xserver-xorg-video-dummy` is useful for creating virtual displays if not using Wayland.*

## Installation

1.  **Clone the repository**.
2.  **Run the application**:
    ```bash
    cd src
    python3 main.py
    ```

## Usage

1.  Enable **USB Debugging** on your Android device.
2.  Connect the device via USB.
3.  Trust the computer on your Android device prompt.
4.  Run `OpenDisplay Host`.
5.  Click **Refresh Devices**.
6.  Click **Start Server**.
7.  Open the **OpenDisplay Agent** on Android.
8.  The screen should appear.

## Extension Mode (Experimental)

Use `xrandr` to create a virtual mode or ensure you have a dummy plug or a 'VIRTUAL' output enabled in your compositor (Wayland) or Xorg config (X11).
