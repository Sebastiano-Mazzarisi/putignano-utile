# Nome.py: Aggiorna_Decessi.py
# Data e ora ultima modifica: 2026-12-02 15:22
# Descrizione: Estrattore migliorato di necrologi di Putignano con filtro anti-falsi positivi e pulizia dei titoli.
# File di input: Feed RSS (Google News, DuckDuckGo) e eventuali feed/pagine dirette
# File di output: decessi.json, decessi.js
# Parametri: Nessuno (filtra automaticamente dal 1° giorno del mese precedente)

import json
import re
from datetime import datetime
from urllib.parse import quote_plus
from bs4 import BeautifulSoup
import feedparser
import requests

FILE_JSON = "decessi.json"
FILE_JS = "decessi.js"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/128.0.0.0 Safari/537.36"
    )
}

QUERY_LISTA = [
    "necrologio Putignano",
    "necrologi Putignano",
    "defunto Putignano",
    "defunta Putignano",
    "funerali Putignano",
    "Denovellis Putignano",
    "F.lli Pinto Putignano",
    "Onoranze Funebri Giuseppe Putignano",
    "La Flora Putignano",
    "Putignano Cinzia onoranze",
    "ricordidivita Putignano",
]

# Eventuali feed RSS diretti (es. pagine Facebook trasformate in RSS)
FEED_RSS_DIRETTI = [
    # ("Denovellis - Servizi Funebri", "https://..."),
    # ("Onoranze Funebri F.lli Pinto", "https://..."),
]

# Parole che indicano chiaramente articoli non funebri (eventi, feste, cronaca generica)
PAROLE_ESCLUDI = [
    "carnevale", "edizione", "sfilata", "programma", "biglietti", "concert",
    "festival", "mostra", "sag", "festa", "cookie", "privacy", "newsletter",
    "orari autobus", "bandi", "concorso", "elezioni", "calciomercato", "partita"
]

# Parole forti legate a decessi/necrologi (tolto "anni" che causava falsi positivi)
PAROLE_NECROLOGIO = [
    "necrolog", "mancat", "funeral", "esequie", "salma", "cimiter",
    "lutto", "scompar", "defunt", "condoglianz", "rip", "addio", "camera ardente"
]


def inizio_mese_scorso(rif: datetime) -> datetime:
    anno = rif.year
    mese = rif.month - 1
    if mese == 0:
        mese = 12
        anno -= 1
    return datetime(anno, mese, 1, 0, 0, 0)


def estrai_data_da_testo(testo: str) -> datetime | None:
    m = re.search(r"\b([0-2]?\d|3[01])[/\-](0?\d|1[0-2])[/\-](202\d)\b", testo)
    if m:
        g, mm, a = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            return datetime(a, mm, g)
        except ValueError:
            return None
    return None


def pulisci_titolo(titolo: str) -> str:
    t = " ".join(titolo.split()).strip()
    # Rimuove suffissi ripetitivi del portale
    t = re.sub(r"\s*-\s*Necrologio\s*-\s*202\d\s*-\s*Ricordi di vita\s*$", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\s*-\s*Ricordi di vita\s*$", "", t, flags=re.IGNORECASE)
    return t.strip(" -|") or "Annuncio funebre"


def sembra_annuncio_funebre(testo: str) -> bool:
    t = testo.lower()
    if any(bad in t for bad in PAROLE_ESCLUDI):
        return False
    return any(p in t for p in PAROLE_NECROLOGIO)


def leggi_feed_rss(url: str, origine: str, agenzia_default: str, soglia: datetime) -> list[dict]:
    voci = []
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        feed = feedparser.parse(resp.text)
        grezze = len(feed.entries)
        scartate_data = 0
        scartate_filtro = 0

        for entry in feed.entries:
            titolo_raw = " ".join(getattr(entry, "title", "").split())
            sommario_raw = getattr(entry, "summary", "") or getattr(entry, "description", "")
            sommario = " ".join(BeautifulSoup(sommario_raw, "html.parser").get_text(" ").split())
            testo_completo = f"{titolo_raw} - {sommario}".strip(" -")

            dt = None
            if getattr(entry, "published_parsed", None):
                dt = datetime(*entry.published_parsed[:6])
            elif getattr(entry, "updated_parsed", None):
                dt = datetime(*entry.updated_parsed[:6])

            if dt is None:
                dt = estrai_data_da_testo(testo_completo)

            if dt and dt < soglia:
                scartate_data += 1
                continue

            if not sembra_annuncio_funebre(testo_completo):
                scartate_filtro += 1
                continue

            fonte_nome = agenzia_default
            if not fonte_nome and hasattr(entry, "source") and hasattr(entry.source, "title"):
                fonte_nome = entry.source.title

            titolo_pulito = pulisci_titolo(titolo_raw)
            voci.append({
                "titolo": titolo_pulito[:130],
                "dettaglio": pulisci_titolo(sommario)[:320] if sommario else titolo_pulito,
                "agenzia": fonte_nome or origine,
                "data_iso": dt.strftime("%Y-%m-%d") if dt else datetime.now().strftime("%Y-%m-%d"),
                "data_it": dt.strftime("%d/%m/%Y") if dt else "Data da verificare",
                "link": getattr(entry, "link", ""),
            })

        print(
            f"   [{origine}] grezze={grezze} | tenute={len(voci)} "
            f"| scartate_data={scartate_data} | scartate_filtro={scartate_filtro}"
        )
    except Exception as e:
        print(f"   [ERRORE {origine}]: {e}")
    return voci


def main():
    adesso = datetime.now()
    soglia = inizio_mese_scorso(adesso)
    print(f"=== Avvio estrazione dal {soglia.strftime('%d/%m/%Y')} ad oggi ({adesso.strftime('%d/%m/%Y %H:%M')}) ===")

    elenco = []

    for q in QUERY_LISTA:
        url_gnews = f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=it&gl=IT&ceid=IT:it"
        elenco.extend(leggi_feed_rss(url_gnews, f"GNews: {q}", "", soglia))

        url_ddg = f"https://duckduckgo.com/?q={quote_plus(q)}&format=rss&kl=it-it"
        elenco.extend(leggi_feed_rss(url_ddg, f"DDG: {q}", "", soglia))

    for nome_agenzia, url_rss in FEED_RSS_DIRETTI:
        elenco.extend(leggi_feed_rss(url_rss, f"RSS: {nome_agenzia}", nome_agenzia, soglia))

    unici = {}
    for item in elenco:
        tit_norm = re.sub(r"\W+", "", item["titolo"].lower())[:65]
        chiave = f"{tit_norm}_{item['data_iso']}"
        if tit_norm and chiave not in unici:
            unici[chiave] = item

    ordinati = sorted(unici.values(), key=lambda x: x["data_iso"], reverse=True)

    payload = {
        "aggiornato_alle": adesso.strftime("%d/%m/%Y %H:%M"),
        "dal_data_it": soglia.strftime("%d/%m/%Y"),
        "dal_data_iso": soglia.strftime("%Y-%m-%d"),
        "totale": len(ordinati),
        "decessi": ordinati,
    }

    with open(FILE_JSON, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    with open(FILE_JS, "w", encoding="utf-8") as f:
        f.write("window.DATI_DECESSI = ")
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write(";\n")

    print(f"=== Fine: {len(ordinati)} voci uniche salvate in {FILE_JSON} e {FILE_JS} ===")


if __name__ == "__main__":
    main()