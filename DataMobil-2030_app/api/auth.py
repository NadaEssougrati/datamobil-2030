"""
Comptes utilisateurs DataMobil-2030 : SQLite en local (aucun serveur à installer), PostgreSQL si DATABASE_URL
est définie (obligatoire sur Vercel, où le disque est en lecture seule et non partagé entre instances).
Mots de passe hachés avec scrypt (jamais en clair), jeton signé HMAC-SHA256 valable 7 jours.
Les données du moteur (CSV, GeoJSON) ne passent PAS par cette base : elle ne contient que les comptes,
les trajets enregistrés par les habitants et les préférences des visiteurs.
"""
import base64, hashlib, hmac, json, os, re, secrets, sqlite3, time
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:      # facultatif en local : SQLite suffit
    psycopg = None

ROOT = Path(__file__).resolve().parents[1]
DUREE_JETON = 7 * 24 * 3600
ROLES = ("visiteur", "habitant")
MODES = ("voiture", "taxi", "bus", "grand_taxi", "car", "marche")
router = APIRouter(prefix="/api", tags=["comptes"])
_tentatives = {}    # limite de tentatives de connexion par e-mail (en mémoire)


def chemin_db():
    return Path(os.getenv("DB_PATH", ROOT / "data" / "users.db"))


def url_postgres():
    return os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URL")


def _non_configure(variable):
    print(f"[auth] variable d'environnement manquante sur Vercel : {variable}", flush=True)
    return HTTPException(503, "Les comptes sont momentanément indisponibles (configuration du serveur)")


def cle_secrete():
    if os.getenv("SECRET_KEY"):
        return os.environ["SECRET_KEY"].encode()
    if os.getenv("VERCEL"):
        raise _non_configure("SECRET_KEY")
    f = chemin_db().with_suffix(".secret")
    f.parent.mkdir(parents=True, exist_ok=True)
    if not f.exists():
        f.write_text(secrets.token_hex(32))
    return f.read_text().strip().encode()


SCHEMA = """
    CREATE TABLE IF NOT EXISTS utilisateurs (
        id {cle_auto}, nom TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
        mdp_hash TEXT NOT NULL, role TEXT NOT NULL CHECK (role IN ('visiteur','habitant')),
        cree_le {date} NOT NULL DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS trajets_habitant (
        id {cle_auto},
        id_utilisateur INTEGER NOT NULL REFERENCES utilisateurs(id) ON DELETE CASCADE,
        origine TEXT NOT NULL, destination TEXT NOT NULL, heure TEXT NOT NULL, mode TEXT NOT NULL,
        cree_le {date} NOT NULL DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS preferences_visiteur (
        id_utilisateur INTEGER PRIMARY KEY REFERENCES utilisateurs(id) ON DELETE CASCADE,
        budget_nuit {reel}, budget_trajet {reel}, ville_depart TEXT, personnes INTEGER, nuits INTEGER);
"""
ERREURS_UNICITE = (sqlite3.IntegrityError,) + ((psycopg.errors.UniqueViolation,) if psycopg else ())
_schema_pg_pret = False


class _Postgres:
    """Même usage que sqlite3 : `with db() as c: c.execute("... ?", (...))` ; valide puis ferme en sortie."""
    def __init__(self, url):
        # prepare_threshold=None : compatible avec les URL « pooled » (PgBouncer)
        self.c = psycopg.connect(url, row_factory=dict_row, prepare_threshold=None, connect_timeout=10)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return self.c.__exit__(*exc)

    def execute(self, sql, params=()):
        return self.c.execute(sql.replace("?", "%s"), params)


def _db_postgres(url):
    global _schema_pg_pret
    if psycopg is None:
        raise RuntimeError("DATABASE_URL est définie mais psycopg n'est pas installé (pip install -r requirements.txt)")
    if not _schema_pg_pret:
        with psycopg.connect(url, prepare_threshold=None, connect_timeout=10) as c:
            c.execute("SELECT pg_advisory_xact_lock(2030)")      # deux instances peuvent démarrer en même temps
            c.execute(SCHEMA.format(cle_auto="INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY",
                                    date="TIMESTAMPTZ", reel="DOUBLE PRECISION"))
        _schema_pg_pret = True
    return _Postgres(url)


