"""
SparkRide - Générateur de données VTC (Casablanca, année 2025).

Produit 6 fichiers CSV dans data/brut/ :
zones, chauffeurs, clients, courses, paiements, evaluations.

Les données sont fictives mais réalistes (heures de pointe, week-ends,
prix en MAD, annulations) et contiennent volontairement ~1 % d'erreurs
(doublons, prix invalides, dates incohérentes, valeurs manquantes,
lignes corrompues) pour les étapes de nettoyage (lots 1 et 2).

Usage : python generer_donnees.py [--courses 2000000] [--graine 42]
"""
import argparse
import os
import time

import numpy as np
import pandas as pd

DOSSIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "brut")

# (nom, type_zone, latitude, longitude, popularité)
ZONES = [
    ("Maarif", "affaires", 33.5850, -7.6320, 10),
    ("Gauthier", "affaires", 33.5930, -7.6290, 8),
    ("Centre-ville", "affaires", 33.5960, -7.6170, 9),
    ("Casa Finance City", "affaires", 33.5560, -7.6640, 6),
    ("Sidi Maarouf", "affaires", 33.5320, -7.6480, 7),
    ("Anfa", "residentiel", 33.5900, -7.6580, 6),
    ("Ain Diab", "loisirs", 33.5930, -7.6870, 7),
    ("Bourgogne", "residentiel", 33.6000, -7.6400, 6),
    ("Racine", "residentiel", 33.5890, -7.6420, 5),
    ("Californie", "residentiel", 33.5440, -7.6290, 4),
    ("Oulfa", "populaire", 33.5520, -7.6870, 6),
    ("Hay Hassani", "populaire", 33.5660, -7.6800, 7),
    ("Lissasfa", "populaire", 33.5370, -7.6750, 4),
    ("Derb Ghallef", "commercial", 33.5770, -7.6280, 6),
    ("Ain Chock", "populaire", 33.5390, -7.6020, 5),
    ("Sidi Othmane", "populaire", 33.5590, -7.5650, 5),
    ("Hay Mohammadi", "populaire", 33.5900, -7.5750, 6),
    ("Ain Sebaa", "populaire", 33.6040, -7.5440, 5),
    ("Roches Noires", "residentiel", 33.6030, -7.5900, 4),
    ("Belvedere", "residentiel", 33.5970, -7.5950, 4),
    ("Sidi Bernoussi", "populaire", 33.6140, -7.5070, 5),
    ("Sidi Moumen", "populaire", 33.5800, -7.5250, 5),
    ("Habous", "commercial", 33.5770, -7.6030, 4),
    ("Mers Sultan", "residentiel", 33.5850, -7.6100, 5),
    ("Derb Sultan", "populaire", 33.5770, -7.5950, 5),
    ("Bouskoura", "residentiel", 33.4500, -7.6500, 3),
    ("Gare Casa-Voyageurs", "transport", 33.5900, -7.5910, 8),
    ("Gare Casa-Port", "transport", 33.6000, -7.6120, 6),
    ("Aeroport Mohammed V", "transport", 33.3670, -7.5900, 7),
    ("Morocco Mall", "loisirs", 33.5760, -7.7070, 7),
]

PRENOMS = ["Mohamed", "Youssef", "Hamza", "Omar", "Ayoub", "Mehdi", "Anas", "Khalid",
           "Rachid", "Said", "Hicham", "Karim", "Amine", "Soufiane", "Ilyas", "Zakaria",
           "Fatima", "Khadija", "Salma", "Imane", "Sara", "Nadia", "Hajar", "Meryem"]
NOMS = ["Alaoui", "Benali", "El Idrissi", "Bennani", "Tazi", "Chraibi", "Fassi", "Berrada",
        "El Amrani", "Ouazzani", "Lahlou", "Naciri", "Belhaj", "Kettani", "Sefrioui",
        "Bouzid", "El Khatib", "Zniber", "Mansouri", "Rami"]

