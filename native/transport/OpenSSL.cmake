# SPDX-License-Identifier: GPL-3.0-only
# Experimental dependency build, included only by the SDK-generated native probe.
# Use the compiler and target configuration provided by the official Vega CMake build.
include(ExternalProject)
if(NOT CMAKE_CROSSCOMPILING OR NOT CMAKE_SYSTEM_NAME STREQUAL "Linux")
  message(FATAL_ERROR "Build from the official Vega native SDK project")
endif()
if(CMAKE_SYSTEM_PROCESSOR STREQUAL "aarch64")
  set(IMMICH_OPENSSL_TARGET linux-aarch64)
elseif(CMAKE_SYSTEM_PROCESSOR MATCHES "^arm(v7.*)?$")
  set(IMMICH_OPENSSL_TARGET linux-armv4)
elseif(CMAKE_SYSTEM_PROCESSOR STREQUAL "x86_64")
  set(IMMICH_OPENSSL_TARGET linux-x86_64)
else()
  message(FATAL_ERROR "Unsupported Vega target architecture")
endif()
find_program(IMMICH_MAKE make REQUIRED)
find_package(Perl REQUIRED)
set(IMMICH_OPENSSL_PREFIX "${CMAKE_CURRENT_BINARY_DIR}/immich-openssl")
set(IMMICH_OPENSSL_ARCHIVE "${IMMICH_TRANSPORT_SOURCES}/openssl-3.5.10.tar.gz")
if(NOT EXISTS "${IMMICH_OPENSSL_ARCHIVE}")
  message(FATAL_ERROR "Stage the pinned upstream archives first")
endif()
# Verified static configuration. OFF is retained for reproducing legacy builds.
option(IMMICH_OPENSSL_NO_DSO "Disable OpenSSL dynamic shared object loading" ON)
set(IMMICH_OPENSSL_DSO_OPTION "")
if(IMMICH_OPENSSL_NO_DSO)
  set(IMMICH_OPENSSL_DSO_OPTION no-dso)
endif()
ExternalProject_Add(immich_openssl
  URL "${IMMICH_OPENSSL_ARCHIVE}"
  URL_HASH SHA256=809c73022dfbda5dc7c6c6908cb838d59cbbace61c02f4e6b5cbf0b3c456ca03
  INSTALL_DIR "${IMMICH_OPENSSL_PREFIX}"
  CONFIGURE_COMMAND ${CMAKE_COMMAND} -E env
    "CC=${CMAKE_C_COMPILER}" "AR=${CMAKE_AR}" "RANLIB=${CMAKE_RANLIB}"
    "CFLAGS=${CMAKE_C_FLAGS}"
    ${PERL_EXECUTABLE} <SOURCE_DIR>/Configure ${IMMICH_OPENSSL_TARGET}
    no-shared no-apps no-tests no-docs no-module ${IMMICH_OPENSSL_DSO_OPTION}
    --prefix=<INSTALL_DIR> --libdir=lib --openssldir=/pkg/assets/openssl
  BUILD_COMMAND ${IMMICH_MAKE} -j4 build_libs
  INSTALL_COMMAND ${IMMICH_MAKE} install_sw
  INSTALL_BYPRODUCTS
    "${IMMICH_OPENSSL_PREFIX}/lib/libssl.a"
    "${IMMICH_OPENSSL_PREFIX}/lib/libcrypto.a"
  LOG_CONFIGURE ON LOG_BUILD ON LOG_INSTALL ON
)
add_dependencies(${IMMICH_TRANSPORT_TARGET} immich_openssl)
