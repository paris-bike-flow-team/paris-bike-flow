from pathlib import Path

import pandas as pd

# Le préfixe r permet d’écrire le chemin Windows tel quel.
dossier = Path(r"C:\Users\roman\Documents\Python Projects\paris-bike-flow\tests\roman\data")

# Lire les observations et convertir les horodatages à l’heure de Paris.
day = pd.read_parquet(dossier / "hf-snapshots" / "2026-10-28.parquet")
day["time"] = pd.to_datetime(day["src_ts"], unit="s", utc=True).dt.tz_convert("Europe/Paris")

# Lire les stations en gardant les codes au format texte.
stations = pd.read_csv(
    dossier / "stations.csv",
    dtype={"station_code": str, "postal_code": str},
)

# Afficher le nombre d’observations et les cinq premières lignes
print(f"Observations Vélib’ : {len(day):,}")
print(day.head().to_string(index=False))

# Afficher le nombre de stations et les cinq premières lignes
print(f"\nStations : {len(stations):,}")
print(stations.head().to_string(index=False))