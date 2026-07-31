# Package Overrides

This directory contains buildroot package overrides that must be copied to the buildroot installation.

## Why Package Overrides?

Some packages need to override buildroot's default versions or use specific forks. These packages cannot be placed in the external tree and must be copied to buildroot's `package/` directory.

## Installation

Use the setup script to automatically install overrides:

```bash
./setup-buildroot.sh ~/Documents/buildroot-2025.08.3
```

Or manually copy:

```bash
cp -r package-overrides/libcamera ~/Documents/buildroot-2025.08.3/package/
```

## Current Overrides

### libcamera
**Location**: `package-overrides/libcamera/`
**Destination**: `~/Documents/buildroot-2025.08.3/package/libcamera/`
**Purpose**: Override buildroot's missing libcamera package with Raspberry Pi downstream fork

**Why**: Raspberry Pi 5's RP1-CFE camera frontend is only supported in the Raspberry Pi fork of libcamera, not upstream (git.linuxtv.org).

**Files**:
- `Config.in` - Buildroot menu configuration
- `libcamera.mk` - Package build configuration (uses raspberrypi/libcamera fork)
- `libcamera.hash` - SHA256 checksums for source tarball and licenses

**Version**: v0.5.2+rpt20250903
**Source**: https://github.com/raspberrypi/libcamera

**Configuration**:
- Pipeline: `rpi/vc4`
- IPA: `rpi/vc4`
- V4L2 support: enabled
- Python bindings: disabled (not needed)

## Adding New Overrides

1. Create directory: `package-overrides/<package-name>/`
2. Add package files: `Config.in`, `<package-name>.mk`, `<package-name>.hash`
3. Update setup script to copy the new override
4. Document the override in this README

## Important Notes

- **DO NOT** place overrides in the external tree's `package/` directory
- Overrides must be copied to buildroot's core `package/` directory
- Run setup script after pulling repository or before building
- Overrides are not committed to buildroot (they're project-specific)
