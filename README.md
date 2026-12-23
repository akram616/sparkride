# SparkRide – Gestion et analyse des courses VTC avec Apache Spark

Projet du module **Processus décisionnel BigData** (EMSI, Pr. BENHADDI Meriem, 2026/2027).

## Structure

| Fichier | Rôle |
| --- | --- |
| `generer_donnees.py` | Génère les 6 tables en CSV dans `data/brut/` (Casablanca, année 2025) |
| `commun.py` | Session Spark, schémas `StructType`, chemins, `lire_base()` |
| `simulateur.py` | Flux temps réel : un fichier JSON de demandes par minute simulée dans `data/flux/` |
| `00_creation_base.ipynb` | Étape 3 : CSV → DataFrames typés → base Parquet dans `data/base/` |
| `01_rdd.ipynb` | Lot 1 (F1–F4) : parsing RDD, statistiques, top 10, RDD vs DataFrame |
| `02_dataframes.ipynb` | Lot 2 (F5–F8) : nettoyage, colonnes dérivées, jointures → `data/propre/` |
| `03_spark_sql.ipynb` | Lot 3 (F9–F12) : KPIs (mois, jour, heure, zone), heures de pointe, classement `RANK`, clients inactifs |
| `04_streaming.ipynb` | Lot 4 (F13–F16) : Structured Streaming, fenêtres glissantes, alertes de saturation |
| `05_mllib.ipynb` | Lot 5 (F17–F20) : prix, durée, annulation, segmentation K-means |
| `06_graphes.ipynb` | Lot 6 (F21–F22) : graphe des zones, degrés, PageRank (modèle GraphX) |

Exécuter les notebooks **dans l'ordre** (00 à 06) : chacun utilise les données du précédent.

## Lancement

1. Prérequis : Python 3.10+, Java 17, PySpark, pandas, numpy (`pip install -r requirements.txt`).
2. Ouvrir Jupyter dans ce dossier et exécuter les notebooks dans l'ordre (≈ 10 min au total).

**Windows** : si l'écriture Parquet échoue (`HADOOP_HOME is unset` ou `NativeIO$Windows.access0`),
placer `winutils.exe` et `hadoop.dll` (version Hadoop de votre Spark) dans `C:\hadoop\bin`,
définir `HADOOP_HOME=C:\hadoop`, ajouter `%HADOOP_HOME%\bin` au `PATH`, puis redémarrer Jupyter.

## Données

| Table | Lignes (≈) | Remarque |
| --- | --- | --- |
| zones | 30 | quartiers de Casablanca, `type_zone` : affaires, résidentiel, populaire, transport, loisirs, commercial |
| chauffeurs | 800 | `type_vehicule` : Eco, Confort, Van |
| clients | 50 000 | `segment` : occasionnel, regulier, professionnel |
| courses | 2 000 000 | partitionnée par `annee` / `mois` ; `statut` : terminee, annulee_client, annulee_chauffeur |
| paiements | 1 790 000 | une ligne par course terminée ; `mode` : especes, carte, portefeuille |
| evaluations | 1 250 000 | `note_chauffeur` = note reçue par le chauffeur, `note_client` = note reçue par le client |

Courses annulées : `date_debut`, `date_fin` et `prix_mad` sont vides ; `distance_km` est la distance prévue.

**Erreurs volontaires** (≈ 1 %, à traiter aux lots 1 et 2) : doublons exacts, prix ≤ 0 sur des courses
terminées, `date_fin` avant `date_debut`, valeurs manquantes (`zone_arrivee`, `client_id`, `distance_km`),
distances aberrantes (> 300 km) et lignes corrompues en fin de `courses.csv`
(ces dernières sont écartées dès l'étape 3 par le mode `DROPMALFORMED`).

Les données sont reproductibles : `python generer_donnees.py --courses 2000000 --graine 42`.

## Reproductibilité

- Versions fixées dans `requirements.txt` (PySpark 4.3.0).
- Lot 5 : l'échantillon est choisi par hachage de `course_id` et les données sont triées avec un partitionnement fixe ;
  les métriques sont donc les mêmes sur 2 ou 4 cœurs (K-means : à quelques clients près).
- Test rapide : remplacer `2000000` par `200000` dans le notebook 00 ; les alertes du lot 4 fonctionnent aussi.
