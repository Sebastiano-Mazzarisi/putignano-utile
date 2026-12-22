# Nome.py: aggiorna_dati.py
# Data e ora ultima modifica: 20/12/2026 09:00
# Descrizione: Scarica i dati aggiornati di Putignano Utile, compresi il controllo delle fonti e la ricerca quotidiana delle postazioni DAE, salvando tutto in dati.json
# File di input: feed XMLTV della guida TV (epgshare01 / epg.lat), defibrillatori.json (elenco base dei DAE), OpenStreetMap (Overpass), Feed CSV MIMIT (anagrafica + prezzi), PDF turni farmacie del Comune, elenco farmacie di farmaciediturno.org, bollettini DPC su GitHub, messaggio di allerta della Protezione Civile Puglia (PDF, vento compreso), PDF orari Joy Fit su Google Drive e RSS Informatissimo (via HTTPS)
# File di output: dati.json, tv.json (guida TV) e joyfit-settimana.pdf, nella stessa cartella dello script
# Parametri: Nessuno

import csv
import io
import json
import os
import re
import time
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta
# certificati dei siti controllati da Windows (come fa Chrome) invece che dall'elenco interno di Python,
# che invecchia e rifiuta siti validi ("certificate has expired"). Su GitHub (Linux) o senza il pacchetto
# truststore si usa il controllo normale di Python.
try:
    import truststore
    truststore.inject_into_ssl()
except Exception:
    pass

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
# PDF "Palestra-orari.pdf" su Google Drive (condiviso con link): aggiornandolo, l'app si adegua da sola
ID_PDF_JOYFIT = "1cMo9K_T5XCfuj03HlKh6zLja2zMgn3Bq"
URL_PDF_JOYFIT = f"https://drive.google.com/uc?export=download&id={ID_PDF_JOYFIT}"
# Pagina del Comune con i link "Turnazione Farmacie - anno AAAA" (PDF ufficiale dei turni)
URL_PAGINA_TURNI_COMUNE = "https://www.halleyweb.com/putignano/zf/index.php/servizi-aggiuntivi/index/index/idtesto/20154"
URL_BASE_HALLEY = "https://www.halleyweb.com"
# Bollettini di criticità/allerta della Protezione Civile (dati aperti su GitHub)
URL_DPC_ALBERO = "https://api.github.com/repos/pcm-dpc/DPC-Bollettini-Criticita-Idrogeologica-Idraulica/git/trees/master"
URL_DPC_RAW = "https://raw.githubusercontent.com/pcm-dpc/DPC-Bollettini-Criticita-Idrogeologica-Idraulica/master/files/"
COMUNE_ALLERTA = "Putignano"
# Messaggio di Allerta della Protezione Civile Puglia: l'unico che comprende il rischio VENTO (D.G.R. 619/2026);
# la homepage indica sempre il messaggio in corso di validità con il link al PDF
# il server protezionecivile.regione.puglia.it a volte risponde "421 Misdirected Request": la stessa pagina e gli stessi
# PDF si leggono dal sito principale della Regione, che si prova per primo
URL_PC_PUGLIA = "https://www.regione.puglia.it/web/protezionecivile"
URL_PC_PUGLIA_RISERVA = "https://protezionecivile.regione.puglia.it/"
ZONA_ALLERTA_PUGLIA = "PUGLIA-C"          # Puglia Centrale Adriatica, la zona di Putignano
ZONE_PUGLIA = {"Gargano e Tremiti": "PUGLIA-A", "Tavoliere": "PUGLIA-B", "Puglia Centrale Adriatica": "PUGLIA-C",
               "Salento": "PUGLIA-D", "Bacini del Lato e del Lenne": "PUGLIA-E", "Puglia Centrale Bradanica": "PUGLIA-F",
               "Basso Ofanto": "PUGLIA-G", "Sub-Appennino Dauno": "PUGLIA-H", "Basso Fortore": "PUGLIA-I"}
URL_FARMACIE_OGGI = "https://www.farmaciediturno.org/comune.asp?cod=72036"
URL_FARMACIE_DOMANI = "https://www.farmaciediturno.org/comune.asp?cod=72036&domani=1"

# DEFIBRILLATORI (DAE): l'elenco base delle postazioni documentate sta in defibrillatori.json
# (modificabile a mano). Una volta al giorno il controllo automatico:
#  - verifica che la fonte di ogni postazione sia ancora consultabile;
#  - cerca nuovi DAE su OpenStreetMap entro 4 km dal centro di Putignano.
# Un DAE nuovo entra fra quelli pubblicati SOLO se indica anche una fonte istituzionale ammessa;
# gli altri restano in "candidati_da_verificare" (in dati.json) per un controllo umano.
FILE_DAE = os.path.join(BASE_DIR, "defibrillatori.json")
FILE_PDF_JOYFIT = os.path.join(BASE_DIR, "joyfit-settimana.pdf")   # copia del PDF orari Joy Fit per il sito
URL_DAE_OVERPASS = ("https://overpass-api.de/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
                    "https://overpass.kumi.systems/api/interpreter")
DOMINI_DAE_ISTITUZIONALI = (
    "comune.putignano.ba.it", "halleyweb.com", "hseweb.it", "asl.bari.it",
    "sanita.puglia.it", "salute.gov.it", "istruzione.it",
)


def scarica_testo(url, timeout=90, tentativi=2):
    """Scarica un testo; se il sito è lento o non risponde riprova una seconda volta."""
    for n in range(1, tentativi + 1):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
            break
        except Exception as e:
            if n == tentativi:
                raise
            print(f"  Nessuna risposta ({e}), nuovo tentativo...")
            time.sleep(5)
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


