"""
Serveur de secours SANS FastAPI (bibliothèque standard uniquement) : mêmes routes que api/main.py.
Utile si l'installation de FastAPI échoue le jour de la démo :
    python tests/serveur_sans_fastapi.py      puis http://127.0.0.1:8000
"""
import json, os, sys
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs
RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
from src.service import Service, nettoyer

S = Service()
WEB = RACINE / "web"


class H(SimpleHTTPRequestHandler):
    def _json(self, obj, code=200):
        b = json.dumps(nettoyer(obj), ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        routes = {"/api/etat": lambda: S.etat(), "/api/config": lambda: {"google_maps_browser_key": os.getenv("GOOGLE_MAPS_BROWSER_KEY", "")},
                  "/api/zones": lambda: S.zones(q.get("date")), "/api/lieux": lambda: S.lieux(q.get("q")),
                  "/api/charge": lambda: S.charge(q.get("date"), q.get("creneau", "18:00"), q.get("jour")),
                  "/api/scenarios": lambda: S.scenarios(),
                  "/api/annonces": lambda: S.annonces(q.get("zone"), q.get("type_logement"), int(q.get("limite", 20))),
                  "/api/zones/polygones": lambda: S.zones_polygones()}
        if u.path in routes:
            return self._json(routes[u.path]())
        if u.path == "/":
            self.path = "/index.html"
        elif u.path.startswith("/static/"):
            self.path = u.path[len("/static"):]
        return super().do_GET()

    def do_POST(self):
        corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or "{}")
        u = urlparse(self.path).path
        try:
            if u == "/api/visiteur/logements":
                r = S.visiteur_logements(corps.get("destination", "stade_tanger"), corps.get("date"), corps.get("heure_arrivee", "18:30"),
                                         corps.get("budget_nuit", 600), corps.get("poids"), corps.get("personnes", 1), corps.get("nuits", 1))
            elif u == "/api/visiteur/transport":
                r = S.visiteur_transport(corps["origine"], corps.get("destination", "stade_tanger"), corps.get("date"),
                                         corps.get("heure_arrivee", "18:30"), corps.get("budget_transport", 50),
                                         corps.get("voiture", False), corps.get("personnes", 1))
            elif u == "/api/habitant/creneaux":
                r = S.habitant_creneaux(corps["origine"], corps["destination"], corps.get("date"), corps.get("fenetre_debut", "07:00"),
                                        corps.get("fenetre_fin", "09:00"), corps.get("heure_souhaitee"), corps.get("mode", "voiture"),
                                        corps.get("scenario"))
            else:
                return self._json({"detail": "route inconnue"}, 404)
            return self._json(r)
        except (ValueError, KeyError) as e:
            return self._json({"detail": str(e)}, 400)

    def translate_path(self, path):
        return str(WEB / path.lstrip("/").split("?")[0])


if __name__ == "__main__":
    port = int(os.getenv("PORT", 8000))
    print(f"DataMobil-2030 sur http://127.0.0.1:{port}")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
