import gzip
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

import pandas as pd

url = (
    "https://velib-metropole-opendata.smovengo.cloud"
    "/opendata/Velib_Metropole/station_status.json"
)

# Télécharger le flux Smovengo.
try:
    with urlopen(url, timeout=30) as reponse:
        contenu = reponse.read()
except HTTPError as erreur:
    if erreur.code == 403:
        raise SystemExit("Smovengo a refusé la requête (HTTP 403).")
    raise

# Décompresser la réponse si nécessaire.
if contenu.startswith(b"\x1f\x8b"):
    contenu = gzip.decompress(contenu)

# Créer le DataFrame à partir de la liste des stations.
donnees = json.loads(contenu)
stations = pd.DataFrame(donnees["data"]["stations"])

# Enregistrer un JSON lisible dans data\velib-snapshots.
dossier = Path(__file__).resolve().parent / "data" / "velib-snapshots"
dossier.mkdir(parents=True, exist_ok=True)

horodatage = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H-%M-%S_%fZ")
fichier = dossier / f"station_status_{horodatage}.json"
fichier.write_text(
    json.dumps(donnees, indent=2, ensure_ascii=False) + "\n",
    encoding="utf-8",
)

print(f"Nombre de stations renvoyées : {stations.shape[0]}")
print(stations.head(5).to_string(index=False))
print(f"Fichier enregistré : {fichier}")