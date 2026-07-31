#!/bin/bash
# SeedTapper post-image script
# Runs after kernel and rootfs images are created
# Assembles final SD card image

set -e

BOARD_DIR="$(dirname $0)"
BOARD_NAME="$(basename ${BOARD_DIR})"
GENIMAGE_CFG="${BOARD_DIR}/genimage-${BOARD_NAME}.cfg"
GENIMAGE_TMP="${BUILD_DIR}/genimage.tmp"

echo "=== SeedTapper Post-Image Script ==="
echo "Board directory: $BOARD_DIR"
echo "Output directory: $BINARIES_DIR"

# Copy boot configuration
echo "Copying boot configuration..."
cp "${BOARD_DIR}/boot_config.txt" "${BINARIES_DIR}/config.txt"

# Copy cmdline.txt
echo "Copying cmdline.txt..."
cp "${BOARD_DIR}/cmdline.txt" "${BINARIES_DIR}/cmdline.txt"

# Copy device tree overlays
echo "Copying device tree overlays..."
mkdir -p "${BINARIES_DIR}/overlays"

# Copy overlays from kernel build output (these match the kernel version being built)
KERNEL_OVERLAYS=$(find "${BUILD_DIR}/linux-"* -path "*/boot/dts/overlays" -type d 2>/dev/null | head -1)
if [ -d "$KERNEL_OVERLAYS" ]; then
    echo "Kernel overlays directory: $KERNEL_OVERLAYS"

    # CRITICAL: DSI Touch Display 2 (5-inch) overlay - without this, NO DISPLAY
    echo "Copying Touch Display 2 (5-inch) DSI overlay (CRITICAL)..."
    if cp "$KERNEL_OVERLAYS/vc4-kms-dsi-ili9881-5inch.dtbo" "${BINARIES_DIR}/overlays/" 2>/dev/null; then
        echo "  OK: vc4-kms-dsi-ili9881-5inch.dtbo copied from kernel"
    elif [ -f "${BOARD_DIR}/overlays/vc4-kms-dsi-ili9881-5inch.dtbo" ]; then
        cp "${BOARD_DIR}/overlays/vc4-kms-dsi-ili9881-5inch.dtbo" "${BINARIES_DIR}/overlays/"
        echo "  OK: vc4-kms-dsi-ili9881-5inch.dtbo copied from board dir"
    else
        echo "FATAL: vc4-kms-dsi-ili9881-5inch.dtbo NOT FOUND - display will not work!"
        echo "Searched: $KERNEL_OVERLAYS and ${BOARD_DIR}/overlays/"
        exit 1
    fi

    # CRITICAL: vc4-kms-v3d overlay - MUST load before DSI overlay
    echo "Copying vc4-kms-v3d overlay (REQUIRED for DSI displays)..."
    cp "$KERNEL_OVERLAYS/vc4-kms-v3d.dtbo" "${BINARIES_DIR}/overlays/" 2>/dev/null || echo "FATAL: vc4-kms-v3d.dtbo not found!"

    # Camera Module 2 (IMX219) overlay
    echo "Copying Camera Module 2 (IMX219) overlay..."
    if cp "$KERNEL_OVERLAYS/imx219.dtbo" "${BINARIES_DIR}/overlays/" 2>/dev/null; then
        echo "  OK: imx219.dtbo copied from kernel"
    elif [ -f "${BOARD_DIR}/overlays/imx219.dtbo" ]; then
        cp "${BOARD_DIR}/overlays/imx219.dtbo" "${BINARIES_DIR}/overlays/"
        echo "  OK: imx219.dtbo copied from board dir"
    else
        echo "Warning: imx219.dtbo not found - camera may not work"
    fi

    echo "Copying I2C overlays (REQUIRED for Touch Display 2)..."
    cp "$KERNEL_OVERLAYS/i2c"*.dtbo "${BINARIES_DIR}/overlays/" 2>/dev/null || echo "Warning: i2c overlays not found"

    echo "Copying disable-wifi/bt overlays..."
    cp "$KERNEL_OVERLAYS/disable-wifi.dtbo" "${BINARIES_DIR}/overlays/" 2>/dev/null || echo "Warning: disable-wifi.dtbo not found"
    cp "$KERNEL_OVERLAYS/disable-bt.dtbo" "${BINARIES_DIR}/overlays/" 2>/dev/null || echo "Warning: disable-bt.dtbo not found"
else
    echo "FATAL: Kernel overlays directory not found! Cannot build bootable image."
    echo "Searched: ${BUILD_DIR}/linux-*/boot/dts/overlays"
    exit 1
fi

echo "Device tree overlays ready"

# Pi 5 Note: Bootloader is in EEPROM, no start.elf/fixup.dat needed
# Only device tree and kernel are required
echo "Pi 5 boot files ready (bootloader in EEPROM)"

# Rename kernel to match boot_config.txt expectation
echo "Renaming kernel Image -> kernel_2712.img..."
cp "${BINARIES_DIR}/Image" "${BINARIES_DIR}/kernel_2712.img"

# Generate SD card image using genimage
echo "Generating SD card image..."
rm -rf "${GENIMAGE_TMP}"
genimage \
    --rootpath "${TARGET_DIR}" \
    --tmppath "${GENIMAGE_TMP}" \
    --inputpath "${BINARIES_DIR}" \
    --outputpath "${BINARIES_DIR}" \
    --config "${GENIMAGE_CFG}"

echo "=== Post-Image Complete ==="
echo "SD card image ready: ${BINARIES_DIR}/seedtapper-os-pi5.img"
echo "Flash to SD card with:"
echo "  dd if=${BINARIES_DIR}/seedtapper-os-pi5.img of=/dev/sdX bs=4M status=progress"
echo "  or use Raspberry Pi Imager"
