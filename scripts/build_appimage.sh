#!/bin/bash
set -e

# dependency check
if ! command -v appimage-builder &> /dev/null; then
    echo "appimage-builder not found. Downloading..."
    wget -O appimage-builder https://github.com/AppImageCrafters/appimage-builder/releases/download/v1.1.0/appimage-builder-1.1.0-x86_64.AppImage
    chmod +x appimage-builder
    
    # We can run it directly
    BUILDER="./appimage-builder"
else
    BUILDER="appimage-builder"
fi

echo "Building AppImage..."
# Run the builder using the YAML recipe
# We need to run it in the scripts directory where the YML is
cd "$(dirname "$0")"

# Clean previous
rm -rf AppDir appimage-builder-cache

# Run build
$BUILDER --recipe AppImageBuilder.yml --skip-test
