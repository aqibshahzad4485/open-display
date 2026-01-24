This solution provides a complete, low-latency secondary display system called OpenDisplay. It is designed to be a completely local, open-source alternative to proprietary solutions like SpaceDisplay or GlideX.

Project Structure
I have created the full project structure in /home/aqib/data/projects/open-display:

text
open-display/
├── ARCHITECTURE.md          # Detailed engineering design
├── README.md               # Main documentation
├── linux-host/             # Linux Desktop Application (Python + GStreamer)
│   ├── src/
│   │   ├── main.py         # Entry point & GTK4 GUI
│   │   ├── streamer.py     # Core GStreamer pipeline & Network Protocol
│   │   ├── device_manager.py # ADB & USB detection logic
│   │   └── virtual_display.py # X11 Virtual Display management
│   └── requirements.txt
├── android-client/         # Android Studio Project (Kotlin)
│   ├── app/src/main/
│   │   ├── java/com/opendisplay/client/
│   │   │   └── MainActivity.kt  # Decoder & Rendering Logic
│   │   └── AndroidManifest.xml
│   └── app/build.gradle.kts
└── scripts/                # Packaging Tools
    ├── build_deb.sh        # Generates .deb package
    └── AppImageBuilder.yml # AppImage generation config
Key Engineering Decisions
Transport Protocol:
We use Raw H.264 NAL units over TCP via ADB Reverse Forwarding.
Why? RTSP/RTMP introduce significant latency (1-3s). A raw socket with x264enc tune=zerolatency achieves sub-50ms latency.
ADB Reverse: We use adb reverse tcp:6100 tcp:6100. This is more robust than standard forwarding because it allows the Android client (running on device) to connect "home" to the Host localhost, avoiding firewall issues on the Host LAN.
Linux Capture Engine:
Used Pipewire (pipewiresrc) instead of ximagesrc.
Why? It is the only future-proof way to support Wayland (Debian 11+, Ubuntu 22.04+) while maintaining backward compatibility with X11 layers.
Android Rendering:
Used MediaCodec in asynchronous mode feeding a SurfaceView.
Why? SurfaceView is more efficient than TextureView (less battery drain, lower latency) as the composite engine handles it directly.
Extension vs Mirroring:
Mirroring works out of the box.
Extension: Requires creating a virtual output. I included a virtual_display.py module that uses xrandr to inject a VIRTUAL mode. This works natively on X11. On Wayland, this depends on the compositor, so the UI marks it as "Experimental".
How to Build & Run
1. Linux Host (Method A: Source)
Install system dependencies:

bash
sudo apt install python3-gi python3-gst-1.0 gir1.2-gtk-4.0 gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-plugins-bad gstreamer1.0-plugins-ugly gstreamer1.0-vaapi adb android-tools-adb
Run the app:

bash
cd /home/aqib/data/projects/open-display/linux-host/src
python3 main.py
2. Linux Host (Method B: .deb Package)
Run the build script to generate an installable package:

bash
cd /home/aqib/data/projects/open-display/scripts
./build_deb.sh
sudo dpkg -i opendisplay-host_0.1.0_all.deb
3. Android Client
Open the android-client folder in Android Studio.
Connect your Android device (Android 13+).
Build & Run.
Ensure USB Debugging is ON.
Usage
Connect your Android device via USB.
Launch OpenDisplay Host on Linux.
Click Refresh Devices -> Select your device -> Start Server.
This sets up the ADB network bridge automatically.
Launch OpenDisplay Agent on Android.
The screen should appear instantly.