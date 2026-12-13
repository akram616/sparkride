"""
SparkRide - Simulateur d'événements temps réel (lot 4).

Chaque minute simulée écrit un fichier JSON (une demande de course par ligne)
dans le dossier surveillé par Spark Structured Streaming.
Deux pics sont simulés pour déclencher des alertes :
  - Morocco Mall, minutes 20 à 34 : sortie d'un concert (demande x10)
  - Gare Casa-Voyageurs, minutes 40 à 49 : arrivée d'un train (demande x8)

Usage : python simulateur.py [--minutes 60] [--pause 1] [--debit 7]
"""
import argparse
import json
import os
import time
from datetime import datetime, timedelta

import numpy as np

from generer_donnees import TARIFS, ZONES

DOSSIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "flux")
PICS = {30: (20, 34, 10.0), 27: (40, 49, 8.0)}   # zone_id: (minute début, minute fin, facteur)


def simuler(dossier=DOSSIER, minutes=60, debut="2026-01-15 17:00:00", pause=1.0, debit=7.0, graine=7):
    """debit = nombre moyen de demandes par minute pour toute la ville, hors pics."""
    rng = np.random.default_rng(graine)
    os.makedirs(dossier, exist_ok=True)
    pop = np.array([z[4] for z in ZONES], dtype=float)
    part = pop / pop.sum()
    t0 = datetime.fromisoformat(debut)
    course_id = 1
    for m in range(minutes):
        lignes = []
        for i, zone_id in enumerate(range(1, len(ZONES) + 1)):
            facteur = 1.0
            if zone_id in PICS and PICS[zone_id][0] <= m <= PICS[zone_id][1]:
                facteur = PICS[zone_id][2]
            for _ in range(rng.poisson(debit * part[i] * facteur)):
                veh = rng.choice(["Eco", "Confort", "Van"], p=[.75, .18, .07])
                dist = round(float(rng.lognormal(np.log(6), 0.5)), 2)
                base, km, mn, mini = TARIFS[veh]
                prix = round(max(mini, (base + km * dist + mn * dist / 17 * 60) * (1.2 if facteur > 1 else 1.0)), 2)
                p_annul = 0.25 if facteur > 1 else 0.12   # plus d'annulations quand la zone est saturée
                lignes.append({
                    "course_id": course_id,
                    "ts": (t0 + timedelta(minutes=m, seconds=int(rng.integers(0, 60)))).strftime("%Y-%m-%d %H:%M:%S"),
                    "zone_depart": zone_id,
                    "type_vehicule": str(veh),
                    "distance_km": dist,
                    "prix_estime": prix,
                    "statut": "annulee" if rng.random() < p_annul else "terminee",
                })
                course_id += 1
        tmp = os.path.join(dossier, f".tmp_{m:03d}.json")   # Spark ignore les fichiers commençant par '.'
        with open(tmp, "w", encoding="utf-8") as f:
            f.write("\n".join(json.dumps(l) for l in lignes) + "\n")
        os.replace(tmp, os.path.join(dossier, f"minute_{m:03d}.json"))   # écriture atomique
        time.sleep(pause)
    return course_id - 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Simulateur de demandes de course SparkRide")
    ap.add_argument("--minutes", type=int, default=60, help="minutes simulées (1 fichier par minute)")
    ap.add_argument("--pause", type=float, default=1.0, help="secondes réelles entre deux fichiers")
    ap.add_argument("--debit", type=float, default=7.0, help="demandes par minute pour la ville")
    a = ap.parse_args()
    n = simuler(minutes=a.minutes, pause=a.pause, debit=a.debit)
    print(f"{n} demandes écrites dans {DOSSIER}")
