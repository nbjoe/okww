# Only used for MuMu x86_64 inside com.winlator
R=/data/data/com.winlator/files/rootfs
L=/data/data/com.winlator/files/okww
export USER=xuser LOGNAME=xuser HOME=$R/home/xuser TMPDIR=$R/tmp
export WINEPREFIX=$HOME/.wine WINELOADER=$L/wine/bin/wine WINESERVER=$L/wine/bin/wineserver
export LD_LIBRARY_PATH=$L/lib NSS_WRAPPER_PASSWD=$L/passwd NSS_WRAPPER_GROUP=$L/group
export LD_PRELOAD=$L/lib/libnss_wrapper.so
export PATH=$L/wine/bin:/system/bin DISPLAY=$R/tmp/.X11-unix/X0 LANG=C.UTF-8 LC_ALL=C.UTF-8
export WINEESYNC=0 WINEDEBUG=fixme-all
export FONTCONFIG_FILE=$L/fonts.conf
export TZ=CST-8
