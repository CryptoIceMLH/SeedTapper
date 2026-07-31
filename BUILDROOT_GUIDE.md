# Buildroot Development Guide for SeedTapper OS

## Prerequisites - COMPLETE Requirements

### System Requirements
- **OS**: Ubuntu 24.04 LTS (or similar Debian-based Linux)
- **RAM**: Minimum 8GB (16GB recommended for parallel builds)
- **Disk Space**: 30GB free space minimum
- **Build Time**: 2-3 hours for initial build, 5-60 minutes for incremental

### Required System Packages
```bash
sudo apt-get update
sudo apt-get install -y \
    build-essential \
    git \
    rsync \
    bc \
    cpio \
    python3 \
    python3-dev \
    unzip \
    wget \
    curl \
    libncurses5-dev \
    file \
    bzip2 \
    gzip \
    perl \
    sed \
    tar \
    which \
    diffutils \
    findutils \
    grep \
    make \
    patch \
    g++ \
    gcc
```

### Buildroot Installation
```bash
cd ~/Documents
wget https://buildroot.org/downloads/buildroot-2025.08.3.tar.gz
tar xzf buildroot-2025.08.3.tar.gz
```

### External Tree Setup
```bash
# Clone seedtapper-os-pi5 to ~/Documents/
cd ~/Documents
git clone <repo-url> seedtapper-os-pi5
```

### Package Override Setup (CRITICAL)
```bash
# Copy libcamera package override to buildroot core
cp -r ~/Documents/seedtapper-os-pi5/package-overrides/libcamera \
      ~/Documents/buildroot-2025.08.3/package/
```

**Note**: The libcamera package MUST be in buildroot's package/ directory, not external tree.

---

## Critical Configuration Requirements

### Required Directory Structure (MUST EXIST)
```
~/Documents/
├── buildroot-2025.08.3/           # Buildroot installation
│   └── package/
│       └── libcamera/             # CRITICAL: Must copy here from external tree
│           ├── Config.in
│           ├── libcamera.mk
│           └── libcamera.hash
└── seedtapper-os-pi5/             # External tree (BR2_EXTERNAL)
    ├── board/pi5/
    │   ├── boot_config.txt        # REQUIRED
    │   ├── cmdline.txt            # REQUIRED (referenced by defconfig)
    │   ├── kernel.config          # REQUIRED
    │   ├── post-build.sh          # REQUIRED (executable)
    │   ├── post-image.sh          # REQUIRED (executable)
    │   └── genimage-pi5.cfg       # REQUIRED
    ├── configs/
    │   └── seedtapper_pi5_defconfig  # REQUIRED
    ├── rootfs-overlay/            # REQUIRED
    │   ├── etc/init.d/
    │   │   └── S99seedtapper      # REQUIRED (executable)
    │   └── opt/seedtapper_pil/    # REQUIRED (application files)
    ├── package-overrides/         # Package overrides to copy to buildroot
    │   └── libcamera/             # Source for buildroot/package/libcamera/
    ├── Config.in                  # REQUIRED
    ├── external.desc              # REQUIRED
    └── external.mk                # REQUIRED
```

### Required defconfig Settings

These settings are **REQUIRED** in `configs/seedtapper_pi5_defconfig`:

```bash
# ===== CRITICAL SETTINGS (BUILD WILL FAIL WITHOUT THESE) =====

# 1. REQUIRED: Path to cmdline.txt file
BR2_PACKAGE_RPI_FIRMWARE_CMDLINE_FILE="$(BR2_EXTERNAL_SEEDTAPPER_PATH)/board/pi5/cmdline.txt"

# 2. REQUIRED: Path to boot config.txt file
BR2_PACKAGE_RPI_FIRMWARE_CONFIG_FILE="$(BR2_EXTERNAL_SEEDTAPPER_PATH)/board/pi5/boot_config.txt"

# 3. REQUIRED: External tree path (set via environment variable during make)
# Set via: make BR2_EXTERNAL=~/Documents/seedtapper-os-pi5 seedtapper_pi5_defconfig

# 4. REQUIRED: Kernel config path
BR2_LINUX_KERNEL_CUSTOM_CONFIG_FILE="$(BR2_EXTERNAL_SEEDTAPPER_PATH)/board/pi5/kernel.config"

# 5. REQUIRED: Post-build and post-image scripts
BR2_ROOTFS_POST_BUILD_SCRIPT="$(BR2_EXTERNAL_SEEDTAPPER_PATH)/board/pi5/post-build.sh"
BR2_ROOTFS_POST_IMAGE_SCRIPT="$(BR2_EXTERNAL_SEEDTAPPER_PATH)/board/pi5/post-image.sh"

# 6. REQUIRED: Rootfs overlay path
BR2_ROOTFS_OVERLAY="$(BR2_EXTERNAL_SEEDTAPPER_PATH)/rootfs-overlay"
```

