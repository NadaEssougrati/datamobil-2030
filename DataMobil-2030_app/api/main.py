"""
API FastAPI DataMobil-2030 (§8.2).
    uvicorn api.main:app --reload        puis ouvrir http://127.0.0.1:8000
Le navigateur ne parle qu'à cette API ; aucune clé Google payante n'est envoyée au navigateur
(seule la clé « Maps JavaScript » restreinte au domaine, si elle est définie).
"""
import os
from pathlib import Path
from typing import Optional, Dict, Union
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from dotenv import load_dotenv

from src.service import Service, nettoyer
from api.auth import router as auth_router

load_dotenv()
app = FastAPI(title="DataMobil-2030 API", version="1.0",
              description="Répartition des flux de logement et de transport — Coupe du monde 2030, région Tanger-Tétouan-Al Hoceïma")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(auth_router)
S = Service()
WEB = Path(__file__).resolve().parents[1] / "web"

Lieu = Union[str, Dict[str, float]]


class DemandeLogement(BaseModel):
    destination: str = "stade_tanger"
    date: Optional[str] = None
    heure_arrivee: str = "18:30"
    budget_nuit: float = 600
    poids: Optional[Dict[str, float]] = None
    personnes: int = 1
    nuits: int = 1


class DemandeTransport(BaseModel):
    origine: Lieu
    destination: str = "stade_tanger"
    date: Optional[str] = None
    heure_arrivee: str = "18:30"
    budget_transport: float = 50
    voiture: bool = False
    personnes: int = 1


class DemandeCreneaux(BaseModel):
    origine: Lieu
    destination: Lieu
    date: Optional[str] = None
    fenetre_debut: str = "07:00"
    fenetre_fin: str = "09:00"
    heure_souhaitee: Optional[str] = None
    mode: str = "voiture"
    scenario: Optional[str] = None


def ok(x):
    return nettoyer(x)


def protege(f, *a, **k):
    try:
        return ok(f(*a, **k))
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/etat")
def etat():
    return ok(S.etat())


@app.get("/api/config")
def config():
    """Clé Maps JavaScript (restreinte au domaine dans Google Cloud) ; vide => carte OpenStreetMap."""
    return {"google_maps_browser_key": os.getenv("GOOGLE_MAPS_BROWSER_KEY", "")}


@app.get("/api/zones")
def zones(date: Optional[str] = None):
    return ok(S.zones(date))


@app.get("/api/lieux")
def lieux(q: Optional[str] = Query(None, description="recherche approximative, ex. 'tanjer stad'")):
    return ok(S.lieux(q))


@app.post("/api/visiteur/logements")
def logements(d: DemandeLogement):
    return protege(S.visiteur_logements, d.destination, d.date, d.heure_arrivee, d.budget_nuit, d.poids, d.personnes, d.nuits, enregistrer=False)


@app.post("/api/visiteur/transport")
def transport(d: DemandeTransport):
    return protege(S.visiteur_transport, d.origine, d.destination, d.date, d.heure_arrivee, d.budget_transport, d.voiture, d.personnes)


@app.post("/api/habitant/creneaux")
def creneaux(d: DemandeCreneaux):
    return protege(S.habitant_creneaux, d.origine, d.destination, d.date, d.fenetre_debut, d.fenetre_fin,
                   d.heure_souhaitee, d.mode, d.scenario)


@app.get("/api/charge")
def charge(date: Optional[str] = None, creneau: str = "18:00", jour: Optional[str] = None):
    return ok(S.charge(date, creneau, jour))


@app.get("/api/annonces")
def annonces(zone: str, type_logement: Optional[str] = None, limite: int = Query(20, ge=1, le=100)):
    return ok(S.annonces(zone, type_logement, limite))


@app.get("/api/zones/polygones")
def zones_polygones():
    return ok(S.zones_polygones())


@app.get("/api/scenarios")
def scenarios():
    return ok(S.scenarios())


# ---------------------------------------------------------------- front-end
app.mount("/static", StaticFiles(directory=WEB), name="static")


@app.get("/")
def accueil():
    return FileResponse(WEB / "index.html")