VEHICULES = np.array(["Eco", "Confort", "Van"])
TARIFS = {  # (prise en charge, MAD/km, MAD/min, minimum)
    "Eco": (7.5, 2.2, 0.45, 15.0),
    "Confort": (10.0, 3.1, 0.60, 22.0),
    "Van": (14.0, 3.8, 0.75, 30.0),
}

# Poids des heures de demande (0..23), semaine et week-end
HEURES_SEMAINE = np.array([1.2, .7, .4, .3, .3, .6, 2.0, 5.5, 8.0, 6.0, 4.5, 4.5,
                           5.5, 5.5, 4.5, 4.5, 5.5, 7.0, 8.5, 8.0, 6.5, 5.0, 3.5, 2.2])
HEURES_WEEKEND = np.array([3.5, 3.0, 2.2, 1.2, .6, .5, .8, 1.5, 2.5, 3.5, 4.5, 5.0,
                           5.5, 5.5, 5.0, 5.0, 5.5, 6.0, 6.5, 7.0, 7.0, 6.5, 6.0, 4.8])


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))


def noms_aleatoires(rng, n):
    return [f"{p} {nm}" for p, nm in zip(rng.choice(PRENOMS, n), rng.choice(NOMS, n))]


def dates_aleatoires(rng, n, debut, fin):
    secondes = rng.integers(0, int((fin - debut).total_seconds()), n)
    return debut + pd.to_timedelta(secondes, unit="s")


