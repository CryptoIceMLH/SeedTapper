################################################################################
#
# libpisp - Raspberry Pi Image Signal Processor library
#
################################################################################

LIBPISP_VERSION = v1.2.1
LIBPISP_SITE = $(call github,raspberrypi,libpisp,$(LIBPISP_VERSION))
LIBPISP_LICENSE = BSD-2-Clause
LIBPISP_LICENSE_FILES = LICENCE
LIBPISP_INSTALL_STAGING = YES

LIBPISP_DEPENDENCIES = \
	host-pkgconf \
	boost \
	json-for-modern-cpp

LIBPISP_CONF_OPTS = \
	-Dauto_features=disabled

$(eval $(meson-package))