# Indirizzi dei distributori verificati sulla mappa (posizione reale dell'impianto): l'anagrafica del
# Ministero ne ha alcuni sbagliati o poco chiari (es. "Strada comunale Due Lamie" per il distributore IP
# di via Gioia del Colle). Chiave = idImpianto del Ministero. Un distributore nuovo, non in elenco,
# usa l'indirizzo del Ministero reso leggibile da indirizzo_leggibile().
INDIRIZZI_DISTRIBUTORI = {
    "27534": "Via Turi (SS 172)",                          # Eni - il Ministero scrive "Via dei Trulli SS 172 km 20,75"
    "30119": "Via Turi",                                   # Q8
    "15095": "Via Gioia del Colle",                        # IP - il Ministero scrive "Strada comunale Due Lamie"
    "15096": "Via Noci",                                   # Q8 - il Ministero scrive "via ss 377 per noci"
    "52352": "Via G. Angelini de Miccolis",                # Dill's - il Ministero scrive "Via Micollis"
    "12685": "Viale C. Colombo, angolo Via Castellana",   # Q8 - il Ministero scrive "Via Castellana Grotte"
    "14752": "SP 237 per Castellana Grotte, 55",           # IP
    "46616": "SS 172 per Alberobello, km 23,8",            # Q8
    "57219": "SS 172 per Turi, km 17",                     # Wow
}
# Telefoni dei distributori (l'anagrafica del Ministero non li ha). Chiave = idImpianto del Ministero.
# Valore = (telefono, nota). La nota si mostra accanto al numero quando non e' quello del singolo impianto
# (numero verde o uffici del marchio). Un distributore senza riga resta senza telefono.
# Fonti (dicembre 2026): Pagine Gialle / TuttoCitta', prezzibenzina.it, sito Dill's, sito Q8, schede Waze/Yelp.
TELEFONI_DISTRIBUTORI = {
    "14752": ("080 405 5826", ""),                          # IP - SP 237 per Castellana Grotte, 55
    "15095": ("800 987 887", "numero verde IP"),            # IP - Via Gioia del Colle
    "30119": ("080 405 9664", ""),                          # Q8 - Via Turi
    "12685": ("080 491 1887", ""),                          # Q8 - Viale C. Colombo / Via Castellana
    "46616": ("080 645 5852", ""),                          # Q8 Katia 172 - SS 172 km 23,8
    "15096": ("800 010 808", "servizio clienti Q8"),        # Q8 - Via Noci
    "52352": ("080 594 0440", "uffici Dill's"),             # Dill's - Via Angelini de Miccolis
}
# nomi delle bandiere scritti male nell'anagrafica del Ministero
BANDIERE_CORRETTE = {"Dill s": "Dill's"}


def indirizzo_leggibile(testo):
    """Indirizzo del Ministero in forma leggibile: senza CAP, senza "SNC"/"N.C.", maiuscole solo dove servono."""
    t = re.sub(r"[\s,]*\b\d{5}\b\s*$", "", testo or "")                       # CAP finale
    t = re.sub(r"[\s,]*\b(S\.?N\.?C\.?|N\.?\s?C\.?|S\.\s?C\.?)\s*$", "", t, flags=re.I)  # snc, n.c., s.c.
    t = re.sub(r"\s{2,}", " ", t).strip(" ,")
    parole = []
    for p in t.split(" "):
        su = p.upper().replace(".", "")
        if su in ("SS", "SP", "SC", "SR"):
            parole.append(su)
        elif su.startswith("KM"):
            parole.append("km" + p[2:].lstrip("."))
        elif p.lower() in ("per", "di", "del", "dei", "della", "delle", "de", "da"):
            parole.append(p.lower())
        else:
            parole.append(p[:1].upper() + p[1:].lower())
    t = " ".join(parole)
    return t[:1].upper() + t[1:]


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
                "bandiera": BANDIERE_CORRETTE.get(row_clean.get("Bandiera") or "", row_clean.get("Bandiera") or "Indipendente"),
                "nome": row_clean.get("Nome Impianto", ""),
                # indirizzo verificato sulla mappa se c'e', altrimenti quello del Ministero reso leggibile
                "indirizzo": INDIRIZZI_DISTRIBUTORI.get(id_imp) or indirizzo_leggibile(row_clean.get("Indirizzo", "")),
                "telefono": TELEFONI_DISTRIBUTORI.get(id_imp, ("", ""))[0],
                "telefono_nota": TELEFONI_DISTRIBUTORI.get(id_imp, ("", ""))[1],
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


GIORNI_JF = ["Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato", "Domenica"]


def leggi_orari_joyfit(pdf_bytes):
    """Legge il PDF degli orari Joy Fit e restituisce {data_pdf, corsi: {giorno: [ {ora, attivita, istruttore, sala} ]}}."""
    from pypdf import PdfReader
    pagina = PdfReader(io.BytesIO(pdf_bytes)).pages[0]
    pezzi = []

    def raccogli(testo, cm, tm, fd, fs):
        if testo and testo.strip("\n"):
            pezzi.append((tm[4], tm[5], testo.replace("\n", "")))

    testo_intero = pagina.extract_text(visitor_text=raccogli)

    # Raggruppa i frammenti per riga (stessa y)
    righe = {}
    for x, y, t in pezzi:
        chiave = round(y)
        righe.setdefault(chiave, []).append((x, t))

    # Righe di intestazione: contengono almeno due nomi di giorno (anche spezzati in più frammenti)
    def testo_con_posizioni(frammenti):
        testo, pos = "", []
        for x, t in sorted(frammenti):
            testo += t
            pos += [x] * len(t)
        return testo, pos

    intestazioni = []
    for y, frammenti in righe.items():
        testo, pos = testo_con_posizioni(frammenti)
        trovati = [(pos[m.start()], m.group(0)) for m in re.finditer("|".join(GIORNI_JF), testo)]
        if len(trovati) >= 2 and not re.search(r"\d{1,2}:\d{2}", testo):
            intestazioni.append((y, trovati))
    intestazioni.sort(reverse=True)  # dall'alto verso il basso
    if not intestazioni:
        raise ValueError("intestazioni dei giorni non trovate nel PDF")

    corsi = {g: [] for g in GIORNI_JF}
    for i, (y_int, giorni) in enumerate(intestazioni):
        y_limite = intestazioni[i + 1][0] if i + 1 < len(intestazioni) else -1
        centri = [x for x, _ in giorni]
        confini = [(centri[k] + centri[k + 1]) / 2 for k in range(len(centri) - 1)]
        # righe della tabella: sotto l'intestazione, finché non c'è uno stacco verticale (fine tabella)
        y_tabella = []
        y_prec = y_int
        for y in sorted((y for y in righe if y_limite < y < y_int), reverse=True):
            if y_prec - y > 30:
                break
            y_tabella.append(y)
            y_prec = y
        for y in y_tabella:
            colonne = {}
            for x, t in sorted(righe[y]):
                col = sum(1 for c in confini if x > c)
                colonne[col] = colonne.get(col, "") + t
            for col, riga in colonne.items():
                riga = re.sub(r"\s+", " ", riga).strip()
                m = re.match(r"^(\d{1,2}):\s*(\d{2})\s*(.*)$", riga)
                if not m:
                    continue
                resto = m.group(3)
                if not re.match(r"[A-Za-zÀ-ÿ]", resto):
                    continue  # non è un corso (es. orari della segreteria)
                sala = re.search(r"\[\s*(\d+)\s*\]?", resto)
                istr = re.search(r"\(\s*([^)\[]+?)\s*(?:\)|\[|$)", resto)
                att = re.split(r"[\(\[]", resto)[0].strip()
                corsi[giorni[col][1]].append({
                    "ora": f"{int(m.group(1)):02d}:{m.group(2)}",
                    "attivita": att,
                    "istruttore": istr.group(1).strip() if istr else "",
                    "sala": sala.group(1) if sala else "",
                })
    for g in corsi:
        corsi[g].sort(key=lambda c: c["ora"])
    if not any(corsi.values()):
        raise ValueError("nessun corso trovato nel PDF")
    data = re.search(r"\((\d{2}/\d{2}/\d{4})\)", testo_intero.replace(" ", ""))
    return {"data_pdf": data.group(1) if data else "", "corsi": {g: v for g, v in corsi.items() if v}}


