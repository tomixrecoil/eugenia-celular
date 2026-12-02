#!/data/data/com.termux/files/usr/bin/bash
# 02/12/2026 — Conecta el celular consigo mismo (depuración inalámbrica) y arranca el bot.
# Uso: bash celular_conectar.sh <puerto-de-emparejar> <código-6-números> <puerto-de-conexión>
#   (los 3 datos salen en Ajustes > Opciones de desarrollador > Depuración inalámbrica)
set -e
adb pair "127.0.0.1:$1" "$2"
adb connect "127.0.0.1:$3"
sleep 2
adb -s "127.0.0.1:$3" tcpip 5555      # puerto fijo hasta el próximo reinicio
sleep 3
adb connect 127.0.0.1:5555
adb -s 127.0.0.1:5555 install -r ~/eugenia-celular/apk/adbkeyboard.apk || true
nohup bash ~/eugenia-celular/nube/celular_correr.sh >> ~/historias.log 2>&1 &
echo "ANDANDO. El registro está en ~/historias.log (tail -f ~/historias.log)"
