#!/system/bin/sh
# 06/12: el limpiador de memoria del TCL (TctLowMem, 2 GB de RAM) cierra Termux a la fuerza y el bot
# de historias moría. Esto corre como usuario "shell" (lo arranca adb), así que no lo cierra: si el
# bot no está, abre Termux, y ~/.bashrc de Termux arranca nube/celular_correr.sh.
# Instalar (con cable): nube/vigia_instalar.sh. Dura hasta que se reinicie el celular.
while true; do
  if ! ps -A -o ARGS | grep -v grep | grep -q celular_correr.sh; then
    echo "$(date '+%F %T') el bot no estaba: abro Termux"
    input keyevent KEYCODE_WAKEUP
    am start -n com.termux/.app.TermuxActivity >/dev/null 2>&1
    sleep 30
  fi
  sleep 60
done