def carica_joyfit():
    print("Scarico orari palestra Joy Fit da Google Drive...")
    req = urllib.request.Request(URL_PDF_JOYFIT, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as resp:
        dati_pdf = resp.read()
    if not dati_pdf.startswith(b"%PDF"):
        raise ValueError("il file scaricato non è un PDF (il file su Drive è ancora condiviso con link?)")
    # copia del PDF della settimana nel sito (Palestra → PDF → Settimana): si riscrive solo se è cambiato
    try:
        precedente = open(FILE_PDF_JOYFIT, "rb").read() if os.path.exists(FILE_PDF_JOYFIT) else b""
        if precedente != dati_pdf:
            with open(FILE_PDF_JOYFIT, "wb") as f:
                f.write(dati_pdf)
            print(f"  PDF della settimana salvato in {os.path.basename(FILE_PDF_JOYFIT)}")
    except OSError as e:
        print(f"  Attenzione: PDF della settimana non salvato ({e})")
    try:
        risultato = leggi_orari_joyfit(dati_pdf)
    except ImportError:
        raise ValueError("manca la libreria pypdf: eseguire 'python -m pip install pypdf'")
    print(f"  Orari del {risultato['data_pdf']}: " + ", ".join(f"{g} {len(v)}" for g, v in risultato["corsi"].items()))
    return risultato


MESI_TURNI = ["GENNAIO", "FEBBRAIO", "MARZO", "APRILE", "MAGGIO", "GIUGNO", "LUGLIO",
              "AGOSTO", "SETTEMBRE", "OTTOBRE", "NOVEMBRE", "DICEMBRE"]
RE_DATA_TURNO = re.compile(r"^(lun|mar|mer|gio|ven|sab|dom)\s+(\d{1,2})(?:\s*-\s*(?:lun|mar|mer|gio|ven|sab|dom)\s+(\d{1,2}))?$", re.I)


def leggi_turni_comune(pdf_bytes):
    """Legge il PDF ufficiale del Comune "TURNI DI SERVIZIO FARMACIE - ANNO AAAA".
    Restituisce (anno, [{data: AAAA-MM-GG, farmacia, indirizzo, telefono}])."""
    from pypdf import PdfReader
    pagina = PdfReader(io.BytesIO(pdf_bytes)).pages[0]
    pezzi = []
    testo = pagina.extract_text(visitor_text=lambda t, cm, tm, fd, fs:
                                pezzi.append((tm[4], tm[5], re.sub(r"\s+", " ", t).strip())) if t.strip() else None)
    m = re.search(r"ANNO\s+(\d{4})", testo)
    if not m:
        raise ValueError("anno non trovato nel PDF dei turni")
    anno = int(m.group(1))

    date_pezzi = [(x, y, t) for x, y, t in pezzi if RE_DATA_TURNO.match(t)]
    if len(date_pezzi) < 20:
        raise ValueError("date dei turni non trovate nel PDF")
    # Colonne dei mesi: si raggruppano le x delle date (stacchi > 50 punti)
    xs = sorted(x for x, _, _ in date_pezzi)
    gruppi = [[xs[0]]]
    for x in xs[1:]:
        if x - gruppi[-1][-1] > 50:
            gruppi.append([x])
        else:
            gruppi[-1].append(x)
    centri = [sum(g) / len(g) for g in gruppi]
    if len(centri) != 12:
        raise ValueError(f"trovate {len(centri)} colonne invece di 12 mesi")

    nomi = [(x, y, t) for x, y, t in pezzi if re.fullmatch(r"[A-ZÀ-Ü' ]{4,}", t) and t not in MESI_TURNI
            and not t.startswith(("CITTÀ", "TURNI", "FARMACIA", "NOTE"))]
    turni = []
    for x, y, t in date_pezzi:
        mese = min(range(12), key=lambda i: abs(centri[i] - x)) + 1
        # nome della farmacia: subito sotto la data (stessa riga o fino a 25 punti), nella stessa colonna
        vicini = [(abs(yy - y) + abs(xx - x) / 10, xx, yy, tt) for xx, yy, tt in nomi if 0 <= yy - y <= 25 and abs(xx - x) < 90]
        if not vicini:
            continue
        _, xn, yn, nome = min(vicini)
        # indirizzo e telefono: le due righe successive sotto il nome, nella stessa colonna
        sotto = sorted(((yy, tt) for xx, yy, tt in pezzi if 0 < yy - yn <= 35 and abs(xx - xn) < 90 and not RE_DATA_TURNO.match(tt)
                        and tt not in [n for _, _, n in nomi]), key=lambda v: v[0])
        indirizzo = next((tt for _, tt in sotto if not re.fullmatch(r"[\d ]+", tt)), "")
        telefono = next((re.sub(r"\D", "", tt) for _, tt in sotto if re.fullmatch(r"[\d ]{9,}", tt)), "")
        md = RE_DATA_TURNO.match(t)
        giorni = [int(md.group(2))] + ([int(md.group(3))] if md.group(3) else [])
        for g in giorni:
            try:
                d = date(anno, mese, g)
            except ValueError:
                continue
            turni.append({"data": d.isoformat(), "farmacia": nome.strip().title(), "indirizzo": indirizzo, "telefono": telefono})
    turni.sort(key=lambda v: v["data"])
    return anno, turni


def livello_allerta(testo):
    t = (testo or "").upper()
    if "ROSSA" in t or "ELEVATA" in t:
        return "rossa"
    if "ARANCIONE" in t or "MODERATA" in t:
        return "arancione"
    if "GIALLA" in t or "ORDINARIA" in t:
        return "gialla"
    return "verde"


def scarica_bytes(url, timeout=60):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def carica_turni_comune(elenco):
    """Scarica dal sito del Comune i PDF ufficiali dei turni (anno corrente e successivo, se pubblicato)."""
    print("Scarico calendario ufficiale turni farmacie dal sito del Comune...")
    pagina = scarica_bytes(URL_PAGINA_TURNI_COMUNE).decode("utf-8", errors="replace")
    link = {int(a): u for u, a in re.findall(
        r"href=['\"]([^'\"]*idtesto/\d+)['\"][^>]*>\s*Turnazione Farmacie\s*-\s*anno\s*(\d{4})", pagina, re.I)}
    anno_oggi = datetime.now(FUSO).year
    turni = []
    for anno in (anno_oggi, anno_oggi + 1):
        if anno not in link:
            continue
        url = link[anno] if link[anno].startswith("http") else URL_BASE_HALLEY + link[anno]
        dati = scarica_bytes(url)
        if not dati.startswith(b"%PDF"):
            raise ValueError(f"il calendario {anno} non è un PDF")
        anno_pdf, lista = leggi_turni_comune(dati)
        print(f"  Calendario {anno_pdf}: {len(lista)} giorni di turno")
        turni += lista
    if not turni:
        raise ValueError("nessun calendario dei turni trovato sul sito del Comune")
    # Indirizzo e telefono più precisi dall'elenco delle farmacie, se disponibile
    for t in turni:
        f = next((e for e in elenco if e["nome"].lower().startswith(t["farmacia"].lower())), None)
        if f:
            t["indirizzo"] = f["indirizzo"] or t["indirizzo"]
            t["telefono"] = f["telefono"] or t["telefono"]
    return turni


def carica_allerta():
    """Livello di allerta per Putignano oggi e domani dall'ultimo bollettino della Protezione Civile."""
    print("Scarico bollettino allerte Protezione Civile...")
    albero = json.loads(scarica_bytes(URL_DPC_ALBERO))
    sha_files = next(x["sha"] for x in albero["tree"] if x["path"] == "files")
    files = json.loads(scarica_bytes(URL_DPC_ALBERO.rsplit("/", 1)[0] + "/" + sha_files))
    nomi = sorted(x["path"] for x in files["tree"] if re.fullmatch(r"\d{8}_\d{4}\.json", x["path"]))
    if not nomi:
        raise ValueError("nessun bollettino trovato")
    ultimo = nomi[-1][:-5]  # es. 20261129_1405
    giorno_emissione = datetime.strptime(ultimo[:8], "%Y%m%d").date()
    risultato = {"bollettino": ultimo, "giorni": {}}
    for chiave, scarto in (("today", 0), ("tomorrow", 1)):
        geo = json.loads(scarica_bytes(f"{URL_DPC_RAW}geojson/{ultimo}_{chiave}.json", timeout=90))
        zona = next((f["properties"] for f in geo["features"] if COMUNE_ALLERTA in (f["properties"].get("Comuni") or [])), None)
        if not zona:
            raise ValueError(f"{COMUNE_ALLERTA} non trovato nel bollettino")
        rischi = {k.replace("Per rischio ", ""): v for k, v in zona.items() if k.startswith("Per rischio")}
        risultato["giorni"][(giorno_emissione + timedelta(days=scarto)).isoformat()] = {
            "zona": zona.get("Nome zona", ""),
            "livello": livello_allerta(zona.get("Rappresentata nella mappa", "")),
            "testo": zona.get("Rappresentata nella mappa", ""),
            "rischi": {k: livello_allerta(v) for k, v in rischi.items()},
        }
        g = risultato["giorni"][(giorno_emissione + timedelta(days=scarto)).isoformat()]
        g["livello_dpc"], g["rischi_dpc"] = g["livello"], dict(g["rischi"])   # solo bollettino nazionale
    print("  " + ", ".join(f"{d}: {v['livello']}" for d, v in risultato["giorni"].items()))
    return risultato


ORDINE_LIVELLI = ["verde", "gialla", "arancione", "rossa"]
NOMI_RISCHI_PUGLIA = {"vento": "vento", "idrogeologico per temporali": "temporali", "idrogeologico": "idrogeologico",
                      "idraulico": "idraulico", "neve": "neve", "mareggiate": "mareggiate"}


def leggi_messaggio_puglia(testo, zona=ZONA_ALLERTA_PUGLIA):
    """Dal testo del PDF del Messaggio di Allerta: per ogni giorno della zona, i rischi con livello e orari,
    l'evento previsto e le cautele. Funziona con il formato 2026 (DALLE/ALLE) e con quello vecchio (INIZIO/DURATA)."""
    t = re.sub(r"\s+", " ", testo or "")
    giorni = {}
    # spazi facoltativi tra le colonne: le librerie PDF a volte attaccano le parole
    rischio_re = re.compile(r"(Idrogeologico\s*per\s*temporali|Idrogeologico|Idraulico|Vento|Neve|Mareggiate)\s*(\d{2})-(\d{2})-(\d{4})\s*"
                            r"(VERDE|GIALL[OA]|ARANCIONE|ROSS[OA])\s*(?:\(\s*\w+\s*\))?\s*(\d{1,2}:\d{2})\s*(\d{1,2}:\d{2}|\d{1,2}\s?h)", re.I)
    for m in re.finditer(r"SITUAZIONE PREVISTA PER (?:OGGI|DOMANI) (\d{2})/(\d{2})/(\d{4})", t, re.I):
        giorno = f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
        fine = re.search(r"SITUAZIONE PREVISTA PER|MAPPA SINOTTICA|ZONE INTERESSATE|AFFECTED ZONES", t[m.end():], re.I)
        tratto = t[m.end(): m.end() + (fine.start() if fine else len(t))]
        pezzi = re.split(r"(PUGLIA-[A-I])", tratto)
        blocco = next((pezzi[i + 1] for i in range(1, len(pezzi) - 1, 2) if pezzi[i].upper() == zona), None)
        if blocco is None:
            continue
        rischi = []
        for r in rischio_re.finditer(blocco):
            dalle, alle = r.group(6), r.group(7)
            if alle.lower().endswith("h"):            # formato vecchio: inizio + durata in ore
                h, mi = map(int, dalle.split(":"))
                fine_h = h + int(re.sub(r"\D", "", alle))
                alle = f"{fine_h:02d}:{mi:02d}" if fine_h < 24 else "24:00"
            nome = re.sub(r"\s+", "", r.group(1).lower())
            rischi.append({"rischio": next((v for k, v in NOMI_RISCHI_PUGLIA.items() if k.replace(" ", "") == nome), nome),
                           "livello": livello_allerta(r.group(5).upper().replace("GIALLO", "GIALLA").replace("ROSSO", "ROSSA")),
                           "dalle": dalle, "alle": alle})
        giorni[giorno] = {"rischi": rischi}
    for m in re.finditer(r"Evento Previsto per (?:oggi|domani) (\d{2})/(\d{2})/(\d{4}) (.*?)(?= Evento Previsto per| SI DICHIARA|$)", t, re.I):
        giorno = f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
        if giorno in giorni:
            giorni[giorno]["evento"] = m.group(4).strip()[:400]
    cautele = re.search(r"Descrizione:\s*(.*?)\s*Cautele:\s*(.*?)(?= PUGLIA-| CIVIL PROTECTION| DIPARTIMENTO|$)", t, re.I)
    numero = re.search(r"MESSAGGIO DI ALLERTA\s*N\W*\s*(\d+)\s*del\s*(\d{2}[-./]\d{2}[-./]\d{4})", t, re.I)
    return {"giorni": giorni, "numero": f"n.{numero.group(1)} del {numero.group(2).replace('-', '/').replace('.', '/')}" if numero else "",
            "descrizione": cautele.group(1).strip()[:300] if cautele else "", "cautele": cautele.group(2).strip()[:300] if cautele else ""}


def carica_allerta_puglia():
    """Messaggio di Allerta in corso di validità della Protezione Civile Puglia (vento compreso).
    Restituisce None se in questo momento non c'è nessun messaggio valido."""
    print("Scarico messaggio di allerta Protezione Civile Puglia...")
    pagina, base, errori = None, None, []
    for indirizzo in (URL_PC_PUGLIA, URL_PC_PUGLIA_RISERVA):
        try:
            pagina, base = scarica_bytes(indirizzo).decode("utf-8", errors="replace"), indirizzo
            break
        except Exception as e:
            errori.append(f"{urllib.parse.urlparse(indirizzo).hostname}: {e}")
    if pagina is None:
        raise ValueError("; ".join(errori))
    link = re.search(r"href=['\"]([^'\"]*Messaggio(?:\+|%20|_|\s)di(?:\+|%20|_|\s)Allerta[^'\"]*\.pdf[^'\"]*)['\"]", pagina, re.I)
    if not link:
        print("  nessun messaggio di allerta in corso di validità")
        return None
    url = urllib.parse.urljoin(base, link.group(1).replace("&amp;", "&"))
    # il PDF: prima dal sito principale della Regione, poi dall'indirizzo originale
    percorso = urllib.parse.urlparse(url)
    dati = None
    for u in dict.fromkeys(["https://www.regione.puglia.it" + percorso.path + ("?" + percorso.query if percorso.query else ""), url]):
        try:
            dati = scarica_bytes(u, timeout=90)
            if dati.startswith(b"%PDF"):
                url = u
                break
        except Exception as e:
            errori.append(f"PDF {urllib.parse.urlparse(u).hostname}: {e}")
        dati = None
    if not dati:
        raise ValueError("PDF del messaggio di allerta non scaricato: " + "; ".join(errori))
    from pypdf import PdfReader
    testo = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(dati)).pages)
    msg = leggi_messaggio_puglia(testo)
    msg["pdf"] = url
    if not msg["giorni"]:
        raise ValueError(f"formato del messaggio di allerta non riconosciuto ({url})")
    print("  " + (msg["numero"] or "messaggio") + ": " + (", ".join(
        f"{g}: " + (", ".join(f"{r['rischio']} {r['livello']} {r['dalle']}-{r['alle']}" for r in v["rischi"]) or "verde")
        for g, v in msg["giorni"].items()) or "nessun giorno letto"))
    return msg


