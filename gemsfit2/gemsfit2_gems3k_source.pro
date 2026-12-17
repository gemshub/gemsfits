##############################################################################################																							 
#    Copyright (C) 2013 by G. Dan Miron (mirondanro@yahoo.com)
#
#    GEMSFIT2 is free software: you can redistribute it and/or modify
#    it under the terms of the GNU Lesser General Public License as published by			
#    the Free Software Foundation, either version 3 of the License, or						
#    (at your option) any later version.													
#																							 
#    GEMSFIT2 is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of							
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the							
#    GNU Lesser General Public License for more details.									
#																							 
#    You should have received a copy of the GNU Lesser General Public License				
#    along with GEMSFIT2.  If not, see <http://www.gnu.org/licenses/>.
#   
#    GEMSFIT2 uses the GEMS3K solver of geochemical equilibria
#    (C) 2012 by GEMS Developer Team (http://gems.web.psi.ch/GEMS3K)
#    GEMSFIT2 is available under GNU Lesser General Public License v.3
#
#    GEMSFIT2 uses EJDB as internal databsse (http://ejdb.org)
#																							 
#    This is the qmake project file for generation of static GEMSFIT2 application
#  	configure serial, release version:      qmake "CONFIG += serial release" gemsfit.pro 
#  	configure parallelized, debug version:	qmake "CONFIG += mpi debug" gemsfit.pro      
#
#    -init <path to <GEMS3K>-dat.lst>
#    -run  <path to GEMSFIT2 input config file>
##############################################################################################


TEMPLATE	= app
#LANGUAGE        = C++
TARGET		= gem-fits

CONFIG -= qt
CONFIG += warn_on
CONFIG += console
#CONFIG += sanitaze sanitaze_thread
CONFIG += serial release
CONFIG += c++20

# check settengs
DEFINES         += useomp
DEFINES += CHECK_LOAD # to generate print for initial data after read input configuration.
DEFINES += OLD_EJDB # compile using ejdb1
DEFINES += OVERFLOW_EXCEPT  #compile with nan inf exceptions

DEFINES += IPMGEMPLUGIN
DEFINES += NODEARRAYLEVEL
#DEFINES += USE_NLOHMANNJSON
DEFINES += USE_THERMOFUN
#DEFINES += USE_THERMO_LOG
DEFINES += USE_GEMS3K_SOURCE

QMAKE_CXXFLAGS += -O3
QMAKE_LFLAGS += -O3

CONFIG( release,  debug|release ) {
        message( "Configuring for release build ..." )
        QMAKE_CFLAGS_RELEASE = -g -pedantic -fopenmp
        QMAKE_CXXFLAGS_RELEASE = -g -pedantic -fopenmp
}

CONFIG( debug,  debug|release ) {
        DEFINES += GEMSFIT_DEBUG
        QMAKE_CFLAGS_DEBUG = -g -fopenmp
        QMAKE_CXXFLAGS_DEBUG = -g -fopenmp
        message( "Configuring for debug build ..." )
}

CONFIG( mpi, serial|mpi ) {
        message( "Configuring for OPEN_MPI build ..." )
        QMAKE_CC	= mpicc
        QMAKE_CXX	= mpic++
        QMAKE_CFLAGS += $$system(mpicc --showme:compile) -fopenmp
        QMAKE_CFLAGS += $$system(mpicc --showme:compile)
        QMAKE_CXXFLAGS += -Wall -pedantic -fexceptions $$system(mpic++ --showme:compile) -Wl,-rpath -Wl,/usr/lib -Wl,-Bsymbolic-functions -fopenmp
#        QMAKE_CXXFLAGS += -Wall -pedantic -fexceptions $$system(mpic++ --showme:compile) -Wl,-rpath -Wl,/usr/lib -Wl,-Bsymbolic-functions
        LIBS +=  $$system(mpic++ --showme:link) -lnlopt -lm -lboost_system -llapack -lblas -larmadillo -lpthread -lz -fopenmp
#        LIBS +=  $$system(mpic++ --showme:link) -lnlopt -lm  -lboost_system -llapack -lblas -larmadillo -lpthread -lz -liomp5
}

#contains( CONFIG, serial ) {
CONFIG( serial, serial|mpi ) {
        message( "Configuring for serial build ..." )
        QMAKE_CC	= gcc
        QMAKE_CXX	= g++
        QMAKE_CFLAGS += -fopenmp
        QMAKE_CXXFLAGS += -Wall -pedantic -fexceptions -Wl,-rpath -Wl,/usr/lib -Wl,-Bsymbolic-functions -fopenmp
#        QMAKE_CXXFLAGS += -Wall -pedantic -fexceptions -Wl,-rpath -Wl,/usr/lib -Wl,-Bsymbolic-functions
        LIBS += -lnlopt -lm  -lboost_system -llapack -lblas -larmadillo -lpthread -lz -fopenmp
#        LIBS += -lnlopt -lm -lboost_system -llapack -lblas -larmadillo -lpthread -lz -liomp5
}

!macx-clang {
  INCLUDEPATH   += "/usr/local/include/ejdb"
  INCLUDEPATH   += "/usr/local/include/ejdb2"
}else{
  INCLUDEPATH   += "/usr/local/include"
  LIBPATH += "/usr/local/lib/"
}

FIT_CPP      =  ./src-fit
MUP_CPP      =  ./muparser/src
COMMON_CPP  =  ../common

FIT_H        =   $$FIT_CPP
MUP_H        =   $$MUP_CPP
COMMON_H     =   $$COMMON_CPP

DEPENDPATH   += $$FIT_H
DEPENDPATH   += $$KEYS_H
DEPENDPATH   += $$MUP_H
DEPENDPATH   += $$COMMON_H

INCLUDEPATH  += $$FIT_H
INCLUDEPATH  += $$KEYS_H
INCLUDEPATH  += $$MUP_H
INCLUDEPATH   += $$COMMON_H

OBJECTS_DIR       = obj

include($$COMMON_CPP/common.pri)
include($$FIT_CPP/fit.pri)
include($$MUP_CPP/muparser.pri)

contains(DEFINES, OLD_EJDB) {
    message("OLD_EJDB is defined")
    CONFIG(release, debug|release): LIBS += -lejdb -lyaml-cpp
    CONFIG(debug, debug|release): LIBS += -lejdb -lyaml-cpp
}
else {
    message("OLD_EJDB is NOT defined")
    CONFIG(release, debug|release): LIBS += -lejdb2 -lyaml-cpp
    CONFIG(debug, debug|release): LIBS += -lejdb2 -lyaml-cpp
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

