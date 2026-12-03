"""Tempi.py - Putignano Utile
Scarica dal database (Firebase) i tempi di permanenza registrati dal sito
e li scrive in Tempi.csv, una riga per ogni sessione di un dispositivo.

Colonne: Data;Ora;Inizio;Emergenze;Farmacie;...;Notizie;Impostazioni;Codice;Dispositivo
I tempi sono in secondi.

Uso:  python Tempi.py            (crea/aggiorna Tempi.csv nella cartella dello script)
      python Tempi.py --out C:\\Temp\\Tempi.csv
"""
import argparse
import csv
import json
import sys
import urllib.request
from pathlib import Path

BASE_URL = "https://imt-menu-default-rtdb.europe-west1.firebasedatabase.app/putignano-utile"
CARTELLA = Path(__file__).resolve().parent

# colonne di riserva, usate solo se il sito non ha ancora scritto "tempi_colonne"
COLONNE_DEFAULT = ["Inizio", "Emergenze", "Farmacie", "Ambulanze", "Veterinari", "Meteo", "Carnevale",
                   "Palestra", "Supermercati", "Carburanti", "Servizi", "Che butto?", "Rosticcerie",
                   "Decessi", "Notizie", "Impostazioni"]


def leggi(percorso):
    with urllib.request.urlopen(f"{BASE_URL}/{percorso}.json", timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    ap = argparse.ArgumentParser(description="Scarica i tempi di Putignano Utile in Tempi.csv")
    ap.add_argument("--out", default=str(CARTELLA / "Tempi.csv"), help="file CSV da creare")
    ap.add_argument("--sep", default=";", help="separatore delle colonne (predefinito ;)")
    a = ap.parse_args()

    try:
        tempi = leggi("tempi") or {}
        colonne = leggi("tempi_colonne") or COLONNE_DEFAULT
    except Exception as e:
        print(f"ERRORE: impossibile leggere i dati dal database: {e}")
        sys.exit(1)

    # eventuali videate presenti nei dati ma non in elenco (es. servizi rinominati o tolti) vanno in fondo
    extra = []
    for s in tempi.values():
        for k in (s.get("durate") or {}):
            if k not in colonne and k not in extra:
                extra.append(k)
    colonne = list(colonne) + extra

    sessioni = sorted((s for s in tempi.values() if isinstance(s, dict)), key=lambda s: s.get("t", 0))
    with open(a.out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=a.sep)
        w.writerow(["Data", "Ora"] + colonne + ["Codice", "Dispositivo"])
        for s in sessioni:
            d = s.get("durate") or {}
            w.writerow([s.get("data", ""), s.get("ora", "")] + [int(d.get(c, 0) or 0) for c in colonne]
                       + [s.get("codice", ""), s.get("dispositivo", "")])
    print(f"Sessioni scritte: {len(sessioni)}  ->  {a.out}")


if __name__ == "__main__":
    main()
