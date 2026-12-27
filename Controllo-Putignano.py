# Nome: Controllo-Putignano.py
# Descrizione: controllo completo e automatico di Putignano Utile, per trovare i problemi e, rilanciato dopo
#              una correzione, accorgersi subito delle regressioni (cose che prima andavano e ora no).
#              Controlla:
#                A. i file della cartella Servizi (JSON leggibili, programmi Python senza errori, manuali,
#                   file citati dalla pagina che esistono davvero, chiave segreta esclusa da GitHub, ...);
#                B. la freschezza dei dati (dati.json, necrologi, Guida TV, ponte dei treni e dei voli);
#                C. il sito online (raggiungibile, uguale alla copia del PC, file riservati non pubblicati);
#                D. l'app vera, aperta in Chrome (senza finestra) come TELEFONO e come PC: ogni servizio
#                   viene aperto, si controllano errori JavaScript, testi tipo "NaN"/"undefined", immagini
#                   rotte, contenuti che escono dallo schermo, poi si crea il suo PDF; in più frecce
#                   avanti/indietro, link diretti, tabelloni dei treni, "Segui il treno" e dettaglio dei voli.
#                E. Giulia, l'assistente vocale (Prove-Giulia.py): giro dei servizi, comandi, risposte, voce.
#              Non scrive nulla sul database e non conta nelle statistiche (l'app è aperta in modalità "test").
# Uso:         doppio clic su .Controllo-Putignano.bat, oppure  python Controllo-Putignano.py
#              Opzioni: --online      prova il sito pubblicato invece della copia del PC
#                       --solo-file   solo i controlli A, B, C (senza browser, pochi secondi)
#                       --veloce      niente PDF dei servizi
# Risultati:   cartella Controlli (non va su GitHub):
#                controllo_AAAA-MM-GG_HHMM.json  tutti gli esiti (servono per il confronto)
#                controllo_AAAA-MM-GG_HHMM.html  rapporto da leggere, con il confronto con il controllo precedente
#                ultimo.html                     copia dell'ultimo rapporto
# Manuale: Manuale-Controllo-Putignano.md

import argparse
import functools
import http.server
import json
import os
import py_compile
import re
import socketserver
import sys
import tempfile
import threading
import time
import urllib.request
from datetime import datetime
from html import escape
from pathlib import Path

try:                                    # certificati dei siti controllati da Windows (come Chrome)
    import truststore
    truststore.inject_into_ssl()
except Exception:
    pass

SERVIZI = Path(__file__).resolve().parent
ALTRE = [Path(r"C:\Dropbox\Prog\TV")]
CONTROLLI = SERVIZI / "Controlli"
SITO = "https://sebastiano-mazzarisi.github.io/putignano-utile/"
FIREBASE = "https://imt-menu-default-rtdb.europe-west1.firebasedatabase.app/putignano-utile"
DOPO_PUBBLICA = False      # lanciato da .Pubblica.bat subito dopo l'invio a GitHub
RISERVATI = ["treni-firma.txt", "Tempi.csv", "Tempi.html", "Decessi.html", "Backup-log.txt", "Controlli/ultimo.html", "Backup/"]   # non devono essere online
TESTI_SOSPETTI = ["NaN", "undefined", "[object Object]", "Invalid Date", "null null", "Infinity"]
# servizi che dipendono da siti esterni lenti: un loro errore di caricamento è un avviso, non un errore
ESTERNI = {"sez-rosticcerie", "sez-meteo", "sez-notizie", "sez-tv"}

risultati = []


def esito(gruppo, codice, descrizione, stato, dettaglio=""):
    """stato: OK, AVVISO, ERRORE"""
    risultati.append({"gruppo": gruppo, "codice": codice, "descrizione": descrizione, "stato": stato,
                      "dettaglio": str(dettaglio)[:1500]})
    simbolo = {"OK": "  ok ", "AVVISO": " AVV ", "ERRORE": " ERR "}[stato]
    print(f"[{simbolo}] {codice}: {descrizione}" + (f" — {str(dettaglio)[:160]}" if stato != "OK" and dettaglio else ""), flush=True)


def prova(gruppo, codice, descrizione):
    """Decoratore: se il controllo stesso va in errore lo si registra, senza fermare gli altri."""
    def dec(f):
        @functools.wraps(f)
        def g(*a, **k):
            try:
                return f(*a, **k)
            except Exception as e:
                esito(gruppo, codice, descrizione, "ERRORE", f"il controllo non è riuscito: {type(e).__name__}: {e}")
        return g
    return dec