### Common Build Errors if Requirements Missing

#### Error: "cannot stat 'board/raspberrypi/cmdline.txt'"
**Cause**: Missing `BR2_PACKAGE_RPI_FIRMWARE_CMDLINE_FILE`

**Fix**:
```bash
# Add to configs/seedtapper_pi5_defconfig
BR2_PACKAGE_RPI_FIRMWARE_CMDLINE_FILE="$(BR2_EXTERNAL_SEEDTAPPER_PATH)/board/pi5/cmdline.txt"
```

#### Error: "cannot stat 'board/pi5/cmdline.txt': No such file or directory"
**Cause**: File doesn't exist in external tree

**Fix**: Create the file:
```bash
cat > ~/Documents/seedtapper-os-pi5/board/pi5/cmdline.txt <<EOF
console=serial0,115200 console=tty1 root=/dev/ram0 rootfstype=ramfs init=/init
EOF
```

#### Error: "No rule to make target board/pi5/kernel.config"
**Cause**: kernel.config file missing or path wrong in defconfig

**Fix**: Verify file exists and defconfig has correct path

#### Error: "Package 'libcamera' not found"
**Cause**: libcamera package not in buildroot/package/ directory

**Fix**:
```bash
cp -r ~/Documents/seedtapper-os-pi5/package-overrides/libcamera \
      ~/Documents/buildroot-2025.08.3/package/
```

#### Error: Post-build script fails
**Cause**: Scripts not executable

**Fix**:
```bash
chmod +x ~/Documents/seedtapper-os-pi5/board/pi5/post-build.sh
chmod +x ~/Documents/seedtapper-os-pi5/board/pi5/post-image.sh
chmod +x ~/Documents/seedtapper-os-pi5/rootfs-overlay/etc/init.d/S*
```

---

## Package Override Mechanism

### When to Override Buildroot Packages

Override a buildroot package when:
1. Buildroot's version is too old
2. You need a specific fork (e.g., Raspberry Pi downstream)
3. The package doesn't exist in buildroot

### Where to Place Custom Packages

**CRITICAL**: Package location depends on override type:

#### Option 1: Override Existing Buildroot Package
**Location**: `~/Documents/buildroot-2025.08.3/package/<package-name>/`

**Example**: libcamera override (Raspberry Pi fork)
```
~/Documents/buildroot-2025.08.3/package/libcamera/
├── Config.in
├── libcamera.mk
└── libcamera.hash
```

**Why**: Buildroot's package system searches `package/` directory first, so placing files here overrides the default.

#### Option 2: New Package in External Tree
**Location**: `~/Documents/seedtapper-os-pi5/package/<package-name>/`

**Example**: Custom package that doesn't exist in buildroot
```
~/Documents/seedtapper-os-pi5/package/mypackage/
├── Config.in
├── mypackage.mk
└── mypackage.hash
```

**Why**: External tree packages are loaded via `BR2_EXTERNAL` mechanism.

**Note**: You must also update `external.mk` to include the package.

---

## File Locations - Critical Directory Structure

### External Tree (DO NOT confuse with buildroot directory)
```
~/Documents/seedtapper-os-pi5/          # Correct external tree location
├── board/pi5/                          # Board-specific configs
│   ├── boot_config.txt
│   ├── cmdline.txt                     # Referenced by BR2_PACKAGE_RPI_FIRMWARE_CMDLINE_FILE
│   ├── kernel.config
│   ├── post-build.sh
│   ├── post-image.sh
│   └── genimage-pi5.cfg
├── configs/
│   └── seedtapper_pi5_defconfig        # Main defconfig
├── rootfs-overlay/                     # Files copied to rootfs
│   ├── etc/
│   └── opt/
├── package/                            # Custom packages (external tree only)
├── Config.in
├── external.desc
└── external.mk
```