def unisci_allerta_puglia(giorni, msg):
    """Aggiunge ai giorni del bollettino nazionale i rischi del messaggio regionale (vento compreso);
    il livello del giorno diventa il più alto tra tutti."""
    for g, v in (msg or {}).get("giorni", {}).items():
        d = giorni.setdefault(g, {"zona": "Puglia Centrale Adriatica", "livello": "verde", "testo": "", "rischi": {}})
        # si riparte sempre dal solo bollettino nazionale: un'allerta regionale ritirata non resta appesa
        d["livello"] = d.get("livello_dpc", d.get("livello", "verde"))
        d["rischi"] = dict(d.get("rischi_dpc") or d.get("rischi") or {})
        for k in ("dettagli", "evento", "cautele", "fonte", "pdf"):
            d.pop(k, None)
        for r in v["rischi"]:
            if ORDINE_LIVELLI.index(r["livello"]) >= ORDINE_LIVELLI.index(d["rischi"].get(r["rischio"], "verde")):
                d["rischi"][r["rischio"]] = r["livello"]
        dettagli = [r for r in v["rischi"] if r["livello"] != "verde"]
        if dettagli:
            d["dettagli"] = dettagli
        livelli = [d.get("livello", "verde")] + [r["livello"] for r in dettagli]
        d["livello"] = max(livelli, key=ORDINE_LIVELLI.index)
        if dettagli:
            d["testo"] = "; ".join(f"{r['rischio'].capitalize()} {r['livello']} dalle {r['dalle']} alle {r['alle']}" for r in dettagli)
            d["evento"] = v.get("evento", "")
            d["cautele"] = msg.get("cautele", "")
            d["fonte"] = "Protezione Civile Puglia, messaggio di allerta " + msg.get("numero", "")
            d["pdf"] = msg.get("pdf", "")
    return giorni


