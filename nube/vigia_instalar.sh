#!/usr/bin/env bash
# Desde una PC con el TCL por cable: deja el puerto 5555 abierto y el vigilante corriendo.
# Uso: ADB=adb SERIE=<serie> bash nube/vigia_instalar.sh
set -e
export MSYS_NO_PATHCONV=1
A="${ADB:-adb} ${SERIE:+-s $SERIE}"
$A tcpip 5555; sleep 6
$A push nube/vigia_tcl.sh /data/local/tmp/vigia_tcl.sh
$A shell svc power stayon true      # pantalla prendida mientras cargue (Instagram la necesita)
$A shell "pkill -f vigia_tcl.sh; true" || true
$A shell "setsid nohup sh /data/local/tmp/vigia_tcl.sh >> /data/local/tmp/vigia.log 2>&1 < /dev/null &"
sleep 3
$A shell "ps -A -o PID,PPID,ARGS | grep vigia_tcl | grep -v grep"
