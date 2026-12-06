#!/usr/bin/env bash
# Prende un AVD y espera a que Android termine de arrancar.
# Uso: prender.sh <avd> [ventana] [extra flags...]
#   ventana: corre con ventana en el DISPLAY actual (sesión en vivo); si no, -no-window.
set -e
AVD=$1; shift
VENTANA=""
if [ "$1" = "ventana" ]; then VENTANA=1; shift; fi
mkdir -p ~/.android
printf '%s\n' "$ADB_KEY" > ~/.android/adbkey
printf '%s\n' "$ADB_KEY_PUB" > ~/.android/adbkey.pub
chmod 600 ~/.android/adbkey
adb kill-server >/dev/null 2>&1 || true
adb start-server >/dev/null 2>&1 || { sleep 2; adb start-server >/dev/null 2>&1 || true; }
W="-no-window"; [ -n "$VENTANA" ] && W=""
# 06/12: o arranca en 40-110 s o se cuelga para siempre (misma copia): se corta a los 3 min y se
# vuelve a prender, hasta 4 veces, en vez de esperar 7 min y rendirse.
ok=0
for intento in 1 2 3 4; do
  nohup emulator -avd "$AVD" $W -no-audio -no-boot-anim -no-snapshot -no-metrics     -gpu swiftshader_indirect -memory 4096 -cores 4 -accel on "$@" >> emulador.log 2>&1 &
  for i in $(seq 1 36); do
    b=$(timeout 10 adb shell getprop sys.boot_completed 2>/dev/null | tr -dc '0-9') || true
    [ "$b" = "1" ] && ok=1 && break
    sleep 5
  done
  [ $ok = 1 ] && break
  echo "arranque colgado (intento $intento, $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2)): lo vuelvo a prender"
  pkill -9 -f qemu-system || true
  sleep 5
  find "${ANDROID_AVD_HOME:-$HOME/.android/avd}" -name '*.lock' -exec rm -rf {} + 2>/dev/null || true
done
[ $ok = 1 ] || { echo "no terminó de arrancar"; tail -40 emulador.log; exit 1; }
adb shell input keyevent 82 || true
for s in window_animation_scale transition_animation_scale animator_duration_scale; do
  adb shell settings put global $s 0 || true
done
adb shell settings put system screen_off_timeout 2147483647 || true
# 02/12: "Pixel Launcher isn't responding" tapaba Instagram y no se abría la lista de cuentas.
adb shell settings put global hide_error_dialogs 1 || true
echo "prendido: $AVD"