### Buildroot Core Directory
```
~/Documents/buildroot-2025.08.3/        # Buildroot installation
├── package/                            # Override buildroot packages here
│   └── libcamera/                      # Example: Raspberry Pi libcamera override
├── output/
│   ├── build/                          # Build artifacts
│   ├── target/                         # Target filesystem (don't delete!)
│   └── images/                         # Final SD card image
└── .config                             # Active buildroot config (generated)
```

**WRONG LOCATION** (common mistake):
```
~/Documents/buildroot-2025.08.3/seedtapper-os-pi5/  # INCORRECT - DO NOT USE
```

---

## Build System Workflow

### Initial Build
```bash
cd ~/Documents/buildroot-2025.08.3
make BR2_EXTERNAL=~/Documents/seedtapper-os-pi5 seedtapper_pi5_defconfig
make
```

### Rebuilding After Changes

#### rootfs-overlay changes only (fast - 5 minutes)
```bash
make
```

#### Config changes (defconfig, kernel.config)
```bash
make seedtapper_pi5_defconfig  # Reload defconfig
make                           # Continue build
```

#### Package changes (package.mk, package.hash)
```bash
make <package-name>-dirclean   # Clean package
make <package-name>            # Rebuild package
make                           # Continue full build
```

#### Full rebuild (AVOID - takes 2-3 hours)
```bash
make clean all  # Only use when absolutely necessary
```

---

## Package Override Example: libcamera

### Problem
Buildroot 2025.08.3 doesn't include a libcamera package. Enabling `BR2_PACKAGE_LIBCAMERA=y` selects upstream libcamera (git.linuxtv.org), which doesn't support Pi 5's RP1-CFE camera frontend.

### Solution
Override with Raspberry Pi downstream fork.

### Step 1: Create Package Directory
```bash
mkdir -p ~/Documents/buildroot-2025.08.3/package/libcamera
cd ~/Documents/buildroot-2025.08.3/package/libcamera
```

### Step 2: Create libcamera.mk
```makefile
################################################################################
#
# libcamera (Raspberry Pi Downstream Fork)
#
################################################################################

LIBCAMERA_VERSION = v0.5.2+rpt20250903
LIBCAMERA_SITE = $(call github,raspberrypi,libcamera,$(LIBCAMERA_VERSION))
LIBCAMERA_LICENSE = LGPL-2.1+ (library), GPL-2.0+ (cam utility)
LIBCAMERA_LICENSE_FILES = LICENSES/LGPL-2.1-or-later.txt LICENSES/GPL-2.0-or-later.txt
LIBCAMERA_INSTALL_STAGING = YES

LIBCAMERA_DEPENDENCIES = \
	host-openssl \
	host-pkgconf \
	host-python-jinja2 \
	host-python-ply \
	host-python-pyyaml \
	libyaml \
	gnutls \
	boost

LIBCAMERA_CONF_OPTS = \
	-Dauto_features=disabled \
	-Dandroid=disabled \
	-Dcam=disabled \
	-Ddocumentation=disabled \
	-Dgstreamer=disabled \
	-Dipas=rpi/vc4 \
	-Dlc-compliance=disabled \
	-Dpipelines=rpi/vc4 \
	-Dpycamera=disabled \
	-Dqcam=disabled \
	-Dtest=false \
	-Dtracing=disabled \
	-Dudev=disabled \
	-Dv4l2=true

$(eval $(meson-package))
```

### Step 3: Create libcamera.hash
```bash
# Download tarball and compute hash
wget https://github.com/raspberrypi/libcamera/archive/refs/tags/v0.5.2+rpt20250903.tar.gz
sha256sum v0.5.2+rpt20250903.tar.gz

# Create hash file
cat > libcamera.hash <<EOF
# Locally computed
sha256  d9c9b60484667a3f19e49ae4e226045ecaaa0848ffb10e73e80b295f21e10bd8  libcamera-v0.5.2+rpt20250903.tar.gz
sha256  8177f97513213526df2cf6184d8ff986c675afb514d4e68a404010521b880643  LICENSES/GPL-2.0-or-later.txt
sha256  da7eabb7bafdf7d3ae5e9f223aa5bdc1eece45ac569dc21b3b037520b4464768  LICENSES/LGPL-2.1-or-later.txt
EOF
```