def scarica(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "Putignano-Utile-Controllo/1.0", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read()


def data_it(testo):
    """'11/12/2026 15:22' -> datetime"""
    for f in ("%d/%m/%Y %H:%M", "%d/%m/%Y"):
        try:
            return datetime.strptime(str(testo).strip(), f)
        except Exception:
            pass
    return None


# ------------------------------------------------------------------ A. file
@prova("A File", "A1", "File JSON leggibili")
def a1():
    rotti = []
    for p in sorted(SERVIZI.glob("*.json")) + sorted(SERVIZI.glob("istruttori/*.json")):
        try:
            json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:
            rotti.append(f"{p.name}: {e}")
    esito("A File", "A1", "File JSON leggibili", "ERRORE" if rotti else "OK", "; ".join(rotti))


@prova("A File", "A2", "Programmi Python senza errori di sintassi")
def a2():
    rotti, tot = [], 0
    with tempfile.TemporaryDirectory(dir=r"C:\Temp" if os.path.isdir(r"C:\Temp") else None) as tmp:
        for cart in [SERVIZI] + ALTRE:
            for p in sorted(cart.glob("*.py")):
                tot += 1
                try:
                    py_compile.compile(str(p), cfile=os.path.join(tmp, p.stem + ".pyc"), doraise=True)
                except Exception as e:
                    rotti.append(f"{p.name}: {e}")
    esito("A File", "A2", f"Programmi Python senza errori di sintassi ({tot})", "ERRORE" if rotti else "OK", "; ".join(rotti))


@prova("A File", "A3", "Ogni programma Python ha il suo manuale")
def a3():
    mancano = []
    for cart in [SERVIZI] + ALTRE:
        manuali = {m.name.lower() for m in cart.glob("Manuale-*.md")} | {m.name.lower() for m in SERVIZI.glob("Manuale-*.md")}
        for p in sorted(cart.glob("*.py")):
            if p.name.startswith(("build_", "_")):
                continue
            if f"manuale-{p.stem}.md".lower() not in manuali:
                mancano.append(str(p.relative_to(cart.parent)))
    esito("A File", "A3", "Ogni programma Python ha il suo manuale", "AVVISO" if mancano else "OK", ", ".join(mancano))


@prova("A File", "A4", "File citati dalla pagina, dal service worker e dal manifest esistono")
def a4():
    index = (SERVIZI / "index.html").read_text(encoding="utf-8")
    citati = set(re.findall(r'(?:src|href)\s*=\s*["\']([^"\'#?]+)', index))
    sw = (SERVIZI / "sw.js").read_text(encoding="utf-8")
    m = re.search(r"FILE_BASE\s*=\s*\[(.*?)\]", sw, re.S)
    if m:
        citati |= set(re.findall(r'"([^"]+)"', m.group(1)))
    man = json.loads((SERVIZI / "manifest.json").read_text(encoding="utf-8"))
    citati |= {i["src"] for i in man.get("icons", [])}
    mancano = []
    for c in sorted(citati):
        if re.match(r"^(https?:|mailto:|tel:|data:|javascript:|//|\$\{|\./?$)", c) or "${" in c or "+" in c or c.strip() in ("", "/"):
            continue
        if not (SERVIZI / c.lstrip("./")).exists():
            mancano.append(c)
    esito("A File", "A4", "File citati dalla pagina, dal service worker e dal manifest esistono",
          "ERRORE" if mancano else "OK", ", ".join(mancano))


@prova("A File", "A5", "Chiave segreta e copie di sicurezza escluse da GitHub (.gitignore)")
def a5():
    gi = (SERVIZI / ".gitignore").read_text(encoding="utf-8")
    mancano = [r for r in ("treni-firma.txt", "Backup/", "Controlli/") if r not in gi]
    esito("A File", "A5", "Chiave segreta e copie di sicurezza escluse da GitHub (.gitignore)",
          "ERRORE" if "treni-firma.txt" in mancano else ("AVVISO" if mancano else "OK"), "mancano: " + ", ".join(mancano) if mancano else "")


@prova("A File", "A6", "Versione della cache del service worker")
def a6():
    sw = (SERVIZI / "sw.js").read_text(encoding="utf-8")
    m = re.search(r'CACHE\s*=\s*"([^"]+)"', sw)
    esito("A File", "A6", "Versione della cache del service worker", "OK" if m else "ERRORE", m.group(1) if m else "CACHE non trovata")


@prova("A File", "A8", "La chat legge tutti i file dati della pagina (elenco FONTI)")
def a8():
    pagina = (SERVIZI / "index.html").read_text(encoding="utf-8")
    usati = set(re.findall(r'fetch\(\s*"([A-Za-z0-9_.-]+\.json)', pagina))
    m = re.search(r"const FONTI = \[(.*?)\n    \];", pagina, re.S)
    fonti = set(re.findall(r'file:\s*"([^"]+)"', m.group(1))) if m else set()
    mancano = sorted(usati - fonti)
    esito("A File", "A8", "La chat legge tutti i file dati della pagina (elenco FONTI)", "ERRORE" if not m else ("AVVISO" if mancano else "OK"),
          "FONTI non trovato in index.html" if not m else ("da aggiungere a FONTI: " + ", ".join(mancano) if mancano else f"{len(fonti)} file"))


@prova("A File", "A9", "Copertura della chat: ogni parola di Utile-db.txt trovabile dalla ricerca")
def a9():
    """Crea-Utile-db.py raccoglie TUTTO il testo di ogni servizio (Utile-db.txt) e misura quante di quelle parole la chat
    sa trovare (Utile-db-copertura.json). Si rifà se il resoconto manca o ha più di 6 ore."""
    import subprocess
    script, cop = SERVIZI / "Crea-Utile-db.py", SERVIZI / "Utile-db-copertura.json"
    nome = "Copertura della chat: ogni parola di Utile-db.txt trovabile dalla ricerca"
    if not script.exists():
        esito("A File", "A9", nome, "AVVISO", "Crea-Utile-db.py non trovato")
        return
    if not cop.exists() or time.time() - cop.stat().st_mtime > 6 * 3600:
        try:
            subprocess.run([sys.executable, str(script)], cwd=str(SERVIZI), capture_output=True, timeout=600,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception as e:
            esito("A File", "A9", nome, "AVVISO", f"Crea-Utile-db.py non completato: {e}")
            return
    if not cop.exists():
        esito("A File", "A9", nome, "AVVISO", "Utile-db-copertura.json non creato (manca Playwright?)")
        return
    dati = json.loads(cop.read_text(encoding="utf-8"))
    servizi = [x for x in dati.get("servizi", []) if not x.get("strumento")]
    bassi = [x for x in servizi if x["percentuale"] < 90]
    media = sum(x["percentuale"] for x in servizi) / len(servizi) if servizi else 0
    esito("A File", "A9", nome, "AVVISO" if bassi else "OK",
          (" | ".join(f"{x['nome']} {x['percentuale']}% (mancano: {', '.join(x['mancano'][:8])})" for x in bassi) + " | " if bassi else "")
          + f"media {media:.1f}% su {len(servizi)} servizi — dettaglio in Utile-db-copertura.txt")


@prova("A File", "A7", "Immagini per Facebook: una scheda aggiornata per ogni servizio")
def a7():
    import importlib.util
    script = SERVIZI / "Facebook" / "Crea_Materiale.py"
    spec = importlib.util.spec_from_file_location("crea_materiale", script)
    cm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cm)
    mancano, vecchie = cm.servizi_senza_scheda(), cm.schede_mancanti_o_vecchie()
    attuali = {cm.nome_file(x) for x in cm.SCHEDE + cm.NOVITA}
    superate = sorted(f.name for f in cm.IMMAGINI.glob("[0-9][0-9]-*.png") if f.name not in attuali)
    det = []
    if mancano:
        det.append("servizi senza scheda (aggiungerli in NOVITA di Crea_Materiale.py): " + ", ".join(mancano))
    if vecchie:
        det.append("immagini da rifare (si rifanno da sole con .Pubblica.bat): " + ", ".join(vecchie[:8]) + (" ..." if len(vecchie) > 8 else ""))
    if superate:
        det.append("immagini con numero o nome superato: " + ", ".join(superate[:8]))
    esito("A File", "A7", "Immagini per Facebook: una scheda aggiornata per ogni servizio",
          "ERRORE" if mancano else ("AVVISO" if vecchie or superate else "OK"), " ; ".join(det))


# ------------------------------------------------------------------ B. dati
@prova("B Dati", "B1", "dati.json aggiornato e senza errori delle fonti")
def b1():
    d = json.loads((SERVIZI / "dati.json").read_text(encoding="utf-8"))
    quando = data_it(d.get("ultimo_aggiornamento"))
    ore = (datetime.now() - quando).total_seconds() / 3600 if quando else 999
    esito("B Dati", "B1a", "dati.json aggiornato nelle ultime 30 ore", "OK" if ore < 30 else "ERRORE", f"ultimo aggiornamento {d.get('ultimo_aggiornamento')}")
    for chiave in ("carburanti_aggiornati", "farmacie_aggiornate", "notizie_aggiornate", "joyfit_aggiornata"):
        q = data_it(d.get(chiave))
        h = (datetime.now() - q).total_seconds() / 3600 if q else 999
        esito("B Dati", f"B1-{chiave}", f"dati.json: {chiave.replace('_', ' ')} recenti", "OK" if h < 48 else "AVVISO", d.get(chiave))
    err = d.get("errori") or []
    esito("B Dati", "B1b", "dati.json: fonti scaricate senza errori", "AVVISO" if err else "OK", " | ".join(err))
    for chiave in ("carburanti", "notizie"):
        n = len(d.get(chiave) or [])
        esito("B Dati", f"B1-{chiave}-n", f"dati.json: {chiave} presenti", "OK" if n else "ERRORE", f"{n} voci")


@prova("B Dati", "B2", "Necrologi e Guida TV aggiornati")
def b2():
    dec = json.loads((SERVIZI / "decessi.json").read_text(encoding="utf-8"))
    q = data_it(dec.get("aggiornato_alle"))
    h = (datetime.now() - q).total_seconds() / 3600 if q else 999
    esito("B Dati", "B2a", "decessi.json aggiornato nelle ultime 26 ore", "OK" if h < 26 else "ERRORE", dec.get("aggiornato_alle"))
    esito("B Dati", "B2b", "decessi.json: fonti senza errori", "AVVISO" if dec.get("errori_fonti") else "OK", dec.get("errori_fonti"))
    tv = json.loads((SERVIZI / "tv.json").read_text(encoding="utf-8"))
    h = (time.time() - float(tv.get("ts") or 0)) / 3600
    esito("B Dati", "B2c", "tv.json (Guida TV) aggiornato nelle ultime 26 ore", "OK" if h < 26 else "ERRORE", f"aggiornato {tv.get('aggiornato')} ({h:.0f} ore fa)")
    # Avvisi del Comune (albo.json, scritto da Albo.py 3 volte al giorno tramite Pubblica-Albo.bat)
    fa = SERVIZI / "albo.json"
    if not fa.exists():
        esito("B Dati", "B2d", "albo.json (Avvisi del Comune) aggiornato nelle ultime 26 ore", "ERRORE", "albo.json manca: lanciare Pubblica-Albo.bat")
    else:
        al = json.loads(fa.read_text(encoding="utf-8"))
        h = (time.time() - fa.stat().st_mtime) / 3600
        esito("B Dati", "B2d", "albo.json (Avvisi del Comune) aggiornato nelle ultime 26 ore", "OK" if h < 26 else "ERRORE",
              f"aggiornato {al.get('aggiornato')} ({h:.0f} ore fa), {len(al.get('voci') or [])} voci")
        esito("B Dati", "B2e", "albo.json: tipi dell'Albo letti senza errori", "AVVISO" if al.get("errori") else "OK", "; ".join(al.get("errori") or []))
    # Putignano in numeri (nati.json, scritto da Nati.py con la pubblicazione del mattino): l'ISTAT esce con 2-3 mesi di ritardo,
    # quindi e' un errore solo se l'ultimo mese ha piu' di 5 mesi o se il file non si aggiorna da piu' di 3 giorni
    fn = SERVIZI / "nati.json"
    if not fn.exists():
        esito("B Dati", "B2f", "nati.json (Putignano in numeri, dati ISTAT) presente e recente", "ERRORE", "nati.json manca: lanciare python Nati.py")
    else:
        na = json.loads(fn.read_text(encoding="utf-8"))
        h = (time.time() - fn.stat().st_mtime) / 3600
        um = str(na.get("ultimo_mese") or "0000-00")
        oggi = datetime.now()
        ritardo = (oggi.year - int(um[:4])) * 12 + oggi.month - int(um[5:7] or 0)
        esito("B Dati", "B2f", "nati.json (Putignano in numeri, dati ISTAT) presente e recente", "OK" if h < 72 and ritardo <= 5 and na.get("versione") == 2 else "ERRORE",
              f"ultimo mese {um} ({ritardo} mesi fa), file aggiornato {h:.0f} ore fa")


@prova("B Dati", "B3", "Ponte dei treni e dei voli acceso e dati presenti")
def b3():
    _, b = scarica(f"{FIREBASE}/treni/dati/ponte.json")
    ponte = json.loads(b)
    eta = (time.time() * 1000 - (ponte.get("ora") or 0)) / 60000
    esito("B Dati", "B3a", "Ponte del PC acceso (ultimo segnale meno di 10 minuti fa)", "OK" if eta < 10 else "ERRORE",
          f"ultimo segnale {eta:.0f} minuti fa, versione {ponte.get('versione')}, errori: {ponte.get('errori')}")
    for ramo, minimo in (("putignano", 1), ("bari", 1), ("aerei", 1), ("viaggi", 1)):
        _, b = scarica(f"{FIREBASE}/treni/dati/{ramo}.json?shallow=true")
        n = len(json.loads(b) or {})
        esito("B Dati", f"B3-{ramo}", f"Firebase treni/dati/{ramo} non vuoto", "OK" if n >= minimo else "ERRORE", f"{n} voci")
    _, b = scarica(f"{FIREBASE}/treni/dati/viaggi.json")
    viaggi = json.loads(b) or {}
    tot = sum(len(v.get("fermate") or []) for v in viaggi.values())
    con = sum(1 for v in viaggi.values() for f in (v.get("fermate") or []) if f.get("c"))
    perc = 100 * con / tot if tot else 0
    esito("B Dati", "B3c", "Fermate dei treni con posizione (per la cartina)", "OK" if perc >= 90 else "AVVISO", f"{con}/{tot} ({perc:.0f}%)")
    # fermate e orari di tutti i treni di Putignano (per la chat della ricerca): quanti treni e quante fermate
    _, b = scarica(f"{FIREBASE}/treni/dati/fermate.json")
    fer = json.loads(b) or {}
    treni = fer.get("treni") or {}
    n_fer = sum(len(t.get("f") or []) for t in treni.values())
    vecchie = (time.time() * 1000 - (fer.get("aggiornato") or 0)) / 3600000
    esito("B Dati", "B3d", "Fermate e orari di tutti i treni di Putignano (per la chat)",
          "OK" if len(treni) >= 10 and vecchie < 3 else "AVVISO", f"{len(treni)} treni, {n_fer} fermate, aggiornate {vecchie:.1f} ore fa")


@prova("B Dati", "B4", "Contatori e statistiche")
def b4():
    G = "B Dati"
    leggi = lambda p, q="": json.loads(scarica(f"{FIREBASE}/{p}.json{q}")[1])
    # B4a: il totale dei visitatori corrisponde ai dispositivi registrati
    totale = leggi("totale") or 0
    utenti = len(leggi("utenti", "?shallow=true") or {})
    esito(G, "B4a", "Contatore visitatori: totale uguale ai dispositivi registrati", "OK" if totale == utenti else "AVVISO",
          f"totale {totale}, dispositivi registrati {utenti}")
    # B4b: visitatori nelle ultime 24 ore (oggi o ieri)
    from datetime import timedelta
    oggi = datetime.now()
    n = sum(len(leggi(f"giorni/{(oggi - timedelta(days=d)):%Y-%m-%d}", "?shallow=true") or {}) for d in (0, 1))
    esito(G, "B4b", "Contatore visitatori: registrati oggi o ieri", "OK" if n else "ERRORE", f"{n} visitatori tra oggi e ieri")
    # B4c: tempi di permanenza: l'ultima sessione salvata è recente
    tempi = leggi("tempi") or {}
    sessioni = [x for x in tempi.values() if isinstance(x, dict)]
    ultima = max((x.get("t") or 0 for x in sessioni), default=0)
    ore = (time.time() * 1000 - ultima) / 3600000 if ultima else 999
    esito(G, "B4c", "Tempi di permanenza: sessioni salvate nelle ultime 48 ore", "OK" if ore < 48 else "ERRORE",
          f"ultima sessione {ore:.0f} ore fa, {len(sessioni)} sessioni in tutto")
    # B4d: i nomi dei servizi nel sito, nelle colonne delle statistiche e nei nomi vecchi da sommare
    index = (SERVIZI / "index.html").read_text(encoding="utf-8")
    nomi_sito = []
    for m in re.finditer(r'<details class="card sez[^"]*" id="sez-[a-z0-9-]+"([^>]*)>(.*?)</summary>', index, re.S):
        t = re.search(r'data-tempo="([^"]+)"', m.group(1))
        n_ = re.search(r'class="sez-nome"[^>]*>([^<]+)<', m.group(2))
        nomi_sito.append((t.group(1) if t else (n_.group(1) if n_ else "")).strip())
    import html as _html
    nomi_sito = [_html.unescape(x) for x in nomi_sito if x]
    colonne = leggi("tempi_colonne") or []
    mancano = [x for x in nomi_sito if x not in colonne]
    esito(G, "B4d", "Statistiche: ogni servizio del sito ha la sua colonna", "OK" if not mancano else "AVVISO",
          ("non ancora nelle colonne (si aggiungono alla prima visita dopo la pubblicazione): " + ", ".join(mancano)) if mancano else f"{len(colonne)} colonne")
    # B4e: i nomi vecchi (servizi rinominati) devono essere sommati ai nuovi in Tempi.py, Leggi.html e nell'app
    def rinominati(testo):
        m = re.search(r"RINOMINATI\s*=\s*(\{[^}]*\})", testo)
        return json.loads(m.group(1).replace("'", '"')) if m else {}
    fonti = {"Tempi.py": (SERVIZI / "Tempi.py").read_text(encoding="utf-8"),
             "Leggi.html": (SERVIZI / "Leggi.html").read_text(encoding="utf-8"), "index.html": index}
    tabelle = {k: rinominati(v) for k, v in fonti.items()}
    usati = {k for x in sessioni for k in (x.get("durate") or {})}
    noti = set(nomi_sito) | {"Inizio"}
    problemi = []
    for nome_file, tab in tabelle.items():
        orfani = sorted(n for n in usati if n not in noti and n not in tab)
        if orfani:
            problemi.append(f"{nome_file} non somma: {', '.join(orfani)}")
    diversi = len({json.dumps(t, sort_keys=True) for t in tabelle.values()}) > 1
    if diversi:
        problemi.append("le tabelle dei nomi vecchi (RINOMINATI) sono diverse tra Tempi.py, Leggi.html e index.html")
    esito(G, "B4e", "Statistiche: i tempi dei servizi rinominati si sommano ai nomi nuovi", "ERRORE" if problemi else "OK", " ; ".join(problemi))


# ------------------------------------------------------------------ C. sito online
@prova("C Online", "C1", "Sito online raggiungibile e uguale alla copia del PC")
def c1():
    stato, b = scarica(SITO + "index.html")
    locale = (SERVIZI / "index.html").read_bytes()
    norm = lambda x: x.replace(b"\r\n", b"\n").strip()
    # subito dopo la pubblicazione GitHub Pages impiega 1-2 minuti: si riprova fino a 4 minuti
    for _ in range(8 if DOPO_PUBBLICA else 0):
        if norm(b) == norm(locale):
            break
        time.sleep(30)
        stato, b = scarica(SITO + "index.html?v=" + str(int(time.time())))
    esito("C Online", "C1a", "Sito online raggiungibile", "OK" if stato == 200 else "ERRORE", stato)
    esito("C Online", "C1b", "Pagina online uguale a quella del PC (tutto pubblicato)", "OK" if norm(b) == norm(locale) else "AVVISO",
          "" if norm(b) == norm(locale) else "la copia del PC ha modifiche non ancora pubblicate (lanciare .Pubblica.bat)")


@prova("C Online", "C1c", "GitHub Pages ha pubblicato l'ultima versione")
def c1c():
    """pubblicato.txt (scritto da .Pubblica.bat a ogni pubblicazione) deve essere uguale online e sul PC.
    A volte GitHub Pages pubblica la versione precedente invece dell'ultima: dopo una pubblicazione (--dopo-pubblica)
    si aspetta fino a 4 minuti e, se serve, si chiede a GitHub di ripubblicare (un invio vuoto) e si riaspetta."""
    import subprocess
    f = SERVIZI / "pubblicato.txt"
    if not f.exists():
        esito("C Online", "C1c", "GitHub Pages ha pubblicato l'ultima versione", "AVVISO", "pubblicato.txt non c'è ancora (si crea alla prossima pubblicazione)")
        return
    locale = f.read_text(encoding="utf-8", errors="replace").strip()
    def online():
        try:
            return scarica(SITO + "pubblicato.txt?v=" + str(int(time.time())))[1].decode("utf-8", "replace").strip()
        except Exception:
            return ""
    def aspetta(minuti):
        for _ in range(int(minuti * 2)):
            if online() == locale:
                return True
            time.sleep(30)
        return online() == locale
    if online() == locale or (DOPO_PUBBLICA and aspetta(4)):
        esito("C Online", "C1c", "GitHub Pages ha pubblicato l'ultima versione", "OK", locale)
        return
    if not DOPO_PUBBLICA:
        esito("C Online", "C1c", "GitHub Pages ha pubblicato l'ultima versione", "AVVISO", f"online {online() or '?'}, sul PC {locale}: rilanciare .Pubblica.bat")
        return
    # ripubblicazione automatica: un invio vuoto fa ripartire GitHub Pages
    nascosto = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.run(["git", "commit", "--allow-empty", "-m", "Ripubblicazione: GitHub Pages era rimasto indietro"], cwd=str(SERVIZI), capture_output=True, creationflags=nascosto)
    r = subprocess.run(["git", "push", "origin", "main"], cwd=str(SERVIZI), capture_output=True, text=True, creationflags=nascosto)
    ok = r.returncode == 0 and aspetta(5)
    esito("C Online", "C1c", "GitHub Pages ha pubblicato l'ultima versione", "OK" if ok else "ERRORE",
          ("ripubblicato in automatico: " if ok else "anche dopo la ripubblicazione automatica il sito online è vecchio: ") + f"online {online() or '?'}, sul PC {locale}")


@prova("C Online", "C2", "File riservati NON pubblicati")
def c2():
    pubblici = []
    for nome in RISERVATI:
        try:
            stato, _ = scarica(SITO + nome.rstrip("/") + ("/" if nome.endswith("/") else ""), timeout=20)
            if stato == 200:
                pubblici.append(nome)
        except Exception:
            pass
    esito("C Online", "C2", "File riservati NON pubblicati (chiave dei treni, registri, copie)", "ERRORE" if pubblici else "OK", ", ".join(pubblici))


# ------------------------------------------------------------------ D. app nel browser
class ServerSilenzioso(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def avvia_server():
    gestore = functools.partial(ServerSilenzioso, directory=str(SERVIZI))
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), gestore)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/"


