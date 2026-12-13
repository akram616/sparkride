"""SparkRide - éléments communs à tous les notebooks : chemins, session Spark, schémas."""
import os

from pyspark.sql import SparkSession
from pyspark.sql.types import (DateType, DoubleType, IntegerType, StringType,
                               StructField, StructType, TimestampType)

RACINE = os.path.dirname(os.path.abspath(__file__))
BRUT = os.path.join(RACINE, "data", "brut")      # CSV générés
BASE = os.path.join(RACINE, "data", "base")      # Parquet (étape 3)
PROPRE = os.path.join(RACINE, "data", "propre")  # Parquet nettoyé et enrichi (lot 2)
RESULTATS = os.path.join(RACINE, "data", "resultats")  # exports CSV (lots 3 à 6)
FLUX = os.path.join(RACINE, "data", "flux")      # fichiers du simulateur (lot 4)

TABLES = ["zones", "chauffeurs", "clients", "courses", "paiements", "evaluations"]


def get_spark(nom="SparkRide"):
    spark = (SparkSession.builder
             .appName(nom)
             .master("local[*]")
             .config("spark.hadoop.fs.defaultFS", "file:///")  # fichiers locaux, même si Hadoop/HDFS est installé
             .config("spark.sql.session.timeZone", "UTC")   # évite les décalages d'heure
             .config("spark.sql.shuffle.partitions", "8")
             .config("spark.driver.memory", "4g")
             .getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def champ(nom, type_, nullable=True):
    return StructField(nom, type_, nullable)


SCHEMAS = {
    "zones": StructType([
        champ("zone_id", IntegerType(), False),
        champ("nom", StringType()),
        champ("type_zone", StringType()),
        champ("latitude", DoubleType()),
        champ("longitude", DoubleType()),
    ]),
    "chauffeurs": StructType([
        champ("chauffeur_id", IntegerType(), False),
        champ("nom", StringType()),
        champ("date_inscription", DateType()),
        champ("type_vehicule", StringType()),
        champ("zone_base", IntegerType()),
    ]),
    "clients": StructType([
        champ("client_id", IntegerType(), False),
        champ("date_inscription", DateType()),
        champ("segment", StringType()),
        champ("zone_domicile", IntegerType()),
    ]),
    "courses": StructType([
        champ("course_id", IntegerType(), False),
        champ("client_id", IntegerType()),
        champ("chauffeur_id", IntegerType()),
        champ("zone_depart", IntegerType()),
        champ("zone_arrivee", IntegerType()),
        champ("date_demande", TimestampType()),
        champ("date_debut", TimestampType()),
        champ("date_fin", TimestampType()),
        champ("distance_km", DoubleType()),
        champ("prix_mad", DoubleType()),
        champ("statut", StringType()),
    ]),
    "paiements": StructType([
        champ("paiement_id", IntegerType(), False),
        champ("course_id", IntegerType()),
        champ("mode", StringType()),
        champ("montant_mad", DoubleType()),
        champ("pourboire_mad", DoubleType()),
    ]),
    "evaluations": StructType([
        champ("course_id", IntegerType(), False),
        champ("note_chauffeur", IntegerType()),
        champ("note_client", IntegerType()),
    ]),
}


def lire_base(spark, table):
    """Lit une table Parquet de la base et l'enregistre comme vue Spark SQL."""
    df = spark.read.parquet(os.path.join(BASE, table))
    df.createOrReplaceTempView(table)
    return df


def lire_propre(spark, nom="courses"):
    """Lit la table enrichie du lot 2 et l'enregistre comme vue Spark SQL."""
    df = spark.read.parquet(os.path.join(PROPRE, nom))
    df.createOrReplaceTempView(nom)
    return df


def exporter(df, nom):
    """Écrit un petit résultat en un seul fichier CSV dans data/resultats/<nom>/."""
    df.coalesce(1).write.mode("overwrite").option("header", True).csv(os.path.join(RESULTATS, nom))
