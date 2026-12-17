
TEMPLATE	= app
LANGUAGE        = C++
TARGET		= fits_shell

#CONFIG -= warn_on
#CONFIG += warn_off
CONFIG += thread
CONFIG += c++20

QT   += core gui widgets
QT   += svg printsupport concurrent
QT   += charts help

DEFINES         += OLD_EJDB # compile using ejdb1
DEFINES         += IPMGEMPLUGIN
#DEFINES += NODEARRAYLEVEL
#DEFINES += USE_NLOHMANNJSON
DEFINES += USE_THERMOFUN
DEFINES += USE_THERMO_LOG
DEFINES += USE_GEMS3K_SOURCE

QMAKE_CXXFLAGS += -O3 -fno-inline-small-functions -DIW_STATIC
QMAKE_LFLAGS += -O3 -fno-inline-small-functions
QMAKE_CFLAGS += -DIW_STATIC

!win32 {
  DEFINES += __unix
  INCLUDEPATH   += "/usr/local/include/ejdb"
  INCLUDEPATH   += "/usr/local/include/ejdb2"
}

macx-g++ {
  DEFINES += __APPLE__
}

macx-clang {
  DEFINES += __APPLE__
  INCLUDEPATH   += "/usr/local/include"
}
else {
}

RESOURCES      = ./fgui.qrc

CHARTS_CPP   =  ./charts
DATAMAN_CPP  =  ./dataman
DIALOGS_CPP  =  ./dialogs
COMMON_CPP  =  ../common

CHARTS_H     =  $$CHARTS_CPP
DATAMAN_H    =  $$DATAMAN_CPP
DIALOGS_H    =  $$DIALOGS_CPP
COMMON_H     =  $$COMMON_CPP

win32{
   EJDB_LIB_PATH =  $$EJDB_PATH/build-win32
}

DEPENDPATH   += $$CHARTS_H
DEPENDPATH   += $$DIALOGS_H
DEPENDPATH   += $$COMMON_H
DEPENDPATH   += $$GEMS3K_H
DEPENDPATH   += $$KEYS_H

INCLUDEPATH   += $CHARTS_H
INCLUDEPATH   += $$DATAMAN_H
INCLUDEPATH   += $$DIALOGS_H
INCLUDEPATH   += $$COMMON_H
INCLUDEPATH   += $$KEYS_H

MOC_DIR = tmp
UI_DIR        = $$MOC_DIR
OBJECTS_DIR   = obj

include($$CHARTS_CPP/charts.pri)
include($$DATAMAN_CPP/dataman.pri)
include($$DIALOGS_CPP/dialogs.pri)
include($$COMMON_CPP/common.pri)

contains(DEFINES, OLD_EJDB) {
message("OLD_EJDB is defined")
CONFIG(release, debug|release): LIBS += -lejdb -lyaml-cpp
CONFIG(debug, debug|release): LIBS += -lejdb -lyaml-cpp
}
else
{
message("OLD_EJDB is NOT defined")
# CONFIG(release, debug|release): LIBS += -lejdb2 -lyaml-cpp
# CONFIG(debug, debug|release): LIBS += -lejdb2 -lyaml-cpp
}

contains(DEFINES, USE_GEMS3K_SOURCE) {
    message("USE_GEMS3K_SOURCE is defined")
    # GEMS3K sources from the GEMS3K clone next to gemsfits (not the submodule)
    GEMS3K_CPP     =  $$PWD/../../GEMS3K/GEMS3K
    !exists($$GEMS3K_CPP/gems3k.pri): error("GEMS3K sources not found in $$GEMS3K_CPP. Clone GEMS3K next to gemsfits.")
    GEMS3K_H       =  $$GEMS3K_CPP
    DEPENDPATH     += $$GEMS3K_H
    INCLUDEPATH    += $$GEMS3K_H
    include($$GEMS3K_CPP/gems3k.pri)
    # GEMS3K needs the Eigen headers. EIGEN_INCLUDE overrides the default location.
    isEmpty(EIGEN_INCLUDE): EIGEN_INCLUDE = /usr/local/include/eigen3
    !exists($$EIGEN_INCLUDE/Eigen/QR): error("Eigen headers not found in $$EIGEN_INCLUDE. Set EIGEN_INCLUDE.")
    INCLUDEPATH    += $$EIGEN_INCLUDE
} else {
    message("USE_GEMS3K_SOURCE is NOT defined")
    INCLUDEPATH   += "/usr/local/include/GEMS3K"
    DEPENDPATH    += "/usr/local/include/GEMS3K"
    LIBS          += -lGEMS3K
}

contains(DEFINES, USE_THERMOFUN) {
  # ThermoFun and ChemicalFun: THERMOFUN_PREFIX names their install folder
  # (qmake argument THERMOFUN_PREFIX=/path, or the environment variable THERMOFUN_PREFIX).
  # Default: the install next to this repository (../../thermofun/install-sys), else /usr/local.
  # Build them with the same compiler as this program (the system g++ of the Qt kit):
  # a library built with a newer conda g++ fails to link.
  isEmpty(THERMOFUN_PREFIX): THERMOFUN_PREFIX = $$(THERMOFUN_PREFIX)
  THERMOFUN_LIB = libThermoFun.so
  macx: THERMOFUN_LIB = libThermoFun.dylib
  isEmpty(THERMOFUN_PREFIX):exists($$PWD/../../thermofun/install-sys/lib/$$THERMOFUN_LIB): THERMOFUN_PREFIX = $$PWD/../../thermofun/install-sys
  isEmpty(THERMOFUN_PREFIX): THERMOFUN_PREFIX = /usr/local
  # A relative path starts at the build folder. The rpath must not depend on the folder the program starts from.
  # The shell follows symbolic links in the path; absolute_path alone does not.
  unix: THERMOFUN_REAL = $$system(cd $$shell_quote($$OUT_PWD) && CDPATH= cd -P $$shell_quote($$THERMOFUN_PREFIX) 2>/dev/null && pwd -P, lines)
  !isEmpty(THERMOFUN_REAL): THERMOFUN_PREFIX = $$THERMOFUN_REAL
  THERMOFUN_PREFIX = $$absolute_path($$THERMOFUN_PREFIX, $$OUT_PWD)
  message("ThermoFun from: $$THERMOFUN_PREFIX")
  # Put these headers before /usr/local/include, which can hold an older ThermoFun
  INCLUDEPATH = $$THERMOFUN_PREFIX/include $$INCLUDEPATH
  LIBS += -L$$THERMOFUN_PREFIX/lib -lThermoFun -lChemicalFun
  unix:QMAKE_LFLAGS += "-Wl,-rpath,$$shell_quote($$THERMOFUN_PREFIX/lib)"
} ## end USE_THERMOFUN

