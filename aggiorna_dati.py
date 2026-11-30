# Nome.py: aggiorna_dati.py
# Data e ora ultima modifica: 30/11/2026 12:45
# Descrizione: Scarica i prezzi carburanti MIMIT di Putignano, le farmacie di turno (oggi e domani) e le ultime notizie dal feed RSS di Informatissimo, salvando tutto in dati.json
# File di input: Feed CSV MIMIT (anagrafica + prezzi), pagine turni di farmaciediturno.org e RSS Informatissimo (via HTTPS)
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
URL_FARMACIE_OGGI = "https://www.farmaciediturno.org/comune.asp?cod=72036"
URL_FARMACIE_DOMANI = "https://www.farmaciediturno.org/comune.asp?cod=72036&domani=1"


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


def _testo_pulito(html):
    import html as _html
    t = re.sub(r"<br\s*/?>", " ", html or "", flags=re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", _html.unescape(t)).strip()


def _leggi_pagina_farmacie(url):
    """Restituisce (data_iso, elenco_farmacie) leggendo una pagina comune.asp di farmaciediturno.org."""
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read()
    html_txt = raw.decode("windows-1252", errors="replace")

    m = re.search(r"apertura di (?:oggi|domani) (\d{2})/(\d{2})/(\d{4})", html_txt)
    if not m:
        raise ValueError("data dei turni non trovata nella pagina")
    data_iso = f"{m.group(3)}-{m.group(2)}-{m.group(1)}"

    farmacie = []
    blocchi = re.split(r"<div[^>]*class=[\"']farmacia-box[\"'][^>]*>", html_txt)[1:]
    for b in blocchi:
        nome = re.search(r"class=[\"']pharmacyname[\"'][^>]*>(.*?)</span>", b, re.S)
        via = re.search(r"itemprop=[\"']streetAddress[\"'][^>]*>(.*?)</span>", b, re.S)
        tel = re.search(r"href=[\"']tel:([^\"']+)", b)
        orario = re.search(r"class=[\"']orario[\"'][^>]*>(.*?)</a>", b, re.S)
        if not nome:
            continue
        testo_orario = _testo_pulito(orario.group(1)) if orario else ""
        apertura, turno = testo_orario, ""
        mt = re.search(r"Turno\*?:\s*(.*)$", testo_orario)
        if mt:
            turno = mt.group(1).strip()
            apertura = testo_orario[:mt.start()].strip()
        apertura = re.sub(r"^Apertura:\s*", "", apertura)
        farmacie.append({
            "nome": re.sub(r"\b(Di|De|Del|Della)\b", lambda x: x.group(1).lower(), _testo_pulito(nome.group(1)).title()),
            "indirizzo": _testo_pulito(via.group(1)) if via else "",
            "telefono": tel.group(1).strip() if tel else "",
            "apertura": apertura,
            "turno": turno,
        })
    if not farmacie:
        raise ValueError("nessuna farmacia trovata nella pagina")
    return data_iso, farmacie


def carica_farmacie(precedente):
    """Turni di oggi e domani. Conserva i giorni futuri già salvati se una pagina non risponde."""
    oggi_iso = datetime.now(FUSO).strftime("%Y-%m-%d")
    turni = {d: v for d, v in (precedente.get("turni") or {}).items() if d >= oggi_iso}
    elenco = precedente.get("elenco") or []
    errori = []
    for url in (URL_FARMACIE_OGGI, URL_FARMACIE_DOMANI):
        try:
            print(f"Scarico turni farmacie: {url}")
            data_iso, farmacie = _leggi_pagina_farmacie(url)
            turni[data_iso] = [f for f in farmacie if f["turno"]]
            elenco = [{k: f[k] for k in ("nome", "indirizzo", "telefono", "apertura")} for f in farmacie]
            print(f"  {data_iso}: {len(turni[data_iso])} di turno su {len(farmacie)} farmacie")
        except Exception as e:
            errori.append(f"Errore farmacie ({url}): {e} (mantenuti i dati precedenti)")
            print(errori[-1])
    return {"turni": dict(sorted(turni.items())), "elenco": elenco}, errori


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
        "farmacie_aggiornate": precedente.get("farmacie_aggiornate", ""),
        "farmacie": precedente.get("farmacie", {"turni": {}, "elenco": []}),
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

    farmacie, errori_farm = carica_farmacie(risultato["farmacie"])
    risultato["farmacie"] = farmacie
    risultato["errori"].extend(errori_farm)
    if len(errori_farm) < 2:
        risultato["farmacie_aggiornate"] = adesso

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
