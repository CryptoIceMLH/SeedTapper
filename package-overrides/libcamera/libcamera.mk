################################################################################
#
# libcamera (Raspberry Pi Downstream Fork)
#
################################################################################

# Use Raspberry Pi's downstream libcamera fork instead of upstream
# Upstream (git.linuxtv.org) doesn't support Pi 5's RP1-CFE camera frontend
# Using static tarball to avoid git/hash issues

LIBCAMERA_VERSION = v0.6.0+rpt20251202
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
	boost \
	libpisp

LIBCAMERA_CONF_OPTS = \
	-Dauto_features=disabled \
	-Dandroid=disabled \
	-Dcam=disabled \
	-Ddocumentation=disabled \
	-Dgstreamer=disabled \
	-Dipas=rpi/vc4,rpi/pisp \
	-Dlc-compliance=disabled \
	-Dpipelines=rpi/vc4,rpi/pisp \
	-Dpycamera=disabled \
	-Dqcam=disabled \
	-Dtest=false \
	-Dtracing=disabled \
	-Dudev=disabled \
	-Dv4l2=true

$(eval $(meson-package))
