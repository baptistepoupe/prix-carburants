"""Serveur local du site « Prix des carburants ».

- Sert le site sur http://localhost:8000 (adresse sécurisée : la géolocalisation
  « Autour de moi » y fonctionne).
- Construit historique.json (prix moyens hebdomadaires, France et départements)
  à partir des archives annuelles officielles :
  https://donnees.roulez-eco.fr/opendata/annee/<année>  (environ 30 Mo par an)
  L'année en cours est re-téléchargée si elle date de plus de 20 heures.
"""
import datetime as dt
import functools
import http.server
import json
import os
import sys
import threading
import time
import urllib.request
import webbrowser
import zipfile
import xml.etree.ElementTree as ET

PORT = 8000
ROOT = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(ROOT, "donnees")
OUT = os.path.join(ROOT, "historique.json")
URL = "https://donnees.roulez-eco.fr/opendata/annee/{}"
FUELS = {"Gazole": "gazole", "SP95": "sp95", "E10": "e10", "SP98": "sp98", "E85": "e85", "GPLc": "gplc"}
MAX_AGE = 20 * 3600          # rafraîchir l'année en cours après 20 h
STALE_DAYS = 30              # un prix non mis à jour depuis 30 jours est ignoré
STATUS = {"etat": "en attente", "maj": None}


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def dep_of(cp):
    cp = (cp or "").strip().zfill(5)
    if cp.startswith("97"):
        return cp[:3]
    if cp.startswith("20"):
        return "2A" if cp[:3] in ("200", "201") else "2B"
    return cp[:2]


def archive(year):
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, f"PrixCarburants_annuel_{year}.zip")
    current = year == dt.date.today().year
    fresh = os.path.exists(path) and (not current or time.time() - os.path.getmtime(path) < MAX_AGE)
    if not fresh:
        log(f"Téléchargement de l'archive {year}…")
        tmp = path + ".part"
        req = urllib.request.Request(URL.format(year), headers={"User-Agent": "prix-carburants-local/1.0"})
        with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
        os.replace(tmp, path)
    return path


def read_changes(path, series):
    """Ajoute à series[(station, carburant)] = [(date, prix)] et renvoie {station: dep}."""
    deps = {}
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.lower().endswith(".xml"))
        with z.open(name) as f:
            for _, el in ET.iterparse(f, events=("end",)):
                if el.tag != "pdv":
                    continue
                sid = el.get("id")
                deps[sid] = dep_of(el.get("cp"))
                for p in el.iter("prix"):
                    k = FUELS.get(p.get("nom"))
                    v, maj = p.get("valeur"), p.get("maj")
                    if not (k and v and maj):
                        continue
                    v = float(v)
                    if v > 10:          # anciennes archives en millièmes d'euro
                        v /= 1000
                    if not 0.3 < v < 5:
                        continue
                    series.setdefault((sid, k), []).append((maj[:10], v))
                el.clear()
    return deps


def build():
    STATUS["etat"] = "téléchargement"
    year = dt.date.today().year
    series, deps = {}, {}
    for y in (year - 1, year):
        try:
            deps.update(read_changes(archive(y), series))
        except Exception as e:  # une année manquante ne bloque pas l'autre
            log(f"Archive {y} indisponible : {e}")
    if not series:
        raise RuntimeError("aucune donnée")
    STATUS["etat"] = "calcul"
    last = max(d for s in series.values() for d, _ in s)
    end = dt.date.fromisoformat(last)
    start = dt.date(year - 1, 1, 1)
    start += dt.timedelta(days=(7 - start.weekday()) % 7)      # premier lundi
    dates = []
    d = start
    while d < end:
        dates.append(d.isoformat())
        d += dt.timedelta(days=7)
    dates.append(end.isoformat())
    n = len(dates)
    acc = {}  # (zone, carburant) -> [sommes, comptes]
    for (sid, k), changes in series.items():
        changes.sort()
        dep = deps.get(sid, "??")
        i, cur, cur_d = 0, None, None
        for j, day in enumerate(dates):
            while i < len(changes) and changes[i][0] <= day:
                cur_d, cur = changes[i]
                i += 1
            if cur is None:
                continue
            if (dt.date.fromisoformat(day) - dt.date.fromisoformat(cur_d)).days > STALE_DAYS:
                continue
            for zone in ("FR", dep):
                a = acc.get((zone, k))
                if a is None:
                    a = acc[(zone, k)] = [[0.0] * n, [0] * n]
                a[0][j] += cur
                a[1][j] += 1
    out = {"maj": dt.datetime.now().isoformat(timespec="minutes"), "dates": dates, "zones": {}}
    for (zone, k), (s, c) in acc.items():
        out["zones"].setdefault(zone, {})[k] = [round(s[j] / c[j], 3) if c[j] >= 3 else None for j in range(n)]
    tmp = OUT + ".part"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    os.replace(tmp, OUT)
    STATUS.update(etat="prêt", maj=out["maj"])
    log(f"historique.json prêt : {n} semaines, {len(out['zones'])} zones.")


def updater():
    while True:
        try:
            if not os.path.exists(OUT) or time.time() - os.path.getmtime(OUT) > MAX_AGE:
                build()
            else:
                STATUS["etat"] = "prêt"
        except Exception as e:
            STATUS["etat"] = f"erreur : {e}"
            log("Erreur pendant la construction de l'historique :", e)
        time.sleep(3600)


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/etat.json"):
            body = json.dumps(STATUS).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    if "--build" in sys.argv:
        build()
        sys.exit()
    threading.Thread(target=updater, daemon=True).start()
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), functools.partial(Handler, directory=ROOT))
    url = f"http://localhost:{PORT}/"
    log(f"Site disponible sur {url}  (fermez cette fenêtre pour arrêter)")
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
