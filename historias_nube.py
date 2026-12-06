"""Historias de Instagram con sticker de enlace, desde GitHub (18/11/2026, pedido de Tomix:
"todos los días cada reel que sale se sube como historia, sin depender de mi PC").

La API de Meta no deja poner el sticker de enlace: se usa la app de Instagram dentro de un
emulador de Android. El emulador (con las 4 cuentas ya abiertas) es una copia del de la PC,
guardada como descarga privada de este repo. El workflow lo prende y corre esto.

- Lee `stock/publicados.json` de R2 (por la puerta de GitHub) para saber qué salió.
- El video sale de R2 (`reels/<id>.mp4`) o, si ya no está, de Instagram (media_url).
- Lo hecho queda en estado.json, que el workflow commitea al terminar.
- Un reel con más de MAX_HORAS de publicado ya no se sube (llegó tarde).
"""
import json, os, subprocess, sys, tempfile, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ESTADO = ROOT / "estado.json"
MAX_HORAS = 14
Y_STICKER = 0.635         # 23/11 (Tomix: "justo abajo de los subtítulos, casi pegado pero sin estar pegado"): donde EMPIEZA el botón, fracción del alto del video. Nuestros subtítulos terminan ~0.62.
CUENTAS = {               # nicho: (usuario de Instagram, página de Facebook)
    "hidroponia": ("ecosistema.hidroponico", "615394648318530"),
    "bonsai": ("bonsai.en.casa.desde.cero", "620810857774404"),
    "terrarios": ("terrario.academia", "227267413796018"),
    "herbologia": ("academia.herbologica", "1094407060431618"),
}
GRAPH = "https://graph.facebook.com/v21.0"
IG_ID = {"hidroponia": "17841462466436017", "bonsai": "17841477234572039",
         "terrarios": "17841472667208280", "herbologia": "17841422824821498"}


def avisar_mail(asunto, texto):
    """02/12: mail de Eugenia a Tomix (Worker eugenia-mail-recuperacion, /notify)."""
    k = os.environ.get("NOTIFY_KEY", "")
    if not k:
        return
    try:
        req = urllib.request.Request(
            "https://eugenia-mail-recuperacion.goldentimeshift.workers.dev/notify?key=" + urllib.parse.quote(k),
            data=json.dumps({"subject": asunto, "text": texto}).encode(), method="POST",
            headers={"content-type": "application/json", "user-agent": "eugenia-historias/1.0"})
        urllib.request.urlopen(req, timeout=60).read()
    except Exception as e:  # noqa: BLE001
        print("no pude mandar el mail de aviso:", str(e)[:120], flush=True)


def log(*a):
    print(datetime.now(timezone.utc).strftime("%H:%M"), *a, flush=True)


def _puerta(key):
    base = os.environ["PUERTA_R2_URL"].strip().rstrip("/")
    req = urllib.request.Request(f"{base}/o/{urllib.parse.quote(key)}")
    req.add_header("x-clave", os.environ["PUERTA_R2_KEY"].strip())
    req.add_header("user-agent", "eugenia-historias/1.0")
    return urllib.request.urlopen(req, timeout=600)


def get_json(key):
    try:
        with _puerta(key) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:  # noqa: BLE001
        return None


def bajar_reel(p, destino):
    """De R2 si sigue ahí; si no, de Instagram con el token de la página."""
    try:
        with _puerta(p.get("video_key") or f"reels/{p['id']}.mp4") as r, open(destino, "wb") as f:
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                f.write(b)
        if destino.stat().st_size > 100_000:
            return
    except Exception:  # noqa: BLE001
        pass
    tb = os.environ["META_PAGE_ACCESS_TOKEN"].strip()
    pagina = CUENTAS[p["nicho"]][1]
    tok = json.load(urllib.request.urlopen(f"{GRAPH}/{pagina}?fields=access_token&access_token={tb}",
                                           timeout=60))["access_token"]
    d = json.load(urllib.request.urlopen(
        f"{GRAPH}/{p['ig_media_id']}?fields=media_url&access_token={tok}", timeout=60))
    urllib.request.urlretrieve(d["media_url"], destino)