### Step 4: Create Config.in
```bash
config BR2_PACKAGE_LIBCAMERA_ARCH_SUPPORTS
	bool
	default y if BR2_aarch64
	default y if BR2_arm

config BR2_PACKAGE_LIBCAMERA
	bool "libcamera"
	depends on BR2_PACKAGE_LIBCAMERA_ARCH_SUPPORTS
	depends on BR2_INSTALL_LIBSTDCPP
	depends on BR2_TOOLCHAIN_HAS_THREADS
	depends on BR2_TOOLCHAIN_GCC_AT_LEAST_9
	depends on !BR2_STATIC_LIBS
	depends on BR2_USE_WCHAR
	select BR2_PACKAGE_BOOST
	select BR2_PACKAGE_GNUTLS
	select BR2_PACKAGE_LIBYAML
	select BR2_PACKAGE_HOST_OPENSSL
	help
	  libcamera is an open source camera stack for Linux

	  This package uses the Raspberry Pi downstream fork
	  which includes support for Pi 5's RP1-CFE camera frontend.

	  https://github.com/raspberrypi/libcamera

comment "libcamera needs a toolchain w/ C++, threads, wchar, dynamic library, gcc >= 9"
	depends on BR2_PACKAGE_LIBCAMERA_ARCH_SUPPORTS
	depends on !BR2_INSTALL_LIBSTDCPP || !BR2_TOOLCHAIN_HAS_THREADS || \
		!BR2_TOOLCHAIN_GCC_AT_LEAST_9 || BR2_STATIC_LIBS || !BR2_USE_WCHAR
```

### Step 5: Enable in defconfig
```bash
# In configs/seedtapper_pi5_defconfig
BR2_PACKAGE_LIBCAMERA=y
BR2_PACKAGE_LIBCAMERA_APPS=y
BR2_PACKAGE_LIBCAMERA_PYTHON=y
```

### Step 6: Rebuild
```bash
make seedtapper_pi5_defconfig
make libcamera-dirclean libcamera
make
```

---

## Common Build Errors and Fixes

### Error: "cannot stat 'board/raspberrypi/cmdline.txt'"
**Cause**: Missing `BR2_PACKAGE_RPI_FIRMWARE_CMDLINE_FILE` in defconfig

**Fix**:
```bash
# Add to configs/seedtapper_pi5_defconfig
BR2_PACKAGE_RPI_FIRMWARE_CMDLINE_FILE="$(BR2_EXTERNAL_SEEDTAPPER_PATH)/board/pi5/cmdline.txt"

# Reload config
make seedtapper_pi5_defconfig
make rpi-firmware-dirclean rpi-firmware
make
```

### Error: "Package 'libcamera' defined a second time"
**Cause**: Package exists in both buildroot/package/ and external tree

**Fix**: Remove duplicate from one location:
```bash
rm -rf ~/Documents/seedtapper-os-pi5/package/libcamera
# OR
rm -rf ~/Documents/buildroot-2025.08.3/package/libcamera
```

### Error: "No hash found for <package-tarball>.tar.gz"
**Cause**: Missing tarball hash in package.hash file

**Fix**: Download tarball and add SHA256 hash:
```bash
wget <tarball-url>
sha256sum <tarball>
# Add hash to package.hash
```

### Error: "Dependency 'pybind11' not found"
**Cause**: Package.mk enables Python bindings but pybind11 not available

**Fix**: Disable Python bindings:
```makefile
# In package.mk
-Dpycamera=disabled  # Change from enabled
```

---

## Kernel Configuration Changes

### Adding Kernel Configs
Kernel configs must be added to `board/pi5/kernel.config`.

**Example**: Adding V4L2 Media Controller support
```bash
# Edit board/pi5/kernel.config
CONFIG_MEDIA_CONTROLLER=y
CONFIG_VIDEO_V4L2_SUBDEV_API=y
CONFIG_MEDIA_CAMERA_SUPPORT=y
CONFIG_VIDEOBUF2_CORE=y
CONFIG_VIDEOBUF2_DMA_CONTIG=y
```

