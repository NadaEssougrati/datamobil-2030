"""Comptes : inscription, connexion, trajets (base SQLite temporaire, sans lancer le moteur)."""
import os, tempfile
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")
for v in ("DATABASE_URL", "POSTGRES_URL", "VERCEL"): os.environ.pop(v, None)      # jamais la vraie base
from fastapi import FastAPI
from fastapi.testclient import TestClient
from api.auth import router, db

app = FastAPI(); app.include_router(router); client = TestClient(app)
CORPS = {"nom": "Nada", "email": "nada@test.ma", "mot_de_passe": "motdepasse1", "role": "habitant"}


def test_inscription_connexion_et_mot_de_passe_hache():
    r = client.post("/api/auth/inscription", json=CORPS); assert r.status_code == 200
    assert client.post("/api/auth/inscription", json=CORPS).status_code == 409
    assert client.post("/api/auth/connexion", json={"email": "nada@test.ma", "mot_de_passe": "faux"}).status_code == 401
    assert client.post("/api/auth/connexion", json={"email": "NADA@test.ma", "mot_de_passe": "motdepasse1"}).status_code == 200
    with db() as c:
        assert "motdepasse1" not in c.execute("SELECT mdp_hash FROM utilisateurs").fetchone()["mdp_hash"]


def test_routes_protegees_et_trajets_par_utilisateur():
    assert client.get("/api/moi").status_code == 401
    t1 = client.post("/api/auth/connexion", json={"email": "nada@test.ma", "mot_de_passe": "motdepasse1"}).json()["token"]
    t2 = client.post("/api/auth/inscription", json={**CORPS, "email": "autre@test.ma"}).json()["token"]
    h1, h2 = {"Authorization": "Bearer " + t1}, {"Authorization": "Bearer " + t2}
    assert client.post("/api/moi/trajets", headers=h1, json={"origine": "Bni Makada", "destination": "Aéroport", "heure": "18:30", "mode": "voiture"}).status_code == 200
    assert len(client.get("/api/moi/trajets", headers=h1).json()) == 1
    assert client.get("/api/moi/trajets", headers=h2).json() == []       # chaque compte ne voit que ses trajets
    assert client.get("/api/moi", headers={"Authorization": "Bearer faux.jeton"}).status_code == 401
