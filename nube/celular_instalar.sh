#!/data/data/com.termux/files/usr/bin/bash
# 02/12/2026 — Instala el bot de historias en el celular real del negocio (TCL 405, Termux).
# Uso (una sola vez, en Termux):  bash celular_instalar.sh <clave-que-te-paso-Claude>
set -e
CLAVE="$1"; [ -n "$CLAVE" ] || { echo "Falta la clave: bash celular_instalar.sh <clave>"; exit 1; }
pkg update -y && pkg install -y python python-pillow git android-tools ffmpeg openssl termux-api
termux-setup-storage || true
cd ~
[ -d eugenia-celular ] || git clone https://github.com/tomixrecoil/eugenia-celular.git
cd eugenia-celular
openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -pass pass:"$CLAVE" -in nube/celular.env.enc -out ~/.eugenia_env
chmod 600 ~/.eugenia_env
. ~/.eugenia_env
git remote set-url origin "https://x-access-token:${GIT_TOKEN}@github.com/tomixrecoil/eugenia-celular.git"
git config user.name tomixrecoil; git config user.email 67366164+tomixrecoil@users.noreply.github.com
# Que arranque solo al abrir Termux (y con Termux:Boot, al prender el celular).
mkdir -p ~/.termux/boot
printf '#!/data/data/com.termux/files/usr/bin/bash\nbash ~/eugenia-celular/nube/celular_correr.sh >> ~/historias.log 2>&1 &\n' > ~/.termux/boot/eugenia
chmod +x ~/.termux/boot/eugenia
echo "LISTO. Ahora: emparejar la depuración inalámbrica (paso 5 del instructivo)."