### Rebuilding After Kernel Config Changes
```bash
make linux-dirclean    # Clean kernel build
make                   # Rebuild kernel and image
```

**Note**: Kernel rebuilds take ~30-60 minutes.

---

## Debugging Build Issues

### Check Active Config
```bash
grep -i <setting> ~/Documents/buildroot-2025.08.3/.config
```

### Monitor Build Progress
```bash
tail -f /tmp/build.log  # If redirecting output
```

### Check Package Build Order
```bash
make show-depends      # Show dependency tree
```

### Verify External Tree Loading
```bash
make -s printvars VARS=BR2_EXTERNAL | grep BR2_EXTERNAL
```

---

## Version Control Best Practices

### What to Commit
- `board/` directory (all files)
- `configs/` directory (defconfig)
- `rootfs-overlay/` directory (all files)
- `package/` directory (custom packages in external tree)
- `Config.in`, `external.desc`, `external.mk`
- Documentation (README.md, this file)

### What NOT to Commit
- Buildroot core directory (`~/Documents/buildroot-2025.08.3/`)
- Build outputs (`output/`)
- Downloaded tarballs (`dl/`)
- `.config` file (auto-generated)

### Package Overrides (in buildroot core)
**Special Case**: `~/Documents/buildroot-2025.08.3/package/libcamera/`

This is **outside** the external tree but should be documented/tracked:
- Include files in external tree under `package-overrides/libcamera/`
- Add setup instructions in README.md
- Provide copy script to install overrides

---

## Quick Reference

### Build Commands
```bash
# Initial build
make BR2_EXTERNAL=~/Documents/seedtapper-os-pi5 seedtapper_pi5_defconfig
make

# Reload defconfig after changes
make seedtapper_pi5_defconfig

# Rebuild single package
make <package>-dirclean <package>

# Continue build after error
make

# Full clean rebuild (AVOID)
make clean all
```

### File Locations
- External tree: `~/Documents/seedtapper-os-pi5/`
- Buildroot core: `~/Documents/buildroot-2025.08.3/`
- Package overrides: `~/Documents/buildroot-2025.08.3/package/<package>/`
- Final image: `~/Documents/buildroot-2025.08.3/output/images/seedtapper-os-pi5.img`

### Required defconfig Settings
```bash
BR2_PACKAGE_RPI_FIRMWARE_CMDLINE_FILE="$(BR2_EXTERNAL_SEEDTAPPER_PATH)/board/pi5/cmdline.txt"
```

---

## Deploying Code Changes to a Build Machine (MOST COMMON WORKFLOW)

When you've only changed Python files in `rootfs-overlay/opt/seedtapper_pil/`, this is the fast path.
This is a rootfs-overlay-only change — no kernel, no packages, just `make`.

The examples below assume a Linux build machine reachable as `user@build-host`
with buildroot at `~/Documents/buildroot-2025.08.3/` and this tree at
`~/Documents/seedtapper-os-pi5/`. Adjust paths to your setup. If you develop
directly on the build machine, skip the transfer steps.

#### 1. Syntax check all Python files locally
```bash
cd rootfs-overlay/opt/seedtapper_pil
python -m py_compile main.py config.py layout.py laser/controller.py \
    qr/*.py ur/*.py ui/*.py
```

#### 2. Commit your changes
```bash
git add <changed files>
git commit -m "description"
```

#### 3. Transfer to the build machine (skip if developing there)
```bash
tar czf rootfs-overlay.tar.gz --exclude='__pycache__' --exclude='*.pyc' rootfs-overlay/
scp rootfs-overlay.tar.gz user@build-host:~/Documents/seedtapper-os-pi5/
ssh user@build-host "cd ~/Documents/seedtapper-os-pi5 && rm -rf rootfs-overlay && tar xzf rootfs-overlay.tar.gz && rm rootfs-overlay.tar.gz"
```

#### 3b. MANDATORY when transferring from Windows: fix CRLF line endings
**Not optional. Windows adds CRLF; skipping this WILL break the build.**
```bash
ssh user@build-host "find ~/Documents/seedtapper-os-pi5/ -type f ! -path '*/.git/*' ! -name '*.tar.gz' ! -name '*.dtbo' ! -name '*.img' ! -name '*.gz' ! -name '*.pyc' ! -name '*.json' -exec grep -lP '\r' {} \; | xargs -r sed -i 's/\r$//'"
```