def _dominio_istituzionale(url):
    """Accetta come prova automatica solo domini pubblici/istituzionali noti."""
    try:
        host = (urllib.parse.urlparse(url).hostname or "").lower()
    except Exception:
        return False
    return any(host == d or host.endswith("." + d) for d in DOMINI_DAE_ISTITUZIONALI)


def _elemento_dae_osm(elemento):
    """Converte un nodo/area OpenStreetMap in una voce DAE essenziale."""
    tag = elemento.get("tags") or {}
    lat = elemento.get("lat") or (elemento.get("center") or {}).get("lat")
    lon = elemento.get("lon") or (elemento.get("center") or {}).get("lon")
    nome = tag.get("name") or tag.get("operator") or "Defibrillatore"
    via = " ".join(x for x in (tag.get("addr:street", ""), tag.get("addr:housenumber", "")) if x).strip()
    indirizzo = tag.get("addr:full") or via or tag.get("description") or "Posizione indicata sulla mappa"
    fonte_url = tag.get("source:url") or tag.get("website") or ""
    accesso = tag.get("access") or tag.get("opening_hours") or ""
    return {
        "osm_id": f"{elemento.get('type', 'node')}/{elemento.get('id')}",
        "nome": nome, "indirizzo": indirizzo, "lat": lat, "lon": lon,
        "accesso_osm": accesso, "fonte_url": fonte_url,
        "aggiornato_osm": tag.get("check_date") or tag.get("survey:date") or "",
        "descrizione": " ".join(tag.get(k, "") for k in ("description", "defibrillator:location", "operator")),
    }


