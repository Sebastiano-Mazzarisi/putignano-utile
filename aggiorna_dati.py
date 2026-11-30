# Nome.py: aggiorna_dati.py
# Data e ora ultima modifica: 30/11/2026 12:20
# Descrizione: Scarica i prezzi carburanti MIMIT filtrati per Putignano e le ultime notizie dal feed RSS di Informatissimo, salvando tutto in dati.json
# File di input: Feed CSV MIMIT (anagrafica + prezzi) e RSS Informatissimo (via HTTPS)
# File di output: dati.json (nella stessa cartella dello script)
# Parametri: Nessuno

import csv
import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
try:
    from zoneinfo import ZoneInfo
    FUSO = ZoneInfo("Europe/Rome")
except Exception:
    FUSO = None

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_FILE = os.path.join(BASE_DIR, "dati.json")

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

URL_MIMIT_ANAGRAFICA = "https://www.mimit.gov.it/images/exportCSV/anagrafica_impianti_attivi.csv"
URL_MIMIT_PREZZI = "https://www.mimit.gov.it/images/exportCSV/prezzo_alle_8.csv"
URL_RSS_INFORMATISSIMO = "https://www.informatissimo.net/?format=feed&type=rss"


def scarica_testo(url, timeout=30):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            return raw.decode("latin-1", errors="replace")


def pulisci_html(testo):
    if not testo:
        return ""
    senza_tag = re.sub(r"<[^>]+>", " ", testo)
    return re.sub(r"\s+", " ", senza_tag).strip()


def _leggi_csv_mimit(testo):
    """Legge un CSV MIMIT in modo robusto: trova la riga di intestazione,
    riconosce il delimitatore ('|' o ';') e restituisce una lista di dizionari.
    Le colonne in eccesso (es. separatori dentro gli indirizzi) vengono ignorate,
    quelle mancanti diventano stringhe vuote."""
    righe = testo.lstrip("\ufeff").splitlines()
    inizio, delim = 0, ";"
    for i, riga in enumerate(righe[:10]):
        if "idImpianto" in riga:
            inizio = i
            delim = "|" if riga.count("|") > riga.count(";") else ";"
            break
    reader = csv.reader(righe[inizio:], delimiter=delim)
    try:
        intestazione = [h.strip().lstrip("\ufeff") for h in next(reader)]
    except StopIteration:
        return [], delim
    risultato = []
    n = len(intestazione)
    for campi in reader:
        if not campi:
            continue
        while len(campi) > n and campi[-1].strip() == "":
            campi = campi[:-1]  # separatore finale superfluo
        if len(campi) > n:
            # Campi in eccesso: il separatore compare dentro un testo libero
            # (di solito l'indirizzo o il nome). Si riallinea tenendo fisse le
            # colonne a sinistra e a destra e riunendo quelle centrali.
            idx = intestazione.index("Indirizzo") if "Indirizzo" in intestazione else n - 1
            n_destra = n - idx - 1
            fine = len(campi) - n_destra
            campi = campi[:idx] + [delim.join(campi[idx:fine])] + campi[fine:]
        campi = (campi + [""] * n)[:n]
        risultato.append({intestazione[j]: (campi[j] or "").strip() for j in range(n)})
    return risultato, delim


