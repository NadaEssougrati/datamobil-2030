"""Paramètres du moteur DataMobil-2030 (toutes les hypothèses au même endroit)."""
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
DATA = RACINE / "data"

# Créneaux de 30 min de 6:00 à 23:30 (36 créneaux)
H_DEBUT, PAS_MIN, N_CRENEAUX = 6 * 60, 30, 36

# Coût généralisé C(e) = t + p / VOT + pénalité de correspondance
VOT = 1.0                 # valeur du temps (MAD par minute)
PENALITE_CORRESP = 5.0    # minutes ajoutées à chaque montée dans un véhicule

# BPR : t = t0 * (1 + ALPHA * (v/c)^BETA)
BPR_ALPHA, BPR_BETA = 0.15, 4

# Classes de charge (cahier des charges §7.1)
SEUIL_MOYEN, SEUIL_CHARGE = 1.2, 1.5       # indice Ic route
OCC_MOYEN, OCC_CHARGE = 0.7, 0.9           # taux d'occupation bus/car/train

# Marche
VITESSE_MARCHE_KMH = 4.5
DETOUR_MARCHE = 1.25
DIST_MAX_MARCHE_KM = 1.5    # correspondances à pied créées automatiquement

# Taxi / voiture
ATTENTE_TAXI_MIN = 4
PARKING_MIN = 5             # se garer et finir à pied
PARKING_STADE_MIN, PARKING_STADE_MAD = 15, 20   # jours de match (hypothèse)
OCCUPATION_VOITURE, OCCUPATION_TAXI = 2.5, 3.0  # personnes par véhicule

# Trafic de fond (jour normal) : v/c à l'heure de pointe selon le type d'axe
VC_POINTE = {"urbain": 1.15, "stade": 0.9, "interurbain": 0.7, "autoroute": 0.6}
OCC_FOND_POINTE = 0.65      # occupation des bus aux heures de pointe

# Simulation jour de match (§7.8)
ARRIVEE_CENTRE_MIN = -75    # arrivées centrées à H - 1 h 15
ARRIVEE_ECART_MIN = 40
ARRIVEE_FENETRE_MIN = 180   # arrivées sur les 3 h avant le coup d'envoi
SORTIE_DEBUT_MIN = 110      # fin du match ≈ H + 1 h 50
SORTIE_DUREE_MIN = 60
PART_HEBERGEMENT = 0.6      # origine des spectateurs : 60 % selon l'hébergement, 40 % selon la population
PART_ENTREES = {"aeroport_tanger": 0.03, "port_tanger_med": 0.04, "gare_tanger_ville": 0.05}
PART_FLUX_VOITURE_POINTE = 0.6   # expérience anti-surcharge : part des voyageurs en voiture présents sur l'heure de pointe (hypothèse)
N_PAQUETS = 10              # affectation incrémentale par paquets de 10 %

# Score logement (§7.6)
POIDS_LOGEMENT = {"prix": 0.3, "temps": 0.5, "tension": 0.2}
OCCUPATION_NORMALE = 0.3    # tension de base un jour normal

# Meilleur horaire : h** = argmin t(h) + LAMBDA * |h - h*|
LAMBDA = 0.3            # visiteur : gêne d'arriver en avance (par minute)
LAMBDA_HABITANT = 0.1   # habitant : gêne de partir plus tôt ou plus tard que souhaité

# ACO (§7.3)
ACO = dict(fourmis=50, alpha=1.0, beta=2.0, rho=0.1, Q=100.0, iterations=100)

MODES_TC = ["bus", "car", "train", "navette", "grand_taxi", "ferry"]
MODES_AFFICHES = ["bus", "navette", "car", "train", "grand_taxi", "taxi", "voiture", "marche"]
NOMS_MODES = {"bus": "Bus urbain", "navette": "Navette match", "car": "Car interurbain",
              "train": "Train ONCF", "grand_taxi": "Grand taxi", "taxi": "Petit taxi",
              "voiture": "Voiture", "marche": "Marche", "ferry": "Ferry", "optimal": "Itinéraire optimal"}


def creneau_vers_heure(k: int) -> str:
    m = H_DEBUT + k * PAS_MIN
    return f"{m // 60:02d}:{m % 60:02d}"


def heure_vers_minutes(h: str) -> int:
    hh, mm = h.split(":")[:2]
    return int(hh) * 60 + int(mm)


def minutes_vers_creneau(m: float) -> int:
    k = int((m - H_DEBUT) // PAS_MIN)
    return max(0, min(N_CRENEAUX - 1, k))


def minutes_vers_heure(m: float) -> str:
    m = int(round(m)) % (24 * 60)
    return f"{m // 60:02d}:{m % 60:02d}"
