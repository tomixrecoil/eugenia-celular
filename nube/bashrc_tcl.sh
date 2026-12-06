# 06/12: ~/.bashrc de Termux en el TCL. Al abrirse Termux (lo abre nube/vigia_tcl.sh) arranca el bot.
if ! pgrep -f celular_correr.sh >/dev/null; then
  termux-wake-lock 2>/dev/null
  cd ~/eugenia-celular && nohup bash nube/celular_correr.sh >> ~/historias.log 2>&1 &
fi
