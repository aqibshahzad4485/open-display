# OpenDisplay Architecture

## 1. Overview
OpenDisplay is a low-latency secondary display solution allowing an Android device to act as an extended or mirrored monitor for a Linux host. It prioritizes USB (ADB) connections for stability and performance but supports encryption-capable Wi-Fi.

## 2. System Components

### A. Linux Host Application ("OpenDisplay Host")
Responsible for creating a virtual display, capturing the video signal, encoding it, and transmitting it to the client.

- **Language**: Python 3.10+ (Control Plane), C (GStreamer Plugins if needed, but standard ones should suffice).
- **GUI Framework**: GTK4 + LibAdwaita (for native GNOME look) or Qt6. We will use **PyGObject (GTK4)** for best integration with Debian/Ubuntu/PopOS system trays and theme.
- **Core Dependencies**:
  - `gstreamer1.0` (Multimedia pipeline)
  - `python3-adb` or system `adb` binary (Device discovery)
  - `pipewire` (Screen capture for Wayland/Modern X11)
  - `xrandr` (Legacy X11 resolution management)

#### Video Pipeline (GStreamer)
`pipewiresrc` -> `videoconvert` -> `vaapih264enc` (or `x264enc`) -> `appsink` (to Python) -> TCP Socket

*Rationale*: Pipewire is the unified future of Linux audio/video handling and works securely with Wayland. GStreamer provides a graph-based media processing engine that handles hardware acceleration abstraction automatically.

### B. Android Client Application ("OpenDisplay Agent")
Responsible for discovering the host, decoding the video stream, rendering it, and generating touch events.

- **Language**: Kotlin
- **Min SDK**: 33 (Android 13)
- **Target SDK**: 35/36 (Android 16)
- **Core Components**:
  - `MediaCodec`: Hardware decoding (Surface-bound for zero-copy rendering).
  - `UsbManager` / `Adb`: Communication handling.
  - `Service`: Foreground service to keep connection alive.

## 3. Communication Protocol

### Transport Layer
- **Primary**: TCP via ADB Port Forwarding (`adb forward tcp:6100 tcp:6100`).
- **Secondary**: TCP over WiFi (TLS 1.3 encrypted).

### Application Layer (Custom Binary Protocol)
To ensure minimal latency, we avoid heavy containers like RTSP/RTMP.
**Packet Structure**:
```
[Header: 4 bytes] [Payload: N bytes]
```
- **Header**: 32-bit integer (Little Endian) indicating payload size.
- **Payload**: Raw H.264 NAL unit or Input Event JSON.

### Input Forwarding
- **Touch**: Android touch events (Down/Move/Up) -> Scaled to percentages -> JSON -> Sent to Host -> Host injects via `uinput` (wayland/x11 generic) or `xtest` (X11).

## 4. Key Workflows

### Connection Flow
1. **Discovery**: Host polls generally connected USB devices via ADB.
2. **Setup**: Host runs `adb forward tcp:6100 tcp:6100`.
3. **Launch**: Host sends Intent to start Android activity (optional) or User opens App.
4. **Handshake**: Android connects to `127.0.0.1:6100`. Both exchange version/screen info.
5. **Stream**: Host starts Pipewire capture -> Encoder -> Network -> Android Decoder.

### Screen Extension Strategy
- **X11**: Use `xrandr --setmonitor` with a VIRTUAL output if available, or resize an unused connector.
- **Wayland (GNOME)**: Use `org.gnome.Mutter.RemoteDesktop` API or create a persistent virtual monitor via kernel DRM if possible (advanced).
- **Fallback**: Mirroring main display.

## 5. Security
- **ADB**: Inherently secure (requires physical access + user authorization).
- **WiFi**: TLS mutual auth (using generated self-signed certs exchanged during USB pairing).

## 6. Project Structure
- `linux-host/`: Python application source.
- `android-client/`: Android Studio project.
- `protocol/`: Shared constants/definitions.
