#!/bin/sh
# Test script to verify LCD framebuffer is working
# Fills /dev/fb1 with red color

echo "Testing LCD on /dev/fb1..."

if [ ! -c /dev/fb1 ]; then
    echo "ERROR: /dev/fb1 is not a character device!"
    ls -la /dev/fb*
    exit 1
fi

echo "SUCCESS: /dev/fb1 is a character device"
echo "Filling LCD with RED color..."

# Fill fb1 with red (RGB565: 0xF800)
# 480x320 pixels = 153600 pixels = 307200 bytes (2 bytes per pixel)
dd if=/dev/zero bs=307200 count=1 | tr '\000' '\370' | dd of=/dev/fb1 bs=307200 2>/dev/null

echo "Red screen should now be visible on LCD"
echo "Press Ctrl+C to exit or wait 5 seconds..."
sleep 5

echo "Clearing LCD to black..."
dd if=/dev/zero of=/dev/fb1 bs=307200 count=1 2>/dev/null

echo "Test complete"