def generer(nb_courses, graine):
    rng = np.random.default_rng(graine)
    os.makedirs(DOSSIER, exist_ok=True)
    t0 = time.time()

    # ---------------- zones ----------------
    zones = pd.DataFrame(ZONES, columns=["nom", "type_zone", "latitude", "longitude", "popularite"])
    zones.insert(0, "zone_id", np.arange(1, len(zones) + 1))
    nz = len(zones)

    # ---------------- chauffeurs ----------------
    nb_ch = max(100, nb_courses // 2500)
    chauffeurs = pd.DataFrame({
        "chauffeur_id": np.arange(1, nb_ch + 1),
        "nom": noms_aleatoires(rng, nb_ch),
        "date_inscription": dates_aleatoires(rng, nb_ch, pd.Timestamp("2019-01-01"), pd.Timestamp("2024-12-31")).date,
        "type_vehicule": rng.choice(VEHICULES, nb_ch, p=[.70, .22, .08]),
        "zone_base": rng.choice(zones.zone_id, nb_ch, p=zones.popularite / zones.popularite.sum()),
    })
    qualite_ch = rng.normal(0, 1, nb_ch)          # qualité cachée -> notes
    activite_ch = rng.lognormal(0, 0.35, nb_ch)  # activité variable (temps plein / partiel)

    # ---------------- clients ----------------
    nb_cl = max(1000, nb_courses // 40)
    clients = pd.DataFrame({
        "client_id": np.arange(1, nb_cl + 1),
        "date_inscription": dates_aleatoires(rng, nb_cl, pd.Timestamp("2020-01-01"), pd.Timestamp("2025-11-30")).date,
        "segment": rng.choice(["occasionnel", "regulier", "professionnel"], nb_cl, p=[.55, .33, .12]),
        "zone_domicile": rng.choice(zones.zone_id, nb_cl, p=zones.popularite / zones.popularite.sum()),
    })
    freq_cl = {"occasionnel": 1.0, "regulier": 4.0, "professionnel": 6.0}
    poids_cl = clients.segment.map(freq_cl).to_numpy() * rng.gamma(2.0, 0.5, nb_cl)

    # ---------------- courses : date et heure ----------------
    n = nb_courses
    jours = pd.date_range("2025-01-01", "2025-12-31", freq="D")
    poids_jours = np.where(jours.dayofweek >= 4, 1.25, 1.0)          # ven, sam, dim plus chargés
    poids_jours *= np.where(jours.month.isin([7, 8]), 1.15, 1.0)    # été
    jour = rng.choice(len(jours), n, p=poids_jours / poids_jours.sum())
    weekend = jours.dayofweek.to_numpy()[jour] >= 5
    heure = np.where(
        weekend,
        rng.choice(24, n, p=HEURES_WEEKEND / HEURES_WEEKEND.sum()),
        rng.choice(24, n, p=HEURES_SEMAINE / HEURES_SEMAINE.sum()),
    )
    date_demande = (jours.to_numpy()[jour]
                    + heure.astype("timedelta64[h]")
                    + rng.integers(0, 3600, n).astype("timedelta64[s]"))
    pointe = (~weekend) & (np.isin(heure, [7, 8, 9, 17, 18, 19, 20]))
    nuit = (heure >= 22) | (heure < 6)

    # ---------------- client et zones ----------------
    client_id = rng.choice(clients.client_id.to_numpy(), n, p=poids_cl / poids_cl.sum())
    domicile = clients.zone_domicile.to_numpy()[client_id - 1]
    type_z = zones.type_zone.to_numpy()
    pop = zones.popularite.to_numpy().astype(float)
    lat, lon = zones.latitude.to_numpy(), zones.longitude.to_numpy()
    dist_zz = haversine_km(lat[:, None], lon[:, None], lat[None, :], lon[None, :])

    # départ : le domicile le matin, une zone attractive le reste du temps
    p_domicile = np.where(heure < 11, 0.6, 0.25)
    pop_soir = pop * np.where(np.isin(type_z, ["affaires", "transport"]), 1.6, 1.0)
    pop_nuit = pop * np.where(type_z == "loisirs", 2.5, 1.0)
    depart = np.empty(n, dtype=int)
    for masque, poids in [(nuit, pop_nuit), (~nuit, pop_soir)]:
        k = masque.sum()
        depart[masque] = rng.choice(nz, k, p=poids / poids.sum()) + 1
    au_domicile = rng.random(n) < p_domicile
    depart[au_domicile] = domicile[au_domicile]

    # arrivée : modèle gravitaire (zones populaires et proches favorisées)
    arrivee = np.empty(n, dtype=int)
    attract = np.where(type_z == "affaires", 1.5, 1.0) * pop
    for z in range(nz):
        idx = np.where(depart == z + 1)[0]
        if len(idx) == 0:
            continue
        p = attract * np.exp(-dist_zz[z] / 7.0)
        p[z] *= 0.35
        p[np.where(type_z == "transport")[0]] *= 1.3
        arrivee[idx] = rng.choice(nz, len(idx), p=p / p.sum()) + 1
    retour = (heure >= 17) & (rng.random(n) < 0.35)
    arrivee[retour] = domicile[retour]
    meme = arrivee == depart

    # ---------------- distance, chauffeur, véhicule ----------------
    distance = dist_zz[depart - 1, arrivee - 1] * 1.35 * rng.uniform(0.9, 1.25, n)
    distance = np.where(meme, rng.uniform(1.2, 4.5, n), distance)
    distance = np.round(np.maximum(distance, 0.8), 2)

    veh_demande = np.where(
        clients.segment.to_numpy()[client_id - 1] == "professionnel",
        rng.choice(VEHICULES, n, p=[.45, .45, .10]),
        rng.choice(VEHICULES, n, p=[.78, .15, .07]),
    )
    chauffeur_id = np.empty(n, dtype=int)
    for v in VEHICULES:
        cand = np.where(chauffeurs.type_vehicule.to_numpy() == v)[0]
        idx = np.where(veh_demande == v)[0]
        w = activite_ch[cand]
        chauffeur_id[idx] = cand[rng.choice(len(cand), len(idx), p=w / w.sum())] + 1

    # ---------------- statut ----------------
    seg = clients.segment.to_numpy()[client_id - 1]
    p_annul = (0.07 + 0.07 * pointe + 0.03 * nuit + 0.04 * (distance < 2.5)
               + 0.03 * (seg == "occasionnel") - 0.03 * (seg == "professionnel")
               + 0.05 * np.isin(depart, zones.zone_id[zones.type_zone == "populaire"].to_numpy()) * pointe)
    u = rng.random(n)
    statut = np.where(u < p_annul * 0.65, "annulee_client",
                      np.where(u < p_annul, "annulee_chauffeur", "terminee"))
    terminee = statut == "terminee"

    # ---------------- temps ----------------
    attente_min = rng.lognormal(np.log(4.5), 0.45, n) * np.where(pointe, 1.6, 1.0)
    vitesse = np.where(pointe, 17, np.where(nuit, 38, 26)) * rng.uniform(0.8, 1.2, n)  # km/h
    duree_min = distance / vitesse * 60 + rng.uniform(1, 4, n)
    date_debut = date_demande + (attente_min * 60).astype("timedelta64[s]")
    date_fin = date_debut + (duree_min * 60).astype("timedelta64[s]")

    # ---------------- prix ----------------
    tarif = np.array([TARIFS[v] for v in VEHICULES])
    iv = np.searchsorted(VEHICULES, veh_demande, sorter=np.argsort(VEHICULES))
    iv = np.argsort(VEHICULES)[iv]
    base, par_km, par_min, minimum = tarif[iv].T
    majoration = np.where(pointe, rng.choice([1.0, 1.2, 1.4, 1.6], n, p=[.4, .3, .2, .1]), 1.0)
    majoration = majoration * np.where(nuit, 1.15, 1.0)
    prix = (base + par_km * distance + par_min * duree_min) * majoration * rng.normal(1, 0.04, n)
    prix = np.round(np.maximum(prix, minimum), 2)

    courses = pd.DataFrame({
        "course_id": np.arange(1, n + 1),
        "client_id": client_id,
        "chauffeur_id": chauffeur_id,
        "zone_depart": depart,
        "zone_arrivee": arrivee,
        "date_demande": pd.to_datetime(date_demande),
        "date_debut": pd.to_datetime(date_debut).where(terminee),
        "date_fin": pd.to_datetime(date_fin).where(terminee),
        "distance_km": distance,
        "prix_mad": pd.Series(prix).where(terminee),
        "statut": statut,
    }).sort_values("date_demande", kind="stable").reset_index(drop=True)
    courses["course_id"] = np.arange(1, n + 1)

    # ---------------- paiements ----------------
    ok = courses[courses.statut == "terminee"]
    m = len(ok)
    seg_ok = clients.segment.to_numpy()[ok.client_id.to_numpy() - 1]
    mode = np.where(seg_ok == "professionnel",
                    rng.choice(["carte", "portefeuille", "especes"], m, p=[.65, .25, .10]),
                    rng.choice(["especes", "carte", "portefeuille"], m, p=[.58, .27, .15]))
    tip = np.where(rng.random(m) < np.where(mode == "especes", 0.10, 0.20),
                   rng.choice([5, 10, 15, 20], m, p=[.4, .35, .15, .1]), 0)
    paiements = pd.DataFrame({
        "paiement_id": np.arange(1, m + 1),
        "course_id": ok.course_id.to_numpy(),
        "mode": mode,
        "montant_mad": ok.prix_mad.to_numpy(),
        "pourboire_mad": tip.astype(float),
    })

    # ---------------- évaluations (~70 % des courses terminées) ----------------
    ev = ok[rng.random(m) < 0.70]
    k = len(ev)
    q = qualite_ch[ev.chauffeur_id.to_numpy() - 1]
    note_ch = np.clip(np.round(4.4 + 0.45 * q + rng.normal(0, 0.6, k)), 1, 5).astype(int)
    note_cl = np.clip(np.round(rng.normal(4.6, 0.6, k)), 1, 5).astype(int)
    evaluations = pd.DataFrame({
        "course_id": ev.course_id.to_numpy(),
        "note_chauffeur": note_ch,   # note reçue par le chauffeur (donnée par le client)
        "note_client": note_cl,      # note reçue par le client (donnée par le chauffeur)
    })

    # ---------------- erreurs volontaires (~1 %) ----------------
    courses = injecter_erreurs(courses, rng)

    # ---------------- écriture ----------------
    fmt = "%Y-%m-%d %H:%M:%S"
    for nom, df in [("zones", zones.drop(columns="popularite")), ("chauffeurs", chauffeurs),
                    ("clients", clients), ("paiements", paiements), ("evaluations", evaluations)]:
        df.to_csv(os.path.join(DOSSIER, f"{nom}.csv"), index=False)
    chemin = os.path.join(DOSSIER, "courses.csv")
    courses.to_csv(chemin, index=False, date_format=fmt)
    ajouter_lignes_corrompues(chemin, rng, n_lignes=max(20, n // 10000))

    print(f"Données générées dans {DOSSIER} en {time.time() - t0:.0f} s")
    for nom, df in [("zones", zones), ("chauffeurs", chauffeurs), ("clients", clients),
                    ("courses", courses), ("paiements", paiements), ("evaluations", evaluations)]:
        print(f"  {nom:<12} {len(df):>10,} lignes".replace(",", " "))


def injecter_erreurs(c, rng):
    n = len(c)
    c = c.copy()
    term = np.where(c.statut == "terminee")[0]
    # prix nul ou négatif sur des courses terminées
    i = rng.choice(term, int(n * 0.002), replace=False)
    c.loc[i, "prix_mad"] = rng.choice([0.0, -15.0, -40.0], len(i))
    # date_fin avant date_debut
    i = rng.choice(term, int(n * 0.002), replace=False)
    c.loc[i, "date_fin"] = c.loc[i, "date_debut"] - pd.to_timedelta(rng.integers(5, 60, len(i)), unit="m")
    # valeurs manquantes
    for col, taux in [("zone_arrivee", 0.0015), ("client_id", 0.001), ("distance_km", 0.001)]:
        i = rng.choice(n, int(n * taux), replace=False)
        c[col] = c[col].astype("object")
        c.loc[i, col] = None
    # distances aberrantes
    i = rng.choice(n, int(n * 0.0005), replace=False)
    c["distance_km"] = c["distance_km"].astype("object")
    c.loc[i, "distance_km"] = rng.uniform(300, 900, len(i)).round(2)
    # doublons exacts
    dup = c.iloc[rng.choice(n, int(n * 0.003), replace=False)]
    return pd.concat([c, dup]).sort_values("date_demande", kind="stable").reset_index(drop=True)


def ajouter_lignes_corrompues(chemin, rng, n_lignes):
    """Lignes illisibles (champs manquants, texte dans un nombre) ajoutées à la fin."""
    modeles = [
        "###LIGNE CORROMPUE###",
        "{id},{cl},{ch},12,7,2025-06-01 10:15:00",
        "{id},{cl},{ch},abc,7,2025-06-01 10:15:00,,,4.2,30.5,terminee",
        "{id},{cl},{ch},3,9,date_invalide,,,5.0,25.0,terminee",
    ]
    with open(chemin, "a", encoding="utf-8") as f:
        for _ in range(n_lignes):
            f.write(rng.choice(modeles).format(id=rng.integers(9_000_000, 9_999_999),
                                               cl=rng.integers(1, 1000), ch=rng.integers(1, 200)) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Génère les données VTC de SparkRide")
    ap.add_argument("--courses", type=int, default=2_000_000, help="nombre de courses (défaut 2 000 000)")
    ap.add_argument("--graine", type=int, default=42, help="graine aléatoire (reproductibilité)")
    args = ap.parse_args()
    generer(args.courses, args.graine)