JS_ANALISI = r"""
(arg) => {
  const corpo = document.getElementById(arg.corpo) || document.body;
  const vis = (el) => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
                        return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  // i servizi dentro un riquadro (es. Esatto!) contano con il loro testo
  let testo = corpo.innerText || '';
  corpo.querySelectorAll('iframe').forEach(f => { try { testo += '\n' + (f.contentDocument.body.innerText || ''); } catch (e) { testo += '\n[riquadro esterno]'; } });
  const sospetti = arg.sospetti.filter(t => new RegExp('(^|[^A-Za-z])' + t.replace(/[\[\]]/g, '\\$&') + '([^A-Za-z]|$)').test(testo));
  const immagini = [...corpo.querySelectorAll('img')].filter(i => vis(i) && i.complete && i.naturalWidth === 0).map(i => i.getAttribute('src')).slice(0, 8);
  const W = document.documentElement.clientWidth;
  const fuori = [];
  corpo.querySelectorAll('*').forEach(el => {
    if (fuori.length >= 6 || !vis(el)) return;
    if (el.closest('.leaflet-container, .leaflet-pane, canvas, svg')) return;
    const r = el.getBoundingClientRect();
    if (r.right > W + 2 || r.left < -2) {
      let p = el.parentElement, scorre = false;
      while (p && p !== document.body) { const o = getComputedStyle(p).overflowX; if (o === 'auto' || o === 'scroll' || o === 'hidden') { scorre = true; break; } p = p.parentElement; }
      if (!scorre) fuori.push((el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (el.className && typeof el.className === 'string' ? '.' + el.className.split(' ')[0] : '')) + ' (' + Math.round(r.left) + '..' + Math.round(r.right) + ' su ' + W + ')');
    }
  });
  const sovrapposti = [];
  corpo.querySelectorAll('table').forEach(t => {
    if (!vis(t)) return;
    const th = t.querySelectorAll('thead tr:first-child th').length;
    if (!th) return;
    t.querySelectorAll('tbody td[colspan]').forEach(td => { if (td.colSpan > th && sovrapposti.length < 3) sovrapposti.push('colspan ' + td.colSpan + ' con ' + th + ' colonne'); });
  });
  const messaggi = (testo.match(/[^\n]*(non riesco|non è stato possibile|non disponibil[ei] al momento|si è verificato un errore|errore di caricamento)[^\n]*/gi) || []).slice(0, 4);
  const caricamento = (testo.match(/[^\n]*caricamento[^\n]*/gi) || []).slice(0, 3);
  return { lunghezza: testo.trim().length, sospetti, immagini, fuori, sovrapposti, messaggi, caricamento,
           scorreOrizz: document.documentElement.scrollWidth > W + 2 };
}
"""