def ultima_historia(n):
    """Hora UTC (YYYY-MM-DDTHH:MM:SS) de la historia más nueva que muestra la cuenta, o ''."""
    tb = os.environ["META_PAGE_ACCESS_TOKEN"].strip()
    tok = json.load(urllib.request.urlopen(
        f"{GRAPH}/{CUENTAS[n][1]}?fields=access_token&access_token={tb}", timeout=60))["access_token"]
    s = json.load(urllib.request.urlopen(
        f"{GRAPH}/{IG_ID[n]}/stories?fields=timestamp&access_token={tok}", timeout=60))
    return max((x["timestamp"][:19] for x in s.get("data", [])), default="")


def historias_vivas(n):
    """Ids de las historias que Instagram muestra hoy en la cuenta (API de Meta). Es la
    prueba de que se subió: el 19/11 la última de cada corrida se perdía porque el
    emulador se apagaba antes de terminar de subirla, y el script la daba por hecha."""
    tb = os.environ["META_PAGE_ACCESS_TOKEN"].strip()
    tok = json.load(urllib.request.urlopen(
        f"{GRAPH}/{CUENTAS[n][1]}?fields=access_token&access_token={tb}", timeout=60))["access_token"]
    # 21/11: Meta a veces no devuelve instagram_business_account (ni con el token de la
    # página): el id de cada cuenta de IG es fijo, va escrito (los mismos del Worker).
    ig = IG_ID[n]
    s = json.load(urllib.request.urlopen(
        f"{GRAPH}/{ig}/stories?fields=timestamp&access_token={tok}", timeout=60))
    return {x["id"] for x in s.get("data", [])}


def historia_api(p):
    """06/12 (Tomix: "cada reel, su historia, siempre; todo en la nube"): si el emulador no
    pudo, la historia sale por la API oficial de Instagram (la misma de los reels).
    shortcut: la API no permite el sticker de link; la historia sale sin botón."""
    n = p["nicho"]
    tb = os.environ["META_PAGE_ACCESS_TOKEN"].strip()
    tok = json.load(urllib.request.urlopen(
        f"{GRAPH}/{CUENTAS[n][1]}?fields=access_token&access_token={tb}", timeout=60))["access_token"]
    tmp = Path(tempfile.mkdtemp())
    src = tmp / "reel.mp4"
    bajar_reel(p, src)
    dst = ajustar_duracion(src, tmp / "historia.mp4")
    base = (p.get("r2_url") or "https://marketing-ig-scheduler.goldentimeshift.workers.dev/v/reels/x").rsplit("/reels/", 1)[0]
    key = f"reels/{p['id']}.mp4" if dst == src and p.get("r2_url") else f"reels/historia-{p['id']}.mp4"
    if key.startswith("reels/historia-"):     # versión de <= 60 s, servida por el Worker (/v/)
        req = urllib.request.Request(os.environ["PUERTA_R2_URL"].strip().rstrip("/") + "/o/" + key,
                                     data=dst.read_bytes(), method="PUT")
        req.add_header("x-clave", os.environ["PUERTA_R2_KEY"].strip())
        req.add_header("user-agent", "eugenia-historias/1.0")
        req.add_header("content-type", "video/mp4")
        urllib.request.urlopen(req, timeout=600).read()

    def post(ruta, **kw):
        kw["access_token"] = tok
        return json.load(urllib.request.urlopen(urllib.request.Request(
            f"{GRAPH}/{ruta}", data=urllib.parse.urlencode(kw).encode(), method="POST"), timeout=120))
    cid = post(f"{IG_ID[n]}/media", media_type="STORIES", video_url=f"{base}/{key}")["id"]
    for _ in range(60):
        st = json.load(urllib.request.urlopen(
            f"{GRAPH}/{cid}?fields=status_code&access_token={tok}", timeout=60)).get("status_code")
        if st == "FINISHED":
            break
        if st == "ERROR":
            raise RuntimeError("Instagram rechazó el video de la historia")
        time.sleep(10)
    return post(f"{IG_ID[n]}/media_publish", creation_id=cid)["id"]


