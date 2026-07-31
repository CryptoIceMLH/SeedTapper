#!/bin/bash
################################################################################
# SeedTapper OS Buildroot Setup Script
#
# This script sets up the buildroot environment for building SeedTapper OS.
# It copies required package overrides to the buildroot installation.
#
# Usage:
#   ./setup-buildroot.sh <buildroot-path>
#
# Example:
#   ./setup-buildroot.sh ~/Documents/buildroot-2025.08.3
################################################################################

set -e  # Exit on error

# Check arguments
if [ $# -ne 1 ]; then
    echo "Usage: $0 <buildroot-path>"
    echo "Example: $0 ~/Documents/buildroot-2025.08.3"
    exit 1
fi

BUILDROOT_PATH="$1"
EXTERNAL_TREE="$(cd "$(dirname "$0")" && pwd)"

echo "========================================="
echo "SeedTapper OS Buildroot Setup"
echo "========================================="
echo "Buildroot path: $BUILDROOT_PATH"
echo "External tree:  $EXTERNAL_TREE"
echo ""

# Verify buildroot directory exists
if [ ! -d "$BUILDROOT_PATH" ]; then
    echo "ERROR: Buildroot directory not found: $BUILDROOT_PATH"
    echo "Please download and extract buildroot-2025.08.3 first:"
    echo "  cd ~/Documents"
    echo "  wget https://buildroot.org/downloads/buildroot-2025.08.3.tar.gz"
    echo "  tar xzf buildroot-2025.08.3.tar.gz"
    exit 1
fi

# Verify this is a buildroot directory
if [ ! -f "$BUILDROOT_PATH/Makefile" ] || ! grep -q "buildroot" "$BUILDROOT_PATH/Makefile"; then
    echo "ERROR: $BUILDROOT_PATH does not appear to be a buildroot directory"
    exit 1
fi

echo "Step 1: Copying package overrides..."
echo ""

# Copy libcamera package override
LIBCAMERA_SRC="$EXTERNAL_TREE/package-overrides/libcamera"
LIBCAMERA_DST="$BUILDROOT_PATH/package/libcamera"

if [ ! -d "$LIBCAMERA_SRC" ]; then
    echo "ERROR: libcamera package override not found at: $LIBCAMERA_SRC"
    exit 1
fi

echo "  - Copying libcamera package override..."
mkdir -p "$BUILDROOT_PATH/package"
rm -rf "$LIBCAMERA_DST"
cp -r "$LIBCAMERA_SRC" "$LIBCAMERA_DST"

if [ ! -f "$LIBCAMERA_DST/libcamera.mk" ]; then
    echo "ERROR: Failed to copy libcamera package override"
    exit 1
fi

echo "    ✓ libcamera package override installed"

# Copy libcamera-apps package override
LIBCAMERA_APPS_SRC="$EXTERNAL_TREE/package-overrides/libcamera-apps"
LIBCAMERA_APPS_DST="$BUILDROOT_PATH/package/libcamera-apps"

if [ ! -d "$LIBCAMERA_APPS_SRC" ]; then
    echo "ERROR: libcamera-apps package override not found at: $LIBCAMERA_APPS_SRC"
    exit 1
fi

echo "  - Copying libcamera-apps package override..."
rm -rf "$LIBCAMERA_APPS_DST"
cp -r "$LIBCAMERA_APPS_SRC" "$LIBCAMERA_APPS_DST"

if [ ! -f "$LIBCAMERA_APPS_DST/libcamera-apps.mk" ]; then
    echo "ERROR: Failed to copy libcamera-apps package override"
    exit 1
fi

echo "    ✓ libcamera-apps package override installed"
echo ""

# Verify required files in external tree
echo "Step 2: Verifying external tree files..."
echo ""

REQUIRED_FILES=(
    "board/pi5/boot_config.txt"
    "board/pi5/cmdline.txt"
    "board/pi5/kernel.config"
    "board/pi5/post-build.sh"
    "board/pi5/post-image.sh"
    "board/pi5/genimage-pi5.cfg"
    "configs/seedtapper_pi5_defconfig"
    "Config.in"
    "external.desc"
    "external.mk"
)

ALL_EXIST=true
for file in "${REQUIRED_FILES[@]}"; do
    if [ ! -f "$EXTERNAL_TREE/$file" ]; then
        echo "  ✗ Missing: $file"
        ALL_EXIST=false
    else
        echo "  ✓ Found: $file"
    fi
done

if [ "$ALL_EXIST" = false ]; then
    echo ""
    echo "ERROR: Some required files are missing from external tree"
    exit 1
fi

echo ""

# Make scripts executable
echo "Step 3: Making scripts executable..."
echo ""

chmod +x "$EXTERNAL_TREE/board/pi5/post-build.sh"
chmod +x "$EXTERNAL_TREE/board/pi5/post-image.sh"
chmod +x "$EXTERNAL_TREE/rootfs-overlay/etc/init.d/"S* 2>/dev/null || true

echo "  ✓ Scripts are executable"
echo ""

# Display next steps
echo "========================================="
echo "Setup Complete!"
echo "========================================="
echo ""
echo "Next steps:"
echo ""
echo "1. Configure buildroot:"
echo "   cd $BUILDROOT_PATH"
echo "   make BR2_EXTERNAL=$EXTERNAL_TREE seedtapper_pi5_defconfig"
echo ""
echo "2. Build the image:"
echo "   make"
echo ""
echo "3. Find the output image at:"
echo "   $BUILDROOT_PATH/output/images/seedtapper-os-pi5.img"
echo ""
echo "Build time: 2-3 hours for initial build"
echo ""