def _cerca_dae_osm():
    """Cerca DAE entro 4 km dal centro di Putignano (solo il territorio cittadino) tramite Overpass/OSM."""
    query = '[out:json][timeout:25];nwr["emergency"="defibrillator"](around:4000,40.8527,17.1214);out center tags;'
    dati = urllib.parse.urlencode({"data": query}).encode("ascii")
    # Overpass rifiuta (errore 406) le richieste che si presentano come un browser: ci si presenta con il nome
    # dell'app, come chiedono le sue regole d'uso. Se un server non risponde si prova il successivo.
    intestazioni = {"User-Agent": "Putignano-Utile/1.0 (https://sebastiano-mazzarisi.github.io/putignano-utile/)",
                    "Accept": "application/json"}
    ultimo_errore = None
    for server in URL_DAE_OVERPASS:
        try:
            req = urllib.request.Request(server, data=dati, headers=intestazioni, method="POST")
            with urllib.request.urlopen(req, timeout=50) as resp:
                risposta = json.loads(resp.read().decode("utf-8"))
            return [_elemento_dae_osm(x) for x in risposta.get("elements", [])]
        except Exception as e:
            ultimo_errore = e
    raise ultimo_errore


def _verifica_fonte_dae(url, atteso):
    """True se la fonte risponde: un PDF deve iniziare con %PDF, una pagina deve contenere la parola attesa."""
    req = urllib.request.Request(url.split("#")[0], headers=HEADERS)
    with urllib.request.urlopen(req, timeout=40) as resp:
        dati = resp.read(3_000_000)
    if dati[:4] == b"%PDF":
        return True
    testo = dati.decode("utf-8", errors="ignore").lower()
    return (atteso or "").lower() in testo


