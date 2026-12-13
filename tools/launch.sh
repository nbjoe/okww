#!/data/data/com.winlator/files/okww/bin/busybox sh
# OKWW_MUMU_WINE_V1. Original ARM64 Box64 stays in files/okww/box64.stock.
L=/data/data/com.winlator/files/okww
R=/data/data/com.winlator/files/rootfs
B=$L/bin/busybox
if [ "$("$B" readlink "$R/home/xuser")" != xuser-1 ]; then
    exec "$L/box64.stock" "$@"
fi
umask 077
exec >>"$L/launch.log" 2>&1
echo "=== $("$B" date) ==="
echo "home=$HOME display=$DISPLAY prefix=$WINEPREFIX wd=$PWD"
printf 'arg <%s>\n' "$@"
echo "libs=$LD_LIBRARY_PATH preload=$LD_PRELOAD"
unset LD_PRELOAD LD_LIBRARY_PATH
. "$L/wine-env.sh"
case "$1" in
    wine|wine64|*/wine|*/wine64) shift ;;
    --version|-v) exec "$WINELOADER" --version ;;
    *) echo "Unsupported Winlator launch command"; exit 64 ;;
esac
exec "$WINELOADER" "$@"