def ajustar_duracion(src, dst):
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                "-of", "csv=p=0", str(src)], capture_output=True, text=True).stdout.strip() or 0)
    if dur <= 59.5:
        return src
    f = dur / 59.5
    if f <= 1.06:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-filter_complex",
                        f"[0:v]setpts=PTS/{f}[v];[0:a]atempo={f}[a]", "-map", "[v]", "-map", "[a]",
                        "-c:v", "libx264", "-crf", "20", "-preset", "veryfast", "-c:a", "aac", str(dst)], check=True)
    else:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-t", "59.5", "-c", "copy", str(dst)], check=True)
    return dst


def emulador_vivo():
    r = subprocess.run([os.environ.get("ADB", "adb"), "-s", os.environ.get("ADB_SERIAL", "emulator-5554"), "shell", "getprop", "sys.boot_completed"],
                       capture_output=True, text=True, timeout=30)
    return r.stdout.strip() == "1"


def asegurar_emulador():
    """21/11: en GitHub el emulador a veces se cierra solo (error de gráficos de Instagram,
    sin falta de memoria) y se perdían las historias que quedaban. Si está caído, se
    vuelve a prender acá mismo y se sigue con la próxima."""
    try:
        if emulador_vivo():
            return
    except Exception:  # noqa: BLE001
        pass
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    log("el emulador está caído: lo vuelvo a prender")
    subprocess.run(["pkill", "-f", "qemu-system"], capture_output=True)
    time.sleep(5)
    r = subprocess.run(["bash", "nube/prender.sh", "eugenia_cel"], capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        log("no volvió a prender")
        return
    subprocess.run([os.environ.get("ADB", "adb"), "-s", os.environ.get("ADB_SERIAL", "emulator-5554"), "shell", "ime", "set", "com.android.adbkeyboard/.AdbIME"],
                   capture_output=True, timeout=60)
    log("emulador prendido de nuevo")


def texto_boton(p, est) -> str:
    """El texto del sticker (textos_boton.py): no siempre "VER CURSO". Se guardan los
    últimos de cada nicho en estado.json para no repetirlos."""
    # Con el teclado ADB el botón lleva emoji; sin él, solo letras (18/11).
    import historia_emulador as _he
    os.environ["TECLADO_ADB"] = "1" if _he.teclado_adb() else ""
    usados = est.setdefault("textos", {}).setdefault(p["nicho"], [])
    try:
        import textos_boton
        t = textos_boton.elegir(p, usados)
    except Exception:  # noqa: BLE001
        t = "VER CURSO"
    usados.append(t)
    del usados[:-15]
    return t


def main():
    probar = "--probar" in sys.argv
    # 02/12: cuando las sube el celular real del negocio (celular_real.txt con "si"), GitHub no
    # prende el emulador: así no suben la misma historia los dos.
    marca = ROOT / "celular_real.txt"
    if os.environ.get("GITHUB_ACTIONS") and marca.is_file() and marca.read_text().strip() == "si":
        # 02/12 (Tomix: "GitHub como respaldo"): el celular deja la hora en latido_celular.txt en
        # cada vuelta (cada 15 min). Si hace más de 1 h que no aparece, las sube GitHub.
        try:
            latido = int((ROOT / "latido_celular.txt").read_text().split()[0])
        except Exception:  # noqa: BLE001
            latido = 0
        quieto = (time.time() - latido) / 60
        if quieto < 60:
            print("pendientes: 0 (las sube el celular real)")
            return
        log(f"el celular no da señales hace {quieto:.0f} min: las subo yo (respaldo)")
        # shortcut: un solo mail por caída gracias a la ventana de 15 min del reloj; si el reloj
        # cambia de ritmo, guardar el aviso en estado.json
        if 60 <= quieto < 75 and not probar:
            avisar_mail("Eugenia: el celular de las historias dejó de responder",
                        f"Hace {quieto:.0f} minutos que el celular del negocio no sube historias.\n"
                        "Mientras tanto las sube GitHub con el emulador.\n\n"
                        "Para que vuelva: fijate que esté prendido, en el wifi y con Termux abierto. "
                        "Si se reinició, enchufalo a la PC y avisale a Claude.")
    try:
        est = json.loads(ESTADO.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        est = {}
    ahora = datetime.now(timezone.utc)
    if not est.get("desde"):
        # Arranca con lo publicado en las últimas horas (no con todo lo viejo).
        est = {"desde": (ahora - timedelta(hours=MAX_HORAS)).isoformat(), "hechas": {}, "fallas": {}}
    hechas, fallas = est.setdefault("hechas", {}), est.setdefault("fallas", {})
    limite = (ahora - timedelta(hours=MAX_HORAS)).isoformat()
    pubs = get_json("stock/publicados.json") or []
    pend = [p for p in pubs
            if p.get("nicho") in CUENTAS and p.get("id") and p["id"] not in hechas
            and str(p.get("ts", "")) >= max(est["desde"], limite)
            and p.get("ig_media_id") and p.get("nicho") not in est.get("pausadas", [])
            and est.get("pausa_hasta", {}).get(p.get("nicho"), "") < ahora.isoformat()]
    # 22/11 (Tomix: "la historia de su video más reciente"): por cuenta, solo el último reel.
    # Antes se encolaban todos los de las últimas horas y uno viejo que no quedó anotado se
    # subía dos veces (hidro 21/11 22:40 y 22/11 10:58) mientras el nuevo esperaba atrás.
    ultimo = {}
    for q in pubs:
        if q.get("nicho") in CUENTAS and q.get("ig_media_id"):
            if str(q.get("ts", "")) > str(ultimo.get(q["nicho"], {}).get("ts", "")):
                ultimo[q["nicho"]] = q
    pend = [q for q in pend if ultimo.get(q["nicho"], {}).get("id") == q["id"]]
    # Y si Instagram ya muestra una historia de la cuenta publicada DESPUÉS de ese reel, está
    # hecha (subió pero la corrida no llegó a anotarla): no se repite.
    for q in list(pend):
        try:
            ts = ultima_historia(q["nicho"])
        except Exception as e:  # noqa: BLE001
            log(f"  no pude leer las historias de {q['nicho']}: {str(e)[:80]}")
            continue
        # Solo cuenta si la historia es posterior a un intento de subir ESTE reel (22/11: una
        # historia repetida del reel anterior salió después del reel nuevo).
        it = est.get("intentos", {}).get(q["nicho"], {})
        if ts and it.get("rid") == q["id"] and ts >= it.get("t", "9")[:19]:
            hechas[q["id"]] = ts
            pend.remove(q)
            log(f"  {q['nicho']} ya tiene la historia de su último reel ({ts}): no se repite")
    # "pausadas" (estado.json): cuentas que hoy no están abiertas en el Instagram del emulador
    # (21/11: hidroponía, desconectada por el baneo). Intentar entrar a una cuenta cerrada
    # trababa el emulador y tiraba las historias de las otras cuentas.
    # 20/11 (Tomix: "reintentemos después de 3, elimina esa regla"): ya no hay tope de intentos.
    # Se reintenta en cada corrida mientras el reel tenga menos de MAX_HORAS (el conteo de
    # fallas queda solo como registro).
    # --cada-cuenta (19/11, Tomix: "que todas las cuentas queden con historias ahora"): la
    # cuenta que no tiene una historia nuestra de las últimas 24 h sube su último reel.
    if "--cada-cuenta" in sys.argv:
        for n in CUENTAS:
            if any(p["nicho"] == n for p in pend):
                continue
            if historias_vivas(n):
                continue                      # Instagram ya muestra una historia viva
            ult = [p for p in pubs if p.get("nicho") == n and p.get("ig_media_id")]
            if ult:
                pend.append(max(ult, key=lambda p: str(p.get("ts", ""))))
    # --todas (19/11, Tomix: "subí el reel más reciente como historia en cada cuenta"):
    # el último reel de cada cuenta, tenga o no historia. --sin-publicar: solo arma la
    # historia de la primera cuenta y saca la captura del editor (prueba de la posición).
    if "--todas" in sys.argv or "--sin-publicar" in sys.argv:
        pend = []
        for n in CUENTAS:
            ult = [p for p in pubs if p.get("nicho") == n and p.get("ig_media_id")]
            if ult:
                pend.append(max(ult, key=lambda p: str(p.get("ts", ""))))
        if "--sin-publicar" in sys.argv:
            pend = pend[:1]
    # --solo=<nicho> (21/11, Tomix: "forzá la nube ya"): el último reel de esa cuenta,
    # tenga o no historia, sin pausas ni otras cuentas.
    solo = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--solo=")), "")
    if solo:
        ult = [p for p in pubs if p.get("nicho") == solo and p.get("ig_media_id")]
        pend = [max(ult, key=lambda p: str(p.get("ts", "")))] if ult else []
    log(f"pendientes: {len(pend)}")
    # 06/12: --api = respaldo en la nube. La historia de un reel que pasó 90 min sin salir por el
    # emulador (o que falló 2 veces) sale por la API oficial, sin depender de sesiones.
    if "--api" in sys.argv:
        ahora_ts = datetime.now(timezone.utc).timestamp()
        for q in pend:
            try:
                edad = ahora_ts - datetime.fromisoformat(str(q["ts"]).replace("Z", "+00:00")).timestamp()
            except ValueError:
                edad = 0
            if edad < 90 * 60 and fallas.get(q["id"], 0) < 2:
                continue
            try:
                mid = historia_api(q)
                hechas[q["id"]] = datetime.now(timezone.utc).isoformat()
                log(f"historia subida por la API (sin botón): {q['nicho']} {q['id']} -> {mid}")
            except Exception as e:  # noqa: BLE001
                log(f"no pude subir por la API {q['nicho']} {q['id']}: {str(e)[:200]}")
        ESTADO.write_text(json.dumps(est, ensure_ascii=False, indent=1), encoding="utf-8")
        return
    for p in pend:
        log("  ·", p["nicho"], p["id"], p["ts"])
    if probar or not pend:
        ESTADO.write_text(json.dumps(est, ensure_ascii=False, indent=1), encoding="utf-8")
        return 0

    import historia_emulador as he
    # 22/11: hidroponía siempre al final (si Meta le pide verificación, no tira a las demás).
    pend.sort(key=lambda q: q["nicho"] == "hidroponia")
    # Y la que falla se reintenta una vez al final de la misma corrida.
    pend = pend + [None] + list(pend)
    for p in pend:
        if p is None:
            log("segunda vuelta para las que fallaron")
            continue
        if p["id"] in hechas:
            continue
        n, rid = p["nicho"], p["id"]
        tmp = Path(tempfile.mkdtemp())
        asegurar_emulador()
        try:
            bajar_reel(p, tmp / "reel.mp4")
            video = ajustar_duracion(tmp / "reel.mp4", tmp / "reel_59.mp4")
            sck = "historia-" + n + "-" + rid.split("-", 2)[-1]
            texto = texto_boton(p, est)
            log(f"  botón: {texto}")
            try:
                antes = historias_vivas(n)
            except Exception as e2:  # noqa: BLE001
                # 21/11: la API de Meta no veía la cuenta de herbología. Se sube igual y se
                # da por hecha sin la prueba de la API (mejor eso que ninguna historia).
                log(f"  la API de Meta no ve la cuenta de {n} ({str(e2)[:60]}): subo sin verificar")
                antes = None
            if "--sin-publicar" in sys.argv:
                he.publicar(n, str(video), texto=texto, sck=sck, cuenta=CUENTAS[n][0], y=Y_STICKER,
                            sin_publicar=True)
                continue
            est.setdefault("intentos", {})[n] = {
                "rid": rid, "t": (datetime.now(timezone.utc) - timedelta(minutes=2)).strftime("%Y-%m-%dT%H:%M:%S")}
            # 22/11 (causa encontrada): en la copia, Instagram arranca en hidroponía, y esa sesión
            # tiene la verificación en dos pasos de Meta (ChallengeActivity) que tapa todo y tira
            # el emulador. Se cambia de cuenta SIN internet (Instagram no puede pedir la
            # verificación), y recién con la cuenta buscada activa se vuelve a conectar.
            if "--sin-red" in sys.argv or os.environ.get("CAMBIO_SIN_RED") == "1":
                he.adb("shell", "cmd", "connectivity", "airplane-mode", "enable")
                time.sleep(4)
                log(f"  sin internet: cambio a {CUENTAS[n][0]}")
                he.cambiar_cuenta(CUENTAS[n][0])
                he.adb("shell", "am", "force-stop", "com.instagram.android")
                he.adb("shell", "cmd", "connectivity", "airplane-mode", "disable")
                time.sleep(20)
                log("  internet de nuevo")
            he.publicar(n, str(video), texto=texto, sck=sck, cuenta=CUENTAS[n][0], y=Y_STICKER)
            # Hecha recién cuando Instagram la muestra (hasta 10 min; el emulador sigue prendido)
            for _ in range(40 if antes is not None else 0):
                time.sleep(15)
                if historias_vivas(n) - antes:
                    break
            else:
                if antes is not None:
                    raise RuntimeError("Instagram no muestra la historia nueva después de 10 min")
                time.sleep(120)       # que termine de subir antes de seguir
            hechas[rid] = datetime.now(timezone.utc).isoformat()
            # 21/11 (Tomix: "que recuerde el celular"): si subió al menos una, al terminar se
            # guarda el emulador tal como quedó (sesiones al día) y la próxima arranca de acá.
            Path("guardar_avd").write_text("1")
            log(f"historia subida y vista en Instagram: {n} {rid}")
        except (Exception, SystemExit) as e:   # noqa: BLE001
            fallas[rid] = fallas.get(rid, 0) + 1
            log(f"falló {n} {rid} (intento {fallas[rid]}): {str(e)[:200]}")
            if "verificación de Meta" in str(e):
                # No se insiste (cada intento la empeora) ni se reinicia el emulador: 6 h de
                # pausa para esa cuenta y se corta la corrida. Se destraba con "Sesión en vivo".
                est.setdefault("pausa_hasta", {})[n] = (datetime.now(timezone.utc) + timedelta(hours=6)).isoformat()
                log(f"Instagram pide verificar la identidad en {n}: corrida cortada, 6 h en pausa")
                break
            # 21/11: Instagram pidió un código por mail a herbología (control de seguridad por
            # entrar desde GitHub). Insistir puede terminar en cuenta restringida (le pasó a
            # terrarios): esa cuenta queda en pausa hasta que Tomix la valide en el emulador.
            try:
                if "código" in str(e) or he.buscar(he.DESAFIO):
                    # 01/12 (Tomix: "el bot tiene que seguir reintentando"): sin pausa de 6 h;
                    # la próxima corrida (15 min) vuelve a probar y, si ya aprobó, sube.
                    log(f"Instagram pidió aprobar el ingreso en {n} y todavía no se aprobó: reintenta en la próxima corrida")
            except Exception:  # noqa: BLE001
                pass
            # 25/11 (Tomix: a terrarios le saltaba "¿Fuiste tú?" cada 15 min): si no logra
            # cambiar a la cuenta 3 veces, esa cuenta queda 6 h en pausa (le falta la sesión:
            # se destraba con "Sesión en vivo").
            if "no cambió de cuenta" in str(e) and fallas[rid] >= 3:
                est.setdefault("pausa_hasta", {})[n] = (datetime.now(timezone.utc) + timedelta(hours=6)).isoformat()
                log(f"no puede entrar a {CUENTAS[n][0]} ({fallas[rid]} intentos): 6 h en pausa")
            with open(ROOT / f"falla_{rid}.png", "wb") as f:
                subprocess.run([he.ADB, "-s", he.SERIAL, "exec-out", "screencap", "-p"], stdout=f)
            he.adb("shell", "input", "keyevent", "4")
            he.tocar_texto(r"^(Discard|Descartar)$", 3)
        ESTADO.write_text(json.dumps(est, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
