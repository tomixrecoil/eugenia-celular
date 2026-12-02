#!/data/data/com.termux/files/usr/bin/bash
# 02/12/2026 — Corre en el celular del negocio: cada 15 min sube la historia que falte.
# Lo deja andando celular_instalar.sh (y Termux:Boot al prender). Log: ~/historias.log
. ~/.eugenia_env
export ADB=adb ADB_SERIAL=127.0.0.1:5555 SIN_TECLADO_ADB=1
termux-wake-lock 2>/dev/null || true
cd ~/eugenia-celular
while true; do
  # 127.0.0.1:5555 queda abierto hasta que se reinicia el celular (adb tcpip 5555 del instalador).
  adb connect "$ADB_SERIAL" >/dev/null 2>&1
  if adb -s "$ADB_SERIAL" get-state >/dev/null 2>&1; then
    git pull -q --rebase -X theirs || true
    # 02/12: con animaciones, uiautomator no lee la pantalla del editor (se colgaba 25 min)
    for k in window_animation_scale transition_animation_scale animator_duration_scale; do adb -s "$ADB_SERIAL" shell settings put global $k 0; done
    if [ "$(cat celular_real.txt 2>/dev/null)" = "si" ]; then
      python historias_nube.py > ultima_corrida_celular.txt 2>&1
    else
      echo "$(date -u) conectado; esperando que Claude lo active (celular_real.txt=si)" > ultima_corrida_celular.txt
    fi
    cat ultima_corrida_celular.txt
    # el registro va al repo para poder verlo de afuera (no tiene claves: nunca se imprimen)
    date +%s > latido_celular.txt   # GitHub lo mira: si pasa 1 h sin latido, sube él
    git add estado.json ultima_corrida_celular.txt latido_celular.txt && git commit -qm "historias (celular) $(date -u +%F' '%H:%M)" ; git push -q || { git pull -q --rebase -X theirs; git push -q; } || true
  else
    echo "$(date) el celular no está conectado a sí mismo: volvé a activar la depuración inalámbrica"
  fi
  sleep 900
done