#### 4. Rebuild (rootfs-overlay only = ~5 min)
```bash
ssh user@build-host "cd ~/Documents/buildroot-2025.08.3 && make -j\$(nproc)"
```

#### 5. Flash
Copy `output/images/seedtapper-os-pi5.img` from the build machine and flash
with Raspberry Pi Imager or `dd`.

### Version Strings to Update
When bumping version, update these files:
- `rootfs-overlay/opt/seedtapper_pil/ui/home_screen.py`: `text="SeedTapper vX.X"`
- `rootfs-overlay/opt/seedtapper_pil/layout.py`: docstring `Layout Engine - vX.X`

---

## Application Architecture

### Key Files
| File | Purpose |
|------|---------|
| `main.py` | App entry point, screen manager setup |
| `config.py` | Material presets, depth levels, plate size restrictions |
| `layout.py` | Back-side layout engine, bitmap generation |
| `laser/controller.py` | galvoplotter wrapper - batched engraving engine |
| `laser/commarker_b4.json` | Laser hardware config (galvos_per_mm, power, speed) |
| `qr/fingerprint.py` | BIP39/BIP32 wallet fingerprint derivation |
| `qr/ur_decoder.py` | UR animated QR wrapper for scanner |
| `ur/ur_decoder.py` | UR protocol decoder (Bytewords, CBOR, Fountain) |
| `ui/home_screen.py` | Home screen with Single Seed + Multisig tabs |
| `ui/qr_scanner_screen.py` | Camera QR scanning with UR multi-frame support |
| `ui/seed_verify_screen.py` | Seed verification with fingerprint |
| `ui/keyboard_screen.py` | On-screen QWERTY keyboard for notes |
| `ui/engrave_options_screen.py` | Engrave mode selection + pipeline |
| `ui/preflight_screen.py` | Safety checks + back-side image generation |
| `ui/preview_screen.py` | Front/back plate preview |
| `ui/engraving_screen.py` | Engraving progress with hold-to-stop |
| `ui/multisig_verify_screen.py` | Multisig seed + descriptor verification |
| `ui/settings_screen.py` | Depth/power/speed/freq/passes/hatch sliders |
| `ui/word_preview_screen.py` | Word list preview |
| `ui/text_entry_screen.py` | On-screen keyboard for seed words |
| `ui/qr_builder_screen.py` | QR code generation from seed |

### Laser Controller API (galvoplotter)
The laser uses the `galvoplotter` Python library for BJJCZ LMC controller boards.
- `GalvoController(config_file)` — create controller (does NOT open USB)
- `.connect_if_needed()` — force USB connection attempt
- `.is_connected` — property, True if USB device is open
- `.set(power=, frequency=, mark_speed=)` — configure laser params
- `.lighting()` — context manager for guide light (red pointer, no fire)
- `.marking()` — context manager for actual laser marking
- `c.goto(x, y)` — jump without firing (inside marking context)
- `c.mark(x, y)` — move while firing (inside marking context)
- `c.light(x, y)` — move guide light (inside lighting context)
- `.abort()` — emergency stop, kills command queue
- `.wait_for_machine_idle()` — block until all queued moves complete

Coordinates are 16-bit hex: 0x0000-0xFFFF, center 0x8000. The `mm_to_hex()` method converts mm to galvo coords.

### Safety Architecture
- **Hold-to-fire**: All laser operations require 3-second touch hold to start
- **Hold-to-stop**: All abort buttons require 1-second hold (prevents accidental stop)
- **Safety glasses checkbox**: Must be checked before any laser operation is enabled
- **Abort checks**: `engrave_qr_code()` and `engrave_bitmap()` check `abort_requested` at every row and every pass boundary
- **Hardware abort**: `controller.abort()` kills the galvo command queue immediately at USB level
- **Auto-abort on leave**: Navigating away from calibration screen during operation triggers abort

---

## Additional Resources

- [Buildroot Manual](https://buildroot.org/downloads/manual/manual.html)
- [Raspberry Pi Documentation](https://www.raspberrypi.com/documentation/)
- [Raspberry Pi libcamera Fork](https://github.com/raspberrypi/libcamera)
