################################################################################
#
# libcamera-apps (rpicam-apps - Raspberry Pi Fork)
#
################################################################################

LIBCAMERA_APPS_VERSION = v1.11.0
LIBCAMERA_APPS_SITE = $(call github,raspberrypi,rpicam-apps,$(LIBCAMERA_APPS_VERSION))
LIBCAMERA_APPS_LICENSE = BSD-2-Clause
LIBCAMERA_APPS_LICENSE_FILES = license.txt
LIBCAMERA_APPS_INSTALL_STAGING = YES

LIBCAMERA_APPS_DEPENDENCIES = \
	host-pkgconf \
	boost \
	libcamera \
	libexif \
	jpeg \
	tiff \
	libpng \
	libdrm

LIBCAMERA_APPS_CONF_ENV += BOOST_ROOT=$(STAGING_DIR)/usr

LIBCAMERA_APPS_CONF_OPTS = \
	-Denable_drm=enabled \
	-Denable_egl=disabled \
	-Denable_qt=disabled \
	-Denable_opencv=disabled \
	-Denable_tflite=disabled \
	-Denable_libav=disabled \
	-Ddisable_rpi_features=true

$(eval $(meson-package))
