#!/bin/bash
set -e

APP_NAME="opendisplay-host"
VERSION="0.1.0"
ARCH="all"
BUILD_DIR="build/deb"

echo "Building .deb package for $APP_NAME version $VERSION..."

# Clean previous build
rm -rf build
mkdir -p "$BUILD_DIR/DEBIAN"
mkdir -p "$BUILD_DIR/usr/share/$APP_NAME"
mkdir -p "$BUILD_DIR/usr/bin"
mkdir -p "$BUILD_DIR/usr/share/applications"

# Copy source code
cp -r ../linux-host/src/* "$BUILD_DIR/usr/share/$APP_NAME/"

# Create executable wrapper
cat <<EOF > "$BUILD_DIR/usr/bin/$APP_NAME"
#!/bin/bash
cd /usr/share/$APP_NAME
python3 main.py "\$@"
EOF
chmod +x "$BUILD_DIR/usr/bin/$APP_NAME"

# Create Desktop Entry
cat <<EOF > "$BUILD_DIR/usr/share/applications/$APP_NAME.desktop"
[Desktop Entry]
Name=OpenDisplay Host
Comment=Turn your Android device into a second monitor
Exec=$APP_NAME
Icon=utilities-terminal
Type=Application
Categories=Utility;Video;
Terminal=false
EOF

# Create Control File
# Depends: python3, python3-gi, python3-gst-1.0, adb
cat <<EOF > "$BUILD_DIR/DEBIAN/control"
Package: $APP_NAME
Version: $VERSION
Section: utils
Priority: optional
Architecture: $ARCH
Depends: python3, python3-gi, python3-gst-1.0, adb, x11-xserver-utils
Maintainer: Aqib <user@example.com>
Description: Low latency secondary display host for Android
 OpenDisplay Host allows you to stream your Linux desktop to an Android device
 via USB (ADB) or WiFi with low latency and hardware acceleration.
EOF

# Build package
dpkg-deb --build "$BUILD_DIR" "opendisplay-host_${VERSION}_${ARCH}.deb"

echo "Build complete: opendisplay-host_${VERSION}_${ARCH}.deb"
