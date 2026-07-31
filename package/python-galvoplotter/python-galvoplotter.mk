################################################################################
#
# python-galvoplotter
#
################################################################################

PYTHON_GALVOPLOTTER_VERSION = 0.2.0
PYTHON_GALVOPLOTTER_SOURCE = galvoplotter-$(PYTHON_GALVOPLOTTER_VERSION).tar.gz
PYTHON_GALVOPLOTTER_SITE = https://files.pythonhosted.org/packages/source/g/galvoplotter
PYTHON_GALVOPLOTTER_LICENSE = MIT
PYTHON_GALVOPLOTTER_SETUP_TYPE = setuptools
PYTHON_GALVOPLOTTER_DEPENDENCIES = libusb

$(eval $(python-package))