def _testo_semplice(t):
    """Minuscolo, senza accenti e punteggiatura: per confrontare nomi e indirizzi."""
    import unicodedata
    t = unicodedata.normalize("NFD", str(t or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def carica_defibrillatori(precedente):
    """Controllo giornaliero delle postazioni DAE (una sola volta al giorno, anche se lo script gira piu' volte)."""
    vecchio = precedente.get("defibrillatori") or {}
    oggi = datetime.now(FUSO).strftime("%d/%m/%Y")
    if str(vecchio.get("ultimo_controllo", "")).startswith(oggi) and vecchio.get("stato_controllo") == "completo":
        print("Defibrillatori: controllo di oggi gia' fatto")
        return vecchio
    print("Controllo fonti e ricerca quotidiana defibrillatori...")
    ora = datetime.now(FUSO).strftime("%d/%m/%Y %H:%M")
    with open(FILE_DAE, encoding="utf-8") as f:
        base = json.load(f).get("postazioni", [])
    stato_prec = vecchio.get("stato_postazioni") or {}
    errori = []

    # 1) fonti delle postazioni note (ogni indirizzo una volta sola)
    esito_url = {}
    for p in base:
        url = p.get("fonte_url") or ""
        if not url or url in esito_url:
            continue
        try:
            esito_url[url] = _verifica_fonte_dae(url, p.get("atteso"))
        except Exception as e:
            esito_url[url] = None
            errori.append(f"Fonte DAE {p.get('fonte')}: {e}")
    stato = {}
    for p in base:
        prima = stato_prec.get(p["id"]) or {}
        ok = esito_url.get(p.get("fonte_url") or "")
        stato[p["id"]] = {
            "fonte_verificata": oggi if ok else prima.get("fonte_verificata", ""),
            "fonte_non_trovata": "" if ok or ok is None else oggi,
            "riscontro_osm": prima.get("riscontro_osm", ""),
            "lat": prima.get("lat"), "lon": prima.get("lon"),
        }

    # 2) ricerca di nuovi DAE su OpenStreetMap
    nuove, candidati = [], vecchio.get("candidati_da_verificare", [])
    try:
        osm = _cerca_dae_osm()
        candidati = []
        for voce in osm:
            testo = _testo_semplice(" ".join([voce["nome"], voce["indirizzo"], voce.get("descrizione", "")]))
            nota = next((p for p in base if any(_testo_semplice(k) in testo for k in p.get("parole", []))), None)
            if nota:   # gia' nota: si registrano il riscontro e la posizione esatta
                st = stato[nota["id"]]
                st["riscontro_osm"] = oggi
                if voce.get("lat") is not None:
                    st["lat"], st["lon"] = voce["lat"], voce["lon"]
            elif voce.get("fonte_url") and _dominio_istituzionale(voce["fonte_url"]):
                voce.update({
                    "id": "osm-" + voce["osm_id"].replace("/", "-"),
                    "accesso": "Nuova postazione con fonte istituzionale · punto esatto e orari da verificare",
                    "categoria": "accesso_da_confermare", "fonte": "OpenStreetMap + fonte istituzionale",
                    "installato": "",
                })
                nuove.append(voce)
            else:
                candidati.append(voce)
        print(f"  OSM: {len(osm)} DAE trovati, {len(nuove)} nuovi pubblicati, {len(candidati)} da verificare a mano")
    except Exception as e:
        errori.append(f"Ricerca DAE OpenStreetMap: {e}")
        nuove = vecchio.get("nuove_postazioni", [])

    risultato = {
        "ultimo_controllo": ora,
        "tipo_controllo": "Controllo automatico delle fonti e ricerca di nuove postazioni; non e' una verifica sul posto",
        "stato_controllo": "completo" if not errori else "parziale",
        "stato_postazioni": stato,
        "nuove_postazioni": nuove,
        "candidati_da_verificare": candidati,
        "errori_controllo": errori,
    }
    print(f"  Controllo {risultato['stato_controllo']}: {sum(1 for x in esito_url.values() if x)} fonti su {len(esito_url)} raggiungibili")
    return risultato


def carica_precedente():
    """Legge il dati.json esistente, per conservare i dati validi se una fonte non risponde."""
    try:
        with open(OUTPUT_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


# --- GUIDA TV (tv.json) ----------------------------------------------------------------------
# Palinsesti di oggi e domani dei canali principali, da un feed XMLTV pubblico (logica presa da
# C:\Dropbox\Prog\TV\TV.py). Si scrive in un file a parte, tv.json, per non appesantire dati.json.
# Si riscarica solo se tv.json non ha i programmi di oggi e domani o ha piu' di 6 ore.
FILE_TV = os.path.join(BASE_DIR, "tv.json")
FONTI_EPG = [
    ("https://epgshare01.online/epgshare01/epg_ripper_IT1.xml.gz", {
        "Rai1.it": "Rai 1", "Rai2.it": "Rai 2", "Rai3.it": "Rai 3", "Rete.4.it": "Rete 4",
        "Canale.5.it": "Canale 5", "Italia.1.it": "Italia 1", "LA7.HD.it": "La7",
        "Sky.Cinema.Uno.it": "Sky Cinema 1", "Sky.Cinema.1.it": "Sky Cinema 1",
        "Sky.Cinema.Due.it": "Sky Cinema 2", "Sky.Cinema.2.it": "Sky Cinema 2",
    }),
    ("https://epg.lat/files/it.xml.gz", {
        "Rai 1.it": "Rai 1", "Rai 2.it": "Rai 2", "Rai 3.it": "Rai 3", "Rete 4.it": "Rete 4",
        "Canale 5.it": "Canale 5", "Italia 1.it": "Italia 1", "La7.it": "La7",
        "Sky Cinema Uno.it": "Sky Cinema 1", "Sky Cinema 1.it": "Sky Cinema 1",
        "Sky Cinema Due.it": "Sky Cinema 2", "Sky Cinema 2.it": "Sky Cinema 2",
    }),
]
CANALI_TV = [  # ordine e colori delle colonne
    ("Rai 1", "#0055A5"), ("Rai 2", "#D9272E"), ("Rai 3", "#008D36"), ("Rete 4", "#E65100"),
    ("Canale 5", "#1565C0"), ("Italia 1", "#2E7D32"), ("La7", "#212121"),
    ("Sky Cinema 1", "#1D4ED8"), ("Sky Cinema 2", "#4338CA"),
]


def _ora_epg(testo):
    """'20261209203500 +0100' -> datetime nell'ora italiana (se c'e' il fuso lo si rispetta)."""
    parti = (testo or "").strip().split()
    dt = datetime.strptime(parti[0][:12], "%Y%m%d%H%M")
    if len(parti) > 1 and re.fullmatch(r"[+-]\d{4}", parti[1]) and FUSO is not None:
        from datetime import timezone
        seg = 1 if parti[1][0] == "+" else -1
        off = timedelta(hours=int(parti[1][1:3]), minutes=int(parti[1][3:5])) * seg
        dt = dt.replace(tzinfo=timezone(off)).astimezone(FUSO).replace(tzinfo=None)
    return dt


def carica_guida_tv():
    """Scarica il palinsesto (oggi e domani) e scrive tv.json. Restituisce un messaggio di errore o ''."""
    import gzip
    oggi = datetime.now(FUSO).date() if FUSO else date.today()
    giorni = [oggi.isoformat(), (oggi + timedelta(days=1)).isoformat()]
    try:
        with open(FILE_TV, encoding="utf-8") as f:
            vecchio = json.load(f)
        eta_ore = (time.time() - float(vecchio.get("ts", 0))) / 3600
        presenti = all(any(g in (c.get("giorni") or {}) and c["giorni"][g] for c in vecchio.get("canali", [])) for g in giorni)
        if presenti and eta_ore < 6:
            print("Guida TV: gia' aggiornata")
            return ""
    except Exception:
        pass
    print("Scarico la guida TV...")
    radice, mappa, fonte = None, None, ""
    for url, m in FONTI_EPG:
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=60) as resp:
                dati = resp.read()
            radice = ET.fromstring(gzip.decompress(dati))
            mappa, fonte = m, url
            break
        except Exception as e:
            print(f"  Fonte TV non disponibile ({url}): {e}")
    if radice is None:
        return "Guida TV: nessuna fonte disponibile (mantenuta la guida precedente)"
    prog = {nome: {g: [] for g in giorni} for nome, _ in CANALI_TV}
    for el in radice.iter("programme"):
        nome = mappa.get(el.attrib.get("channel", ""))
        if not nome:
            continue
        try:
            inizio = _ora_epg(el.attrib.get("start", ""))
            fine = _ora_epg(el.attrib.get("stop", "")) if el.attrib.get("stop") else inizio
        except Exception:
            continue
        g = inizio.date().isoformat()
        if g not in giorni:
            continue
        a = inizio.hour * 60 + inizio.minute
        b = fine.hour * 60 + fine.minute if fine.date() == inizio.date() else 24 * 60
        if b <= a:
            b = 24 * 60
        t = el.findtext("title") or "Senza titolo"
        d = (el.findtext("desc") or "").strip()
        if len(d) > 320:
            d = d[:317].rsplit(" ", 1)[0] + "..."
        prog[nome][g].append({"i": inizio.strftime("%H:%M"), "f": fine.strftime("%H:%M"), "a": a, "b": b, "t": t.strip(), "d": d})
    for nome in prog:
        for g in giorni:
            lista = sorted(prog[nome][g], key=lambda x: x["a"])
            visti, unici = set(), []
            for x in lista:   # stesso orario e titolo ripetuti da canali con piu' id (Sky Cinema Uno / 1)
                k = (x["a"], x["t"])
                if k not in visti:
                    visti.add(k); unici.append(x)
            prog[nome][g] = unici
    totale = sum(len(v) for c in prog.values() for v in c.values())
    if not totale:
        return "Guida TV: il feed non contiene i programmi di oggi (mantenuta la guida precedente)"
    uscita = {
        "aggiornato": datetime.now(FUSO).strftime("%d/%m/%Y %H:%M"),
        "ts": time.time(),
        "fonte": fonte,
        "canali": [{"nome": n, "colore": col, "giorni": prog[n]} for n, col in CANALI_TV],
    }
    with open(FILE_TV, "w", encoding="utf-8") as f:
        json.dump(uscita, f, ensure_ascii=False, separators=(",", ":"))
    print(f"  Guida TV: {totale} programmi per {len(CANALI_TV)} canali (oggi e domani)")
    return ""


def carica_precedente():
    """Legge il dati.json esistente, per conservare i dati validi se una fonte non risponde."""
    try:
        with open(OUTPUT_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def passo(numero, testo):
    """Avanzamento nella finestra di .Pubblica.bat, che manda tutto il resto nel registro. Altrove (lancio a mano, GitHub,
    altre pubblicazioni) la variabile PU_PASSI non c'e' e non si mostra nulla."""
    totale = os.environ.get("PU_PASSI", "").strip()
    if not totale or os.name != "nt":
        return
    try:
        with open("CON", "w", encoding="utf-8") as video:
            video.write(f"{datetime.now():%H:%M:%S}  {numero}/{totale} {testo}...\n")
    except OSError:
        pass                                   # nessuna finestra (lancio automatico)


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
        "joyfit_aggiornata": precedente.get("joyfit_aggiornata", ""),
        "joyfit": precedente.get("joyfit", {"data_pdf": "", "corsi": {}}),
        "errori": [],
    }

    # Ogni fonte sostituisce i dati precedenti SOLO se restituisce qualcosa di valido:
    # un errore o un elenco vuoto non cancellano mai gli ultimi dati buoni.
    passo(1, "Carburanti")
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

    passo(2, "Farmacie di turno")
    farmacie, errori_farm = carica_farmacie(risultato["farmacie"])
    farmacie["turni_comune"] = (precedente.get("farmacie") or {}).get("turni_comune", [])
    try:
        farmacie["turni_comune"] = carica_turni_comune(farmacie.get("elenco") or [])
    except Exception as e:
        errori_farm.append(f"Errore calendario turni del Comune: {e} (mantenuto il calendario precedente)")
        print(errori_farm[-1])
    risultato["farmacie"] = farmacie
    risultato["errori"].extend(errori_farm)
    if len(errori_farm) < 3:
        risultato["farmacie_aggiornate"] = adesso

    passo(3, "Allerte meteo")
    risultato["allerta"] = precedente.get("allerta", {"bollettino": "", "giorni": {}})
    try:
        nuova = carica_allerta()
        oggi_iso = datetime.now(FUSO).strftime("%Y-%m-%d")
        giorni = {d: v for d, v in risultato["allerta"].get("giorni", {}).items() if d >= oggi_iso}
        giorni.update(nuova["giorni"])
        risultato["allerta"] = {"bollettino": nuova["bollettino"], "giorni": dict(sorted(giorni.items()))}
    except Exception as e:
        msg = f"Errore allerte Protezione Civile: {e} (mantenuti i dati precedenti)"
        print(msg)
        risultato["errori"].append(msg)
    # messaggio di allerta regionale: aggiunge il vento (che il bollettino nazionale non comprende)
    try:
        msg_puglia = carica_allerta_puglia()
        if msg_puglia:
            unisci_allerta_puglia(risultato["allerta"].setdefault("giorni", {}), msg_puglia)
            risultato["allerta"]["giorni"] = dict(sorted(risultato["allerta"]["giorni"].items()))
            risultato["allerta"]["messaggio_puglia"] = msg_puglia.get("numero", "")
    except Exception as e:
        msg = f"Errore messaggio di allerta Protezione Civile Puglia: {e}"
        print(msg)
        risultato["errori"].append(msg)

    passo(4, "Orari della palestra")
    try:
        risultato["joyfit"] = carica_joyfit()
        risultato["joyfit_aggiornata"] = adesso
    except Exception as e:
        msg = f"Errore orari Joy Fit: {e} (mantenuti gli orari precedenti)"
        print(msg)
        risultato["errori"].append(msg)

    passo(5, "Notizie")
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

    passo(6, "Defibrillatori e guida TV")
    risultato["defibrillatori"] = precedente.get("defibrillatori", {})
    try:
        risultato["defibrillatori"] = carica_defibrillatori(precedente)
        risultato["errori"].extend(risultato["defibrillatori"].get("errori_controllo", []))
    except Exception as e:
        msg = f"Errore controllo defibrillatori: {e} (mantenuto il controllo precedente)"
        print(msg)
        risultato["errori"].append(msg)

    try:
        msg = carica_guida_tv()
    except Exception as e:
        msg = f"Errore guida TV: {e} (mantenuta la guida precedente)"
    if msg:
        print(msg)
        risultato["errori"].append(msg)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(risultato, f, ensure_ascii=False, indent=2)

    print(f"Fatto! File salvato in: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
