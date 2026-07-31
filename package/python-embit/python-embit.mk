################################################################################
#
# python-embit
#
################################################################################

PYTHON_EMBIT_VERSION = 0.8.0
PYTHON_EMBIT_SOURCE = embit-$(PYTHON_EMBIT_VERSION).tar.gz
PYTHON_EMBIT_SITE = https://files.pythonhosted.org/packages/source/e/embit
PYTHON_EMBIT_LICENSE = MIT
PYTHON_EMBIT_SETUP_TYPE = setuptools

# embit ships prebuilt libsecp256k1 .so files for x86_64/i686/macOS.
# These fail buildroot's architecture check on aarch64.
# Remove them — embit falls back to pure Python ctypes or its own impl.
define PYTHON_EMBIT_REMOVE_PREBUILT
	find $(TARGET_DIR)/usr/lib/python*/site-packages/embit/ \
		-name "libsecp256k1_*" -type f -delete 2>/dev/null || true
endef
PYTHON_EMBIT_POST_INSTALL_TARGET_HOOKS += PYTHON_EMBIT_REMOVE_PREBUILT

$(eval $(python-package))
