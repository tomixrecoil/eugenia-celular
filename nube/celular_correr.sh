#!/data/data/com.termux/files/usr/bin/bash
# 02/12/2026 — Corre en el celular del negocio: cada 15 min sube la historia que falte.
# Lo deja andando celular_instalar.sh (y Termux:Boot al prender). Log: ~/historias.log
. ~/.eugenia_env
export ADB=adb ADB_SERIAL=127.0.0.1:5555
termux-wake-lock 2>/dev/null || true
cd ~/eugenia-celular
while true; do
  # 127.0.0.1:5555 queda abierto hasta que se reinicia el celular (adb tcpip 5555 del instalador).
  adb connect "$ADB_SERIAL" >/dev/null 2>&1
  if adb -s "$ADB_SERIAL" get-state >/dev/null 2>&1; then
    git pull -q --rebase -X theirs || true
    python historias_nube.py
    git add estado.json && git commit -qm "historias (celular) $(date -u +%F' '%H:%M)" && git push -q || true
  else
    echo "$(date) el celular no está conectado a sí mismo: volvé a activar la depuración inalámbrica"
  fi
  sleep 900
done