def db():
    if url_postgres():
        return _db_postgres(url_postgres())
    if os.getenv("VERCEL"):
        raise _non_configure("DATABASE_URL")
    p = chemin_db(); p.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(p); c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    c.executescript(SCHEMA.format(cle_auto="INTEGER PRIMARY KEY AUTOINCREMENT", date="TEXT", reel="REAL"))
    return c


def hacher(mdp):
    sel = secrets.token_bytes(16)
    h = hashlib.scrypt(mdp.encode(), salt=sel, n=2 ** 14, r=8, p=1, dklen=32)
    return sel.hex() + "$" + h.hex()


def verifier(mdp, stocke):
    try:
        sel, h = stocke.split("$")
        calc = hashlib.scrypt(mdp.encode(), salt=bytes.fromhex(sel), n=2 ** 14, r=8, p=1, dklen=32)
        return hmac.compare_digest(calc.hex(), h)
    except Exception:
        return False


def _b64(b): return base64.urlsafe_b64encode(b).decode().rstrip("=")
def _unb64(s): return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def creer_jeton(uid):
    corps = _b64(json.dumps({"uid": uid, "exp": int(time.time()) + DUREE_JETON}).encode())
    return corps + "." + _b64(hmac.new(cle_secrete(), corps.encode(), hashlib.sha256).digest())


def lire_jeton(jeton):
    try:
        corps, sig = jeton.split(".")
        if not hmac.compare_digest(_b64(hmac.new(cle_secrete(), corps.encode(), hashlib.sha256).digest()), sig):
            return None
        d = json.loads(_unb64(corps))
        return d["uid"] if d["exp"] > time.time() else None
    except Exception:
        return None


