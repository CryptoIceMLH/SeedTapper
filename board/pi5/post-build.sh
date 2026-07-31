#!/bin/bash
# SeedTapper post-build script
# Runs after rootfs is built but before image creation

set -e

TARGET_DIR="$1"
HOST_DIR=$(dirname "$TARGET_DIR")/host

echo "=== SeedTapper Post-Build Script ==="
echo "Target directory: $TARGET_DIR"

# Ensure SeedTapper app has correct permissions
if [ -d "$TARGET_DIR/opt/seedtapper_pil" ]; then
    echo "Setting permissions for SeedTapper app..."
    chmod -R 755 "$TARGET_DIR/opt/seedtapper_pil"
fi

# Ensure init scripts are executable
if [ -f "$TARGET_DIR/etc/init.d/S99seedtapper" ]; then
    echo "Making S99seedtapper executable..."
    chmod +x "$TARGET_DIR/etc/init.d/S99seedtapper"
fi
if [ -f "$TARGET_DIR/etc/init.d/S98diagnostic" ]; then
    echo "Making S98diagnostic executable..."
    chmod +x "$TARGET_DIR/etc/init.d/S98diagnostic"
fi

echo "=== Post-Build Complete ==="
