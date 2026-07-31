################################################################################
#
# python-kivy
#
################################################################################

PYTHON_KIVY_VERSION = 2.3.1
PYTHON_KIVY_SOURCE = Kivy-$(PYTHON_KIVY_VERSION).tar.gz
PYTHON_KIVY_SITE = https://files.pythonhosted.org/packages/source/K/Kivy
PYTHON_KIVY_LICENSE = MIT
PYTHON_KIVY_LICENSE_FILES = LICENSE
PYTHON_KIVY_SETUP_TYPE = setuptools

# Modify setup.py to strip host paths from pkg-config output
define PYTHON_KIVY_POST_EXTRACT_CMDS
	sed -i '/cmd = .pkg-config --libs --cflags/a\    # Strip host contamination\n    filtered = []\n    for token in results:\n        t = token.decode("utf-8") if isinstance(token, bytes) else token\n        if t.startswith("-I") or t.startswith("-L"):\n            p = t[2:]\n            if p.startswith("/usr/local/") or p.startswith("/usr/include") or p.startswith("/usr/lib"):\n                continue\n        filtered.append(token)\n    results = filtered' $(@D)/setup.py
endef

# Build dependencies - SDL2 addons required by Kivy's pkg-config detection
PYTHON_KIVY_DEPENDENCIES = \
	host-python-cython \
	host-pkgconf \
	sdl2 \
	sdl2_image \
	sdl2_ttf \
	sdl2_mixer \
	libdrm \
	mesa3d \
	python3

# Force SDL2 backend - Kivy detects SDL2 via pkg-config
define PYTHON_KIVY_BUILD_CMDS
	(cd $(@D); \
	PKG_CONFIG="$(PKG_CONFIG_HOST_BINARY)" \
	PKG_CONFIG_PATH="" \
	PKG_CONFIG_SYSROOT_DIR="$(STAGING_DIR)" \
	PKG_CONFIG_LIBDIR="$(STAGING_DIR)/usr/lib/pkgconfig:$(STAGING_DIR)/usr/share/pkgconfig" \
	PKG_CONFIG_ALLOW_SYSTEM_CFLAGS=0 \
	PKG_CONFIG_ALLOW_SYSTEM_LIBS=0 \
	KIVY_GRAPHICS=gles \
	KIVY_SPLIT_EXAMPLES=0 \
	USE_X11=0 \
	USE_GSTREAMER=0 \
	USE_PANGOFT2=0 \
	$(PKG_PYTHON_SETUPTOOLS_ENV) \
	$(HOST_DIR)/bin/python3 setup.py build)
endef

define PYTHON_KIVY_INSTALL_TARGET_CMDS
	(cd $(@D); \
	PKG_CONFIG="$(PKG_CONFIG_HOST_BINARY)" \
	PKG_CONFIG_PATH="" \
	PKG_CONFIG_SYSROOT_DIR="$(STAGING_DIR)" \
	PKG_CONFIG_LIBDIR="$(STAGING_DIR)/usr/lib/pkgconfig:$(STAGING_DIR)/usr/share/pkgconfig" \
	PKG_CONFIG_ALLOW_SYSTEM_CFLAGS=0 \
	PKG_CONFIG_ALLOW_SYSTEM_LIBS=0 \
	KIVY_GRAPHICS=gles \
	KIVY_SPLIT_EXAMPLES=0 \
	$(PKG_PYTHON_SETUPTOOLS_ENV) \
	$(HOST_DIR)/bin/python3 setup.py install \
		--prefix=$(TARGET_DIR)/usr \
		--root=/ \
		--single-version-externally-managed)
endef

$(eval $(generic-package))