def carica_carburanti_putignano():
    print("Scarico anagrafica impianti MIMIT...")
    testo_anag = scarica_testo(URL_MIMIT_ANAGRAFICA)
    righe_anag, delim_anag = _leggi_csv_mimit(testo_anag)

    impianti = {}
    for row_clean in righe_anag:
        comune = row_clean.get("Comune", "").upper()
        provincia = row_clean.get("Provincia", "").upper()
        if comune == "PUTIGNANO" and provincia in ("BA", ""):
            id_imp = row_clean.get("idImpianto", "")
            impianti[id_imp] = {
                "id": id_imp,
                "bandiera": row_clean.get("Bandiera") or "Indipendente",
                "nome": row_clean.get("Nome Impianto", ""),
                "indirizzo": row_clean.get("Indirizzo", ""),
                "lat": row_clean.get("Latitudine", ""),
                "lon": row_clean.get("Longitudine", ""),
                "prezzi": [],
            }

    print(f"Trovati {len(impianti)} distributori a Putignano (delimitatore '{delim_anag}'). Scarico prezzi...")
    testo_prezzi = scarica_testo(URL_MIMIT_PREZZI)
    righe_prezzi, _ = _leggi_csv_mimit(testo_prezzi)

    tot_prezzi = 0
    for row_clean in righe_prezzi:
        id_imp = row_clean.get("idImpianto", "")
        if id_imp in impianti:
            try:
                prezzo_val = float(row_clean.get("prezzo", "0").replace(",", "."))
            except ValueError:
                continue
            impianti[id_imp]["prezzi"].append({
                "carburante": row_clean.get("descCarburante", ""),
                "prezzo": prezzo_val,
                "self": row_clean.get("isSelf", "0") == "1",
                "aggiornamento": row_clean.get("dtComu", ""),
            })
            tot_prezzi += 1

    print(f"Associati {tot_prezzi} prezzi ai distributori di Putignano.")
    lista = [imp for imp in impianti.values() if imp["prezzi"]]
    lista.sort(key=lambda x: x["bandiera"])
    return lista


def carica_notizie_informatissimo(limite=10):
    print("Scarico feed RSS Informatissimo...")
    xml_text = scarica_testo(URL_RSS_INFORMATISSIMO)
    root = ET.fromstring(xml_text)

    notizie = []
    for item in root.findall(".//item")[:limite]:
        titolo = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        data_pub = (item.findtext("pubDate") or "").strip()
        desc = pulisci_html(item.findtext("description") or "")
        if len(desc) > 180:
            desc = desc[:177].rstrip() + "..."

        if titolo and link:
            notizie.append({
                "titolo": titolo,
                "link": link,
                "data": data_pub,
                "estratto": desc,
                "fonte": "Informatissimo",
            })

    print(f"Caricate {len(notizie)} notizie.")
    return notizie


def carica_precedente():
    """Legge il dati.json esistente, per conservare i dati validi se una fonte non risponde."""
    try:
        with open(OUTPUT_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def main():
    precedente = carica_precedente()
    adesso = datetime.now(FUSO).strftime("%d/%m/%Y %H:%M")
    risultato = {
        "ultimo_aggiornamento": adesso,
        "carburanti_aggiornati": precedente.get("carburanti_aggiornati", ""),
        "notizie_aggiornate": precedente.get("notizie_aggiornate", ""),
        "carburanti": precedente.get("carburanti", []),
        "notizie": precedente.get("notizie", []),
        "errori": [],
    }

    # Ogni fonte sostituisce i dati precedenti SOLO se restituisce qualcosa di valido:
    # un errore o un elenco vuoto non cancellano mai gli ultimi dati buoni.
    try:
        carburanti = carica_carburanti_putignano()
        if carburanti:
            risultato["carburanti"] = carburanti
            risultato["carburanti_aggiornati"] = adesso
        else:
            risultato["errori"].append("Carburanti MIMIT: nessun prezzo trovato, mantenuti i dati precedenti")
    except Exception as e:
        msg = f"Errore carburanti MIMIT: {e} (mantenuti i dati precedenti)"
        print(msg)
        risultato["errori"].append(msg)

    try:
        notizie = carica_notizie_informatissimo()
        if notizie:
            risultato["notizie"] = notizie
            risultato["notizie_aggiornate"] = adesso
        else:
            risultato["errori"].append("Notizie: feed vuoto, mantenute le notizie precedenti")
    except Exception as e:
        msg = f"Errore RSS Informatissimo: {e} (mantenute le notizie precedenti)"
        print(msg)
        risultato["errori"].append(msg)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(risultato, f, ensure_ascii=False, indent=2)

    print(f"Fatto! File salvato in: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
