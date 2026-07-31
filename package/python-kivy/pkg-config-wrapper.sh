#!/bin/sh
# Wrapper to prevent pkg-config from leaking host paths during cross-compilation

export PKG_CONFIG_PATH=""
export PKG_CONFIG_LIBDIR="$1"
export PKG_CONFIG_SYSROOT_DIR="$2"
export PKG_CONFIG_ALLOW_SYSTEM_CFLAGS=0
export PKG_CONFIG_ALLOW_SYSTEM_LIBS=0

shift 2
exec "$@"