def prova_browser(base, veloce):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        esito("D App", "D0", "Playwright installato", "ERRORE", "manca: python -m pip install playwright  e  python -m playwright install chromium")
        return
    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(channel="chrome", headless=True)
        except Exception:
            browser = pw.chromium.launch(headless=True)
        for disp, opz in (("telefono", dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True,
                                            user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")),
                          ("PC", dict(viewport={"width": 1366, "height": 900}))):
            if RAPIDO and disp == "PC":
                continue
            ctx = browser.new_context(locale="it-IT", timezone_id="Europe/Rome", service_workers="block", **opz)
            ctx.grant_permissions([], origin=base)
            try:
                prova_dispositivo(ctx, base, disp, veloce)
            except Exception as e:
                esito("D App", f"D-{disp}", f"Prove dell'app ({disp})", "ERRORE", f"interrotte: {type(e).__name__}: {e}")
            ctx.close()
        browser.close()


def prova_pdf(page, G, cod, descr, pulsante, errori_js, console_err, scelta=None):
    """Clic sul pulsante PDF; se compare la scelta (palestra) si sceglie 'scelta'. Si aspetta l'anteprima del PDF
    con almeno una pagina disegnata, poi la si chiude."""
    errori_js.clear(); console_err.clear()
    t1 = time.time()
    try:
        page.click(pulsante, timeout=5000)
        if scelta:
            page.wait_for_selector("#jf-scelta", timeout=10000)
            page.click(f"#jf-scelta button[data-s='{scelta}']", timeout=5000)
        page.wait_for_selector("#vista-pdf", timeout=60000)
        pagine = 0
        for _ in range(30):                       # le pagine (immagini) possono arrivare qualche secondo dopo
            # sul PC i PDF di più fogli si vedono nel visore PDF del browser (iframe): conta come anteprima riuscita
            pagine = page.eval_on_selector_all("#vista-pdf img, #vista-pdf canvas, #vista-pdf iframe.vp-iframe",
                                               "els => els.filter(i => i.tagName === 'IFRAME' ? !!i.src : i.tagName === 'CANVAS' ? i.width > 0 : (i.complete && i.naturalWidth > 0)).length")
            if pagine:
                break
            page.wait_for_timeout(500)
        dur = time.time() - t1
        fuori = page.evaluate("() => { const f = window.__puPdfFuori || []; window.__puPdfFuori = []; return f; }")   # parti del foglio oltre il bordo
        stato = "ERRORE" if errori_js or pagine == 0 or fuori else ("AVVISO" if dur > 30 else "OK")
        esito(G, cod, descr, stato, f"{dur:.1f} s, {pagine} pagine" + ("; ESCE DAL FOGLIO: " + ", ".join(fuori) if fuori else "") + ("; " + " | ".join(errori_js[:3]) if errori_js else "")
              + ("; console: " + " | ".join(console_err[:2]) if console_err else ""))
        page.click("#vista-pdf .vp-esci", timeout=5000)
        page.wait_for_selector("#vista-pdf", state="detached", timeout=10000)
    except Exception as e:
        esito(G, cod, descr, "ERRORE", f"il PDF non si è aperto ({type(e).__name__})" +
              ("; " + " | ".join((errori_js + console_err)[:3]) if errori_js or console_err else ""))
        page.keyboard.press("Escape")
        page.wait_for_timeout(500)
        page.evaluate("() => { const v = document.getElementById('vista-pdf'); if (v) v.remove(); const j = document.getElementById('jf-scelta'); if (j) j.remove(); }")


def prova_dispositivo(ctx, base, disp, veloce):
    G = f"D App ({disp})"
    page = ctx.new_page()
    errori_js, console_err, richieste_ko = [], [], []
    page.on("pageerror", lambda e: errori_js.append(str(e)[:300]))
    # gli errori di rete dei siti esterni si vedono già nei messaggi della videata: in console si tengono gli altri
    page.on("console", lambda m: console_err.append(m.text[:300]) if m.type == "error" and "Failed to load resource" not in m.text else None)
    page.on("requestfailed", lambda r: richieste_ko.append(f"{r.url[:120]} ({r.failure})") if r.url.startswith(base) else None)
    page.on("response", lambda r: richieste_ko.append(f"{r.url[:120]} (HTTP {r.status})") if r.url.startswith(base) and r.status >= 400 else None)
    page.on("dialog", lambda d: (console_err.append("finestra di avviso: " + d.message[:200]), d.dismiss()))
    page.on("popup", lambda p: p.close())

    t0 = time.time()
    page.goto(base + "?test", wait_until="load", timeout=60000)
    page.wait_for_timeout(4000)
    esito(G, f"D1-{disp}", "Prima videata caricata senza errori JavaScript", "ERRORE" if errori_js else "OK",
          f"{time.time() - t0:.1f} s" + ("; " + " | ".join(errori_js[:5]) if errori_js else ""))
    esito(G, f"D1b-{disp}", "Nessun file mancante (404) sul sito", "ERRORE" if richieste_ko else "OK", " | ".join(sorted(set(richieste_ko))[:8]))
    sezioni = page.eval_on_selector_all("main details.sez", "els => els.map(d => [d.id, (d.querySelector('.sez-nome')||{}).textContent || d.id])")
    esito(G, f"D2-{disp}", "Servizi presenti nella pagina", "OK" if len(sezioni) >= 20 else "ERRORE", f"{len(sezioni)} servizi")
    aree = page.eval_on_selector_all(".area-card", "els => els.length")
    esito(G, f"D2b-{disp}", "Riquadri delle aree presenti", "OK" if aree >= 5 else "AVVISO", f"{aree} riquadri")
    # ricerca letterale (per ora visibile solo al gestore con il tasto QRCode)
    try:
        prove_cerca = {"farmacia": "Farmacie", "defibrillatore": "Defibrillatori", "carabinieri": "Emergenze"}
        mancano = []
        for q, atteso in prove_cerca.items():
            r = page.evaluate("q => window.__puCerca ? window.__puCerca(q) : null", q)
            if r is None:
                mancano.append("funzione __puCerca assente"); break
            if not any(atteso in x for x in r):
                mancano.append(f"'{q}' non trova {atteso}")
        errata = page.evaluate("q => window.__puCerca(q)", "mlano")
        corta = page.evaluate("q => window.__puCerca(q)", "mi")
        if errata:
            mancano.append("'mlano' è stato corretto o ha prodotto risultati")
        if corta:
            mancano.append("la ricerca parte prima del terzo carattere")
        esito(G, f"D2c-{disp}", "Ricerca letterale dal terzo carattere, senza correzioni", "ERRORE" if mancano else "OK", " | ".join(mancano))
        # Gli archivi di tutti i servizi devono essere disponibili alla ricerca.
        n = page.evaluate("async () => window.__puSchede ? await window.__puSchede() : 0")
        esito(G, f"D2e-{disp}", "Archivi disponibili alla ricerca", "ERRORE" if n < 300 else "OK", f"{n} schede")
        # Segnala i servizi che non forniscono alcun contenuto indicizzabile.
        cop = page.evaluate("async () => window.__puCopertura ? await window.__puCopertura() : null") or {}
        strumenti = {"sez-parcheggio", "sez-esatto", "sez-contatti", "sez-suggerimenti", "sez-impostazioni", "sez-statistiche"}
        vuoti = [v["nome"] for k, v in cop.items() if k not in strumenti and v["schede"] + v["voci"] == 0]
        totale = sum(v["schede"] + v["voci"] for v in cop.values())
        esito(G, f"D2f-{disp}", "Copertura dei dati ricercabili per servizio", "ERRORE" if not cop else ("AVVISO" if vuoti else "OK"),
              (f"senza informazioni: {', '.join(vuoti)} | " if vuoti else "") + f"{totale} informazioni da {len(cop) - len(vuoti)} servizi")
    except Exception as e:
        esito(G, f"D2c-{disp}", "Ricerca letterale dal terzo carattere, senza correzioni", "ERRORE", str(e)[:200])
    # pagina per la TV di casa (?tv=1): 10 riquadri, tutti con i dati e senza testo tagliato
    if disp == "telefono":
        tv = None
        try:
            tv = ctx.new_page()
            tv.set_viewport_size({"width": 1920, "height": 1080})
            tv.goto(base + "?tv=1&anteprima=1#test", wait_until="load", timeout=60000)
            tv.wait_for_function("(document.getElementById('tv-piede') || {}).textContent", timeout=60000)
            tv.wait_for_timeout(1000)
            quadri = tv.evaluate("""() => [...document.querySelectorAll('#tv-griglia > [data-u]')].map(b => { const x = b.lastElementChild;
                return { k: b.dataset.u, vuoto: !x.innerText.trim() || /Dati non disponibili/.test(x.innerText), fuori: x.scrollHeight > x.clientHeight + 3 }; })""")
            male = [f"{q['k']}: " + ("senza dati" if q["vuoto"] else "testo tagliato") for q in quadri if q["vuoto"] or q["fuori"]]
            esito(G, "D2t", "Pagina per la TV di casa: 10 riquadri con i dati", "ERRORE" if len(quadri) != 10 else ("AVVISO" if male else "OK"), f"{len(quadri)} riquadri" + ("; " + " | ".join(male) if male else ""))
        except Exception as e:
            esito(G, "D2t", "Pagina per la TV di casa: 10 riquadri con i dati", "ERRORE", str(e)[:200])
        finally:
            if tv:
                tv.close()
    # regole: "frase esatta", @(una o l'altra), -esclusa
    try:
        conti = lambda q: page.evaluate("async q => window.__puCercaConti ? await window.__puCercaConti(q) : []", q) or []
        nomi = lambda q: {x["nome"] for x in conti(q)}
        errori_r = []
        frase, frase_inv = nomi('"via roma"'), nomi('"roma via"')
        if not frase: errori_r.append('"via roma" non trova nulla')
        if frase_inv: errori_r.append('"roma via" trova ' + ", ".join(sorted(frase_inv)))
        o, n, t, oe = nomi("@(noci turi)"), nomi("noci"), nomi("turi"), nomi("@(noci turi) -castellana")
        if o != (n | t): errori_r.append("@(noci turi) diverso da noci + turi")
        # treni e voli: l'esclusione vale corsa per corsa (un treno per Turi via Casamassima resta), quindi non si confrontano
        corse = {x["nome"] for x in conti("@(noci turi) -castellana") if (x.get("destinazione") or {}).get("treni")}
        if not oe <= o or (nomi("castellana") & oe) - corse: errori_r.append("@(noci turi) -castellana non esclude Castellana")
        esito(G, f"D2h-{disp}", 'Regole della ricerca: "frase", @(una altra), -esclusa', "ERRORE" if errori_r else "OK", " | ".join(errori_r))
    except Exception as e:
        esito(G, f"D2h-{disp}", 'Regole della ricerca: "frase", @(una altra), -esclusa', "ERRORE", str(e)[:200])
    # il numero sul pulsante di ogni servizio trovato deve essere uguale alle parole evidenziate aprendo il servizio
    try:
        diversi, provati = [], 0
        for q in ["putignano", "via", "farmacia", "ospedale", "dicembre"]:
            for x in page.evaluate("async q => window.__puCercaConti ? await window.__puCercaConti(q) : []", q) or []:
                if x["conteggio"] is None or x["conteggio"] <= 0:
                    continue   # "nei dati" e "dal vivo" non hanno un numero da confrontare
                page.evaluate("([q, x]) => window.__puApriCerca(q, x)", [q, x])
                page.wait_for_timeout(900)
                # treni: il numero è quello dei treni (righe gialle) che contengono la parola, anche tra le fermate
                treni = bool((x.get("destinazione") or {}).get("treni"))
                ev = page.evaluate("() => window.__puRigheGialle()" if treni else "() => window.__puEvidenziate()")
                if treni and ev != x["conteggio"]:
                    # treni e voli sono in diretta: aprendo il servizio il tabellone si aggiorna e una corsa può entrare
                    # o uscire. Si ricontano con i dati appena caricati, nella videata aperta, e si confronta di nuovo.
                    ora = [y for y in (page.evaluate("async q => await window.__puCercaConti(q)", q) or [])
                           if y["sez"] == x["sez"] and (y.get("destinazione") or {}).get("tipo") == (x.get("destinazione") or {}).get("tipo")]
                    if ora:
                        x["conteggio"] = ora[0]["conteggio"]
                        ev = page.evaluate("() => window.__puRigheGialle()")
                page.evaluate("() => window.__puVista.chiudi()")
                page.wait_for_timeout(200)
                provati += 1
                if ev != x["conteggio"]:
                    diversi.append(f"'{q}' {x['nome']}: pulsante {x['conteggio']}, evidenziate {ev}")
        esito(G, f"D2g-{disp}", "Ricerca: numero sul pulsante = parole evidenziate nel servizio",
              "ERRORE" if diversi or not provati else "OK", " | ".join(diversi[:6]) if diversi else f"{provati} pulsanti verificati")
    except Exception as e:
        esito(G, f"D2g-{disp}", "Ricerca: numero sul pulsante = parole evidenziate nel servizio", "ERRORE", str(e)[:200])

    for sid, nome in sezioni:
        errori_js.clear(); console_err.clear(); richieste_ko.clear()
        codice = f"D3-{disp}-{sid}"
        try:
            page.evaluate("id => window.__puVista.apri(document.getElementById(id))", sid)
            page.wait_for_timeout((2000 if sid not in ESTERNI else 4000) if RAPIDO else (5000 if sid not in ESTERNI else 9000))
            a = page.evaluate(JS_ANALISI, {"corpo": "vs-corpo", "sospetti": TESTI_SOSPETTI})
            problemi, avvisi = [], []
            if errori_js:
                problemi.append("errori JavaScript: " + " | ".join(errori_js[:3]))
            if a["sospetti"]:
                problemi.append("testo sospetto: " + ", ".join(a["sospetti"]))
            if a["immagini"]:
                problemi.append("immagini rotte: " + ", ".join(a["immagini"]))
            if a["sovrapposti"]:
                problemi.append("tabella: " + ", ".join(a["sovrapposti"]))
            if richieste_ko:
                problemi.append("file mancanti: " + " | ".join(sorted(set(richieste_ko))[:4]))
            if a["lunghezza"] < 40 and sid != "sez-rosticcerie":
                problemi.append(f"videata quasi vuota ({a['lunghezza']} caratteri)")
            if a["fuori"] or a["scorreOrizz"]:
                avvisi.append("contenuto oltre il bordo: " + ", ".join(a["fuori"][:4]) + (" (la pagina scorre in orizzontale)" if a["scorreOrizz"] else ""))
            if a["messaggi"]:
                avvisi.append("messaggi: " + " | ".join(m.strip()[:90] for m in a["messaggi"]))
            if a["caricamento"]:
                avvisi.append("ancora in caricamento: " + " | ".join(m.strip()[:60] for m in a["caricamento"]))
            if console_err:
                avvisi.append("console: " + " | ".join(console_err[:3]))
            stato = "ERRORE" if problemi and sid not in ESTERNI else ("AVVISO" if problemi or avvisi else "OK")
            esito(G, codice, f"{nome}: apertura e contenuto", stato, " ; ".join(problemi + avvisi))
        except Exception as e:
            esito(G, codice, f"{nome}: apertura e contenuto", "ERRORE", f"{type(e).__name__}: {e}")
            continue

        if not veloce:
            visibile = page.evaluate("() => { const b = document.getElementById('vs-pdf'); return !!b && !b.hidden && getComputedStyle(b).display !== 'none' && !b.disabled; }")
            if not visibile:
                esito(G, f"D4-{disp}-{sid}", f"{nome}: PDF della videata", "OK", "pulsante PDF non previsto qui")
            elif sid == "sez-joyfit":          # la palestra chiede quale PDF: si provano tutte le scelte
                for scelta, etichetta in (("giorno", "Giorno"), ("settimana", "Settimana"), ("istruttori", "Istruttori")):
                    prova_pdf(page, G, f"D4-{disp}-{sid}-{scelta}", f"{nome}: PDF {etichetta}", "#vs-pdf", errori_js, console_err, scelta)
            else:
                prova_pdf(page, G, f"D4-{disp}-{sid}", f"{nome}: PDF della videata", "#vs-pdf", errori_js, console_err)
        page.evaluate("() => window.__puVista.chiudi()")
        page.wait_for_timeout(300)

    if not veloce and disp == "PC":      # volantini della prima videata: creati e mostrati
        page.evaluate("() => { window.showDirectoryPicker = undefined; }")      # senza finestra per scegliere la cartella: li scarica
        prova_pdf(page, G, f"D4-{disp}-volantini", "Prima videata: volantini", "#btn-pdf", errori_js, console_err)

    if RAPIDO:   # frecce, link diretti, treni e voli solo nel controllo completo
        page.close()
        return
    # frecce avanti / indietro: per ogni area si apre il primo servizio e con › si devono vedere tutti i suoi servizi
    try:
        page.goto(base + "?test", wait_until="load", timeout=60000)
        page.wait_for_timeout(2500)
        n_aree = page.eval_on_selector_all(".area-card", "els => els.length")
        problemi, giri = [], 0
        for i in range(n_aree):
            page.evaluate("i => document.querySelectorAll('.area-card')[i].click()", i)
            page.wait_for_timeout(600)
            attesi = page.evaluate("""() => Array.from(document.querySelectorAll('main details.sez:not(.cerca-nascosto):not(.area-fuori)'))
                                      .map(d => ((d.querySelector('.sez-nome') || {}).textContent || d.id).trim())""")
            if not attesi:
                problemi.append(f"area {i + 1}: nessun servizio")
                continue
            page.evaluate("() => window.__puVista.apri(document.querySelector('main details.sez:not(.cerca-nascosto):not(.area-fuori)'))")
            page.wait_for_timeout(500)
            visti = []
            for _ in range(len(attesi) + 1):
                if page.evaluate("() => document.getElementById('vista-sezione').classList.contains('nascosto')"):
                    break
                t = page.inner_text("#vs-titolo").strip()
                if visti and t == visti[0]:
                    break
                visti.append(t)
                page.click("#vs-succ", timeout=5000)
                page.wait_for_timeout(400)
            mancano = [n for n in attesi if n not in visti]
            if mancano:
                problemi.append(f"area {i + 1}: non raggiunti {', '.join(mancano)}")
            giri += 1
            page.evaluate("() => window.__puVista.chiudi()")
            page.wait_for_timeout(300)
            page.evaluate("() => { const b = document.querySelector('.area-indietro'); if (b) b.click(); }")
            page.wait_for_timeout(300)
        esito(G, f"D5-{disp}", "Frecce ›: in ogni area si passa per tutti i servizi", "AVVISO" if problemi or not giri else "OK",
              f"{giri} aree provate" + ("; " + " ; ".join(problemi) if problemi else ""))
    except Exception as e:
        esito(G, f"D5-{disp}", "Frecce ›: in ogni area si passa per tutti i servizi", "ERRORE", f"{type(e).__name__}: {str(e)[:300]}")

    # link diretto a un servizio
    for chiesta, attesa in (("?test&m=farmacie", "Farmaci"), ("?test&m=meteo", "Meteo")):
        try:
            page.goto(base + chiesta, wait_until="load", timeout=60000)
            page.wait_for_timeout(2500)
            tit = page.inner_text("#vs-titolo").strip()
            esito(G, f"D6-{disp}-{chiesta}", f"Link diretto {chiesta} apre il servizio", "OK" if attesa.lower() in tit.lower() else "ERRORE", f"titolo: '{tit}'")
        except Exception as e:
            esito(G, f"D6-{disp}-{chiesta}", f"Link diretto {chiesta} apre il servizio", "ERRORE", f"{type(e).__name__}: {e}")

    # treni: "Segui il treno" dal primo treno del tabellone, con cartina e PDF
    for sid, pre in (("sez-treni", "tr"), ("sez-trenibari", "tb")):
        try:
            page.goto(base + "?test", wait_until="load", timeout=60000)
            page.wait_for_timeout(2000)
            errori_js.clear()
            page.evaluate("id => window.__puVista.apri(document.getElementById(id))", sid)
            page.wait_for_selector(f"#{pre}-voli tr:not(.giorno) td.ora", timeout=30000)
            page.click(f"#{pre}-voli tr:not(.giorno):not(.passato)", timeout=5000)
            page.wait_for_selector("#segui-ov:not([hidden]) #segui-fermate li", timeout=30000)
            page.wait_for_timeout(3000)
            info = page.evaluate("""() => ({ fermate: document.querySelectorAll('#segui-fermate li:not(.segui-treno)').length,
                mappa: !document.getElementById('segui-mappa').hidden && !!document.querySelector('#segui-mappa .leaflet-tile-loaded'),
                pdf: !document.getElementById('segui-pdf').hidden, titolo: document.getElementById('segui-titolo').textContent })""")
            stato = "OK" if info["fermate"] >= 2 and not errori_js else "ERRORE"
            esito(G, f"D7-{disp}-{sid}", f"{sid}: Segui il treno ({info['titolo']})", stato,
                  f"{info['fermate']} fermate, cartina {'sì' if info['mappa'] else 'NO'}, PDF {'sì' if info['pdf'] else 'NO'}" + ("; " + " | ".join(errori_js[:3]) if errori_js else ""))
            if not info["mappa"]:
                esito(G, f"D7m-{disp}-{sid}", f"{sid}: cartina del treno visibile", "AVVISO", "cartina assente (posizioni delle stazioni mancanti?)")
            if info["pdf"] and not veloce:
                prova_pdf(page, G, f"D7p-{disp}-{sid}", f"{sid}: PDF del treno", "#segui-pdf", errori_js, console_err)
            page.keyboard.press("Escape")
            page.wait_for_timeout(500)
            aperto = page.evaluate("() => !document.getElementById('segui-ov').hidden")
            esito(G, f"D7e-{disp}-{sid}", f"{sid}: ESC chiude il pannello del treno", "ERRORE" if aperto else "OK")
        except Exception as e:
            esito(G, f"D7-{disp}-{sid}", f"{sid}: Segui il treno", "ERRORE", f"{type(e).__name__}: {str(e)[:300]}")

    # aeroporto: dettaglio del primo volo, cartina e PDF
    try:
        page.goto(base + "?test", wait_until="load", timeout=60000)
        page.wait_for_timeout(2000)
        errori_js.clear()
        page.evaluate("() => window.__puVista.apri(document.getElementById('sez-aeroporto'))")
        try:
            page.wait_for_selector("#ae-voli tr:not(.giorno) td.ora", timeout=45000)
        except Exception:
            # il sito di Aeroporti di Puglia a volte non risponde o manda un elenco vuoto per qualche secondo:
            # prima di segnalare si riprova una volta con "Aggiorna" e si aspetta ancora
            try:
                page.evaluate("() => document.getElementById('ae-aggiorna').click()")
                page.wait_for_selector("#ae-voli tr:not(.giorno) td.ora", timeout=40000)
            except Exception:
                pass
        if not page.query_selector("#ae-voli tr:not(.giorno) td.ora"):
            testo = page.inner_text("#ae-voli")[:160]
            esterno = "non riesco" in testo.lower()
            esito(G, f"D8-{disp}", "Aerei-Bari: dettaglio del volo", "AVVISO" if esterno else "ERRORE",
                  ("il sito di Aeroporti di Puglia non ha risposto: " if esterno else "nessun volo nel tabellone: ") + testo)
            raise StopIteration
        page.click("#ae-voli tr:not(.giorno)", timeout=5000)
        page.wait_for_selector("#volo-ov:not([hidden])", timeout=20000)
        page.wait_for_timeout(3000)
        info = page.evaluate("""() => ({ titolo: document.getElementById('volo-titolo').textContent,
            stato: document.getElementById('volo-stato').textContent, pdf: !document.getElementById('volo-pdf').hidden })""")
        esito(G, f"D8-{disp}", f"Aerei-Bari: dettaglio del volo ({info['titolo']})", "ERRORE" if errori_js else "OK",
              info["stato"][:120] + ("; " + " | ".join(errori_js[:3]) if errori_js else ""))
        if info["pdf"] and not veloce:
            prova_pdf(page, G, f"D8p-{disp}", "Aerei-Bari: PDF del volo", "#volo-pdf", errori_js, console_err)
        page.keyboard.press("Escape")
        page.wait_for_timeout(500)
        aperto = page.evaluate("() => !document.getElementById('volo-ov').hidden")
        esito(G, f"D8e-{disp}", "Aerei-Bari: ESC chiude il dettaglio del volo", "ERRORE" if aperto else "OK")
    except StopIteration:
        pass
    except Exception as e:
        esito(G, f"D8-{disp}", "Aerei-Bari: dettaglio del volo", "ERRORE", f"{type(e).__name__}: {str(e)[:300]}")
    page.close()


# ------------------------------------------------------------------ E. Giulia
@prova("E Giulia", "G0", "Prove di Giulia")
def prova_giulia():
    """Le prove stanno in Prove-Giulia.py (si possono lanciare anche da sole, con .Prove-Giulia.bat)"""
    import importlib.util
    spec = importlib.util.spec_from_file_location("prove_giulia", SERVIZI / "Prove-Giulia.py")
    giulia = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(giulia)
    for codice, descrizione, bene, dettaglio in giulia.fai_prove(racconta=lambda t: None):
        esito("E Giulia", codice, descrizione, "OK" if bene else "ERRORE", dettaglio)


# ------------------------------------------------------------------ rapporto
def confronta(prima):
    vecchi = {r["codice"]: r for r in prima}
    nuovi = {r["codice"]: r for r in risultati}
    peso = {"OK": 0, "AVVISO": 1, "ERRORE": 2}
    peggiorati = [r for c, r in nuovi.items() if c in vecchi and peso[r["stato"]] > peso[vecchi[c]["stato"]]]
    migliorati = [r for c, r in nuovi.items() if c in vecchi and peso[r["stato"]] < peso[vecchi[c]["stato"]]]
    spariti = [r for c, r in vecchi.items() if c not in nuovi]
    return peggiorati, migliorati, spariti, vecchi


def rapporto(nome, prec_nome, prima, durata, base):
    conta = {s: sum(1 for r in risultati if r["stato"] == s) for s in ("OK", "AVVISO", "ERRORE")}
    col = {"OK": "#15803d", "AVVISO": "#b45309", "ERRORE": "#b91c1c"}
    righe = []
    if prima is not None:
        pegg, migl, spar, vecchi = confronta(prima)
        righe.append(f"<h2>Confronto con il controllo precedente ({escape(prec_nome)})</h2>")
        righe.append(f"<p><b style='color:#b91c1c'>Regressioni (peggiorati): {len(pegg)}</b> · "
                     f"<b style='color:#15803d'>Migliorati: {len(migl)}</b> · Controlli non più presenti: {len(spar)}</p>")
        for titolo, lista in (("Regressioni", pegg), ("Migliorati", migl)):
            if lista:
                righe.append(f"<h3>{titolo}</h3><ul>" + "".join(
                    f"<li><b>{escape(r['codice'])}</b> {escape(r['descrizione'])}: {vecchi[r['codice']]['stato']} → "
                    f"<b style='color:{col[r['stato']]}'>{r['stato']}</b> <small>{escape(r['dettaglio'])}</small></li>" for r in lista) + "</ul>")
    tab = "".join(f"<tr><td>{escape(r['gruppo'])}</td><td>{escape(r['codice'])}</td><td>{escape(r['descrizione'])}</td>"
                  f"<td style='color:{col[r['stato']]};font-weight:800'>{r['stato']}</td><td>{escape(r['dettaglio'])}</td></tr>"
                  for r in sorted(risultati, key=lambda r: ({'ERRORE': 0, 'AVVISO': 1, 'OK': 2}[r['stato']], r['gruppo'], r['codice'])))
    html = f"""<!DOCTYPE html><html lang="it"><head><meta charset="utf-8"><title>Controllo Putignano Utile {escape(nome)}</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;margin:20px;color:#0f172a}} table{{border-collapse:collapse;width:100%;font-size:13px}}
td,th{{border:1px solid #cbd5e1;padding:5px 7px;vertical-align:top;text-align:left}} th{{background:#1e3a8a;color:#fff}}
tr:nth-child(even){{background:#f8fafc}} h1{{color:#1e3a8a}} .rias b{{font-size:20px;margin-right:18px}}</style></head><body>
<h1>Controllo {'rapido ' if RAPIDO else ''}di Putignano Utile — {datetime.now():%d/%m/%Y %H:%M}</h1>
{'<p><b>Controllo rapido</b>: senza PDF, senza PC, senza prove lunghe e senza sito online. Quello completo: <code>.Controllo-Putignano.bat completo</code>.</p>' if RAPIDO else ''}
<p>App provata: {escape(base or 'solo file')} · durata {durata:.0f} s</p>
<p class="rias"><b style="color:#15803d">OK {conta['OK']}</b><b style="color:#b45309">Avvisi {conta['AVVISO']}</b><b style="color:#b91c1c">Errori {conta['ERRORE']}</b></p>
{''.join(righe)}<h2>Tutti i controlli</h2><table><tr><th>Gruppo</th><th>Codice</th><th>Controllo</th><th>Esito</th><th>Dettaglio</th></tr>{tab}</table></body></html>"""
    return html, conta


RAPIDO = False   # controllo rapido (.Controllo-Putignano.bat senza parametri): vedi main()


def main():
    ap = argparse.ArgumentParser(description="Controllo completo di Putignano Utile")
    ap.add_argument("--online", action="store_true", help="prova il sito pubblicato invece della copia del PC")
    ap.add_argument("--solo-file", action="store_true", help="solo controlli su file, dati e sito (senza browser)")
    ap.add_argument("--veloce", action="store_true", help="senza i PDF dei servizi")
    ap.add_argument("--registro", metavar="FILE",
                    help="scrive tutti i messaggi in questo file (per i lanci senza finestra, es. da .Pubblica.bat)")
    ap.add_argument("--rapido", action="store_true",
                    help="circa 3 minuti: file e dati locali, app solo come telefono, senza PDF né prove lunghe (frecce, link, treni, voli)")
    ap.add_argument("--dopo-pubblica", action="store_true",
                    help="lanciato da .Pubblica.bat: aspetta che il sito online si aggiorni e non apre il rapporto")
    opz = ap.parse_args()
    if opz.registro:   # lanciato senza finestra: i messaggi vanno nel file
        CONTROLLI.mkdir(exist_ok=True)
        sys.stdout = sys.stderr = open(opz.registro, "w", encoding="utf-8", buffering=1)
    global DOPO_PUBBLICA, RAPIDO
    DOPO_PUBBLICA = opz.dopo_pubblica
    RAPIDO = opz.rapido
    prefisso = "rapido" if RAPIDO else "controllo"   # i rapidi si confrontano solo con i rapidi
    inizio = time.time()
    CONTROLLI.mkdir(exist_ok=True)
    print(f"Controllo {'RAPIDO ' if RAPIDO else ''}di Putignano Utile - {datetime.now():%d/%m/%Y %H:%M}\n" + "=" * 50, flush=True)
    # nel rapido si saltano le prove lente (immagini Facebook, copertura con Crea-Utile-db, contatori online)
    # e quelle sul sito online, che prima di .Pubblica.bat segnalerebbero sempre "modifiche non pubblicate"
    controlli_file = (a1, a2, a3, a4, a5, a6, a8, b1, b2, b3) if RAPIDO else (a1, a2, a3, a4, a5, a6, a7, a8, a9, b1, b2, b3, b4, c1, c1c, c2)
    for f in controlli_file:
        f()
    base = None
    if not opz.solo_file:
        srv = None
        if opz.online:
            base = SITO
        else:
            srv, base = avvia_server()
        print(f"\nProve dell'app su {base} " + ("(solo telefono, circa un minuto)..." if RAPIDO else "(telefono e PC): qualche minuto..."), flush=True)
        prova_browser(base, opz.veloce or RAPIDO)
        if srv:
            srv.shutdown()
        if not opz.online:
            print("\nProve di Giulia (un minuto e mezzo)...", flush=True)
            prova_giulia()
    durata = time.time() - inizio
    precedenti = sorted(CONTROLLI.glob(f"{prefisso}_*.json"))
    prima, prec_nome = None, ""
    if precedenti:
        try:
            prima = json.loads(precedenti[-1].read_text(encoding="utf-8"))["risultati"]
            prec_nome = precedenti[-1].stem.replace(f"{prefisso}_", "")
        except Exception:
            prima = None
    nome = f"{datetime.now():%Y-%m-%d_%H%M}"
    (CONTROLLI / f"{prefisso}_{nome}.json").write_text(json.dumps({"data": nome, "base": base, "risultati": risultati}, ensure_ascii=False, indent=1), encoding="utf-8")
    html, conta = rapporto(nome, prec_nome, prima, durata, base)
    (CONTROLLI / f"{prefisso}_{nome}.html").write_text(html, encoding="utf-8")
    (CONTROLLI / "ultimo.html").write_text(html, encoding="utf-8")
    print("\n" + "=" * 50)
    print(f"OK {conta['OK']} · avvisi {conta['AVVISO']} · errori {conta['ERRORE']}   ({durata:.0f} s)")
    if prima is not None:
        pegg, migl, _, _ = confronta(prima)
        print(f"Rispetto al controllo del {prec_nome}: {len(pegg)} regressioni, {len(migl)} miglioramenti")
        for r in pegg:
            print(f"  REGRESSIONE {r['codice']}: {r['descrizione']} -> {r['stato']}")
    print(f"Rapporto: {CONTROLLI / 'ultimo.html'}")
    # dopo una pubblicazione (in sottofondo) il rapporto si apre da solo solo se ci sono errori
    if not opz.dopo_pubblica or conta["ERRORE"]:
        try:
            os.startfile(str(CONTROLLI / "ultimo.html"))
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