def utilisateur_courant(authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Connexion requise")
    uid = lire_jeton(authorization[7:])
    if uid is None:
        raise HTTPException(401, "Session expirée, reconnectez-vous")
    with db() as c:
        u = c.execute("SELECT id, nom, email, role FROM utilisateurs WHERE id = ?", (uid,)).fetchone()
    if not u:
        raise HTTPException(401, "Compte introuvable")
    return dict(u)


class Inscription(BaseModel):
    nom: str = Field(min_length=2, max_length=60)
    email: str = Field(max_length=120)
    mot_de_passe: str = Field(min_length=8, max_length=100)
    role: str = "visiteur"


class Connexion(BaseModel):
    email: str
    mot_de_passe: str


class Profil(BaseModel):
    nom: Optional[str] = Field(None, min_length=2, max_length=60)
    role: Optional[str] = None


class Preferences(BaseModel):
    budget_nuit: Optional[float] = Field(None, ge=0, le=100000)
    budget_trajet: Optional[float] = Field(None, ge=0, le=100000)
    ville_depart: Optional[str] = Field(None, max_length=80)
    personnes: Optional[int] = Field(None, ge=1, le=50)
    nuits: Optional[int] = Field(None, ge=1, le=60)


class Trajet(BaseModel):
    origine: str = Field(min_length=1, max_length=80)
    destination: str = Field(min_length=1, max_length=80)
    heure: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    mode: str = "voiture"


def _email(e):
    e = e.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", e):
        raise HTTPException(400, "Adresse e-mail invalide")
    return e


def _reponse(u):
    return {"token": creer_jeton(u["id"]), "utilisateur": {"id": u["id"], "nom": u["nom"], "email": u["email"], "role": u["role"]}}


@router.post("/auth/inscription")
def inscription(d: Inscription):
    email = _email(d.email)
    if d.role not in ROLES:
        raise HTTPException(400, "Choisissez Visiteur ou Habitant")
    try:
        with db() as c:
            cur = c.execute("INSERT INTO utilisateurs (nom, email, mdp_hash, role) VALUES (?,?,?,?) RETURNING id",
                            (d.nom.strip(), email, hacher(d.mot_de_passe), d.role))
            u = {"id": cur.fetchone()["id"], "nom": d.nom.strip(), "email": email, "role": d.role}
    except ERREURS_UNICITE:
        raise HTTPException(409, "Cette adresse e-mail a déjà un compte")
    return _reponse(u)


@router.post("/auth/connexion")
def connexion(d: Connexion):
    email = d.email.strip().lower()
    essais = [t for t in _tentatives.get(email, []) if t > time.time() - 300]
    if len(essais) >= 5:
        raise HTTPException(429, "Trop d'essais, réessayez dans quelques minutes")
    with db() as c:
        u = c.execute("SELECT * FROM utilisateurs WHERE email = ?", (email,)).fetchone()
    if not u or not verifier(d.mot_de_passe, u["mdp_hash"]):
        _tentatives[email] = essais + [time.time()]
        raise HTTPException(401, "E-mail ou mot de passe incorrect")
    _tentatives.pop(email, None)
    return _reponse(dict(u))


@router.post("/auth/deconnexion")
def deconnexion():
    return {"ok": True}      # jeton sans état : le navigateur le supprime


@router.get("/moi")
def moi(u=Depends(utilisateur_courant)):
    with db() as c:
        p = c.execute("SELECT budget_nuit, budget_trajet, ville_depart, personnes, nuits FROM preferences_visiteur WHERE id_utilisateur = ?", (u["id"],)).fetchone()
    return {**u, "preferences": dict(p) if p else None}


@router.put("/moi")
def modifier_profil(d: Profil, u=Depends(utilisateur_courant)):
    if d.role is not None and d.role not in ROLES:
        raise HTTPException(400, "Rôle invalide")
    with db() as c:
        c.execute("UPDATE utilisateurs SET nom = COALESCE(?, nom), role = COALESCE(?, role) WHERE id = ?",
                  (d.nom.strip() if d.nom else None, d.role, u["id"]))
    return {"ok": True}


@router.put("/moi/preferences")
def modifier_preferences(d: Preferences, u=Depends(utilisateur_courant)):
    with db() as c:
        c.execute("""INSERT INTO preferences_visiteur (id_utilisateur, budget_nuit, budget_trajet, ville_depart, personnes, nuits)
                     VALUES (?,?,?,?,?,?) ON CONFLICT(id_utilisateur) DO UPDATE SET
                     budget_nuit = excluded.budget_nuit, budget_trajet = excluded.budget_trajet,
                     ville_depart = excluded.ville_depart, personnes = excluded.personnes, nuits = excluded.nuits""",
                  (u["id"], d.budget_nuit, d.budget_trajet, d.ville_depart, d.personnes, d.nuits))
    return {"ok": True}


@router.get("/moi/trajets")
def lister_trajets(u=Depends(utilisateur_courant)):
    with db() as c:
        return [dict(r) for r in c.execute("SELECT id, origine, destination, heure, mode FROM trajets_habitant WHERE id_utilisateur = ? ORDER BY id", (u["id"],))]


@router.post("/moi/trajets")
def ajouter_trajet(d: Trajet, u=Depends(utilisateur_courant)):
    if d.mode not in MODES:
        raise HTTPException(400, "Moyen de transport invalide")
    with db() as c:
        if c.execute("SELECT COUNT(*) AS n FROM trajets_habitant WHERE id_utilisateur = ?", (u["id"],)).fetchone()["n"] >= 20:
            raise HTTPException(400, "Maximum 20 trajets enregistrés")
        cur = c.execute("INSERT INTO trajets_habitant (id_utilisateur, origine, destination, heure, mode) VALUES (?,?,?,?,?) RETURNING id",
                        (u["id"], d.origine.strip(), d.destination.strip(), d.heure, d.mode))
        tid = cur.fetchone()["id"]
    return {"id": tid, **d.model_dump()}


@router.delete("/moi/trajets/{tid}")
def supprimer_trajet(tid: int, u=Depends(utilisateur_courant)):
    with db() as c:
        c.execute("DELETE FROM trajets_habitant WHERE id = ? AND id_utilisateur = ?", (tid, u["id"]))
    return {"ok": True}
