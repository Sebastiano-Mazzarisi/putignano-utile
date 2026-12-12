#!/usr/bin/env python3
"""Crea Utile-db.txt con tutti i testi ricercabili di Putignano Utile.

Lo script usa due fonti complementari:
1. le videate dell'app, aperte in un browser locale (testi statici e calcolati);
2. tutti i campi degli archivi JSON, mantenendo il percorso di ogni valore.

Se Playwright/Chrome non sono disponibili, gli archivi JSON e i testi statici
vengono comunque raccolti. Il file viene scritto prima in un file temporaneo e
poi sostituito, così un errore non lascia mai un database a metà.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import tempfile
import threading
import time
from collections import OrderedDict
from datetime import datetime
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Iterable


BASE = Path(__file__).resolve().parent
INDEX = BASE / "index.html"
OUTPUT = BASE / "Utile-db.txt"
COPERTURA_TXT = BASE / "Utile-db-copertura.txt"
COPERTURA_JSON = BASE / "Utile-db-copertura.json"
# parole che la chat della ricerca sa trovare, servizio per servizio (lette dall'app aperta nel browser)
VOCABOLARIO: dict[str, set[str]] = {}
# servizi che sono strumenti (non hanno informazioni da cercare): si mostrano ma non contano nella copertura
STRUMENTI = {"sez-parcheggio", "sez-esatto", "sez-contatti", "sez-suggerimenti", "sez-impostazioni", "sez-statistiche"}
LOCK_FILE = Path(tempfile.gettempdir()) / "Putignano-Utile-db.lock"

AREA_NOMI = {
    "salute": "Salute ed emergenze",
    "civici": "Servizi civici",
    "mobilita": "Mobilità e acquisti",
    "tempo": "Tempo libero",
    "strumenti": "Strumenti",
}

# Ogni percorso è associato al servizio che lo mostra. Le chiavi non elencate
# non vengono perse: finiscono nella sezione "Informazioni generali".
JSON_ROUTES: dict[str, dict[str, str]] = {
    "dati.json": {
        "carburanti": "sez-carburanti",
        "notizie": "sez-notizie",
        "farmacie": "sez-farmacia",
        "joyfit": "sez-joyfit",
        "allerta": "sez-meteo",
        "defibrillatori": "sez-defibrillatori",
    },
    "medici.json": {
        "medici": "sez-medici",
        "pediatri": "sez-pediatri",
        "scap": "sez-pediatri",
    },
    "veterinari.json": {"veterinari": "sez-veterinari"},
    "ambulanze.json": {"associazioni": "sez-ambulanze"},
    "agenzie-funebri.json": {
        "agenzie": "sez-decessi",
        "portali": "sez-decessi",
    },
    "supermercati.json": {"supermercati": "sez-supermercati"},
    "defibrillatori.json": {"postazioni": "sez-defibrillatori"},
    "elettrico.json": {"colonnine": "sez-carburanti", "note": "sez-carburanti"},
    "decessi.json": {"decessi": "sez-decessi", "errori_fonti": "sez-decessi"},
    "eventi-carnevale.json": {"eventi": "sez-carnevale"},
    "tv.json": {"canali": "sez-tv"},
}


def pulisci(testo: Any) -> str:
    """Normalizza spazi e caratteri invisibili senza cambiare il contenuto."""
    s = html.unescape(str(testo)).replace("\u00a0", " ").replace("\u200b", "")
    return re.sub(r"[ \t\f\v]+", " ", s).strip()


def unici(righe: Iterable[str]) -> list[str]:
    viste: set[str] = set()
    risultato: list[str] = []
    for riga in righe:
        riga = pulisci(riga)
        if not riga or riga in viste:
            continue
        viste.add(riga)
        risultato.append(riga)
    return risultato


class SectionParser(HTMLParser):
    """Estrae i testi statici dei <details class="... sez ...">."""

    ATTR_TESTUALI = {"alt", "title", "placeholder", "aria-label", "href"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.skip_depth = 0
        self.sections: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self.current: str | None = None
        self.details_depth = 0
        self.current_details_depth = 0

    def handle_starttag(self, tag: str, attrs_list: list[tuple[str, str | None]]) -> None:
        attrs = dict(attrs_list)
        self.stack.append(tag)
        if tag == "details":
            self.details_depth += 1
        if self.current is None and tag == "details":
            classi = set((attrs.get("class") or "").split())
            sid = attrs.get("id") or ""
            if "sez" in classi and sid.startswith("sez-"):
                self.current = sid
                self.current_details_depth = self.details_depth
                self.sections[sid] = {
                    "id": sid,
                    "area": attrs.get("data-area", ""),
                    "tempo": attrs.get("data-tempo", ""),
                    "lines": [],
                }
        if tag in {"script", "style", "svg", "template", "noscript"}:
            self.skip_depth += 1
        if self.current and not self.skip_depth:
            for nome, valore in attrs_list:
                if nome in self.ATTR_TESTUALI and valore:
                    self.sections[self.current]["lines"].append(f"{nome}: {valore}")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "svg", "template", "noscript"} and self.skip_depth:
            self.skip_depth -= 1
        if self.current and tag == "details" and self.current_details_depth == self.details_depth:
            self.current = None
            self.current_details_depth = 0
        if tag == "details":
            self.details_depth = max(0, self.details_depth - 1)
        if self.stack:
            self.stack.pop()

    def handle_data(self, data: str) -> None:
        if self.current and not self.skip_depth:
            for riga in data.splitlines():
                riga = pulisci(riga)
                if riga:
                    self.sections[self.current]["lines"].append(riga)


def sezioni_statiche() -> OrderedDict[str, dict[str, Any]]:
    sorgente = INDEX.read_text(encoding="utf-8")
    parser = SectionParser()
    parser.feed(sorgente)
    nomi: dict[str, str] = {}
    for m in re.finditer(r'<details\b[^>]*\bid="(sez-[^"]+)"[^>]*>(.*?)</summary>', sorgente, re.S | re.I):
        n = re.search(r'class="sez-nome"[^>]*>(.*?)</span>', m.group(2), re.S | re.I)
        if n:
            nomi[m.group(1)] = pulisci(re.sub(r"<[^>]+>", " ", n.group(1)))
    for sezione in parser.sections.values():
        righe = unici(sezione["lines"])
        nome = nomi.get(sezione["id"], sezione["id"])
        sezione["nome"] = nome
        sezione["static"] = righe
        sezione["rendered"] = []
        sezione["data"] = []
    return parser.sections


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, _format: str, *args: Any) -> None:
        pass

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def raccogli_videate(sezioni: OrderedDict[str, dict[str, Any]], timeout: int) -> list[str]:
    """Apre l'app localmente e raccoglie anche i testi creati da JavaScript."""
    avvisi: list[str] = []
    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:
        return [f"Videate dinamiche non raccolte: Playwright non disponibile ({exc})."]

    handler = lambda *a, **k: QuietHandler(*a, directory=str(BASE), **k)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_address[1]}/index.html?test"

    js_testi = r"""
    root => {
      const out = [];
      const add = x => {
        String(x || '').split(/\n+/).forEach(y => {
          y = y.replace(/[\u00a0\t ]+/g, ' ').trim();
          if (y) out.push(y);
        });
      };
      const copia = root.cloneNode(true);
      copia.querySelectorAll('script,style,svg,template,noscript').forEach(x => x.remove());
      const w = document.createTreeWalker(copia, NodeFilter.SHOW_TEXT);
      let n; while ((n = w.nextNode())) add(n.nodeValue);
      copia.querySelectorAll('*').forEach(el => {
        ['alt','title','placeholder','aria-label','href'].forEach(a => {
          const v = el.getAttribute && el.getAttribute(a);
          if (v) add(a + ': ' + v);
        });
        if (/^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) && el.value) add('valore: ' + el.value);
      });
      root.querySelectorAll('iframe').forEach(f => {
        try { if (f.contentDocument && f.contentDocument.body) add(f.contentDocument.body.innerText); } catch (e) {}
      });
      return [...new Set(out)];
    }
    """

    try:
        with sync_playwright() as pw:
            try:
                browser = pw.chromium.launch(channel="chrome", headless=True)
            except Exception:
                browser = pw.chromium.launch(headless=True)
            page = browser.new_page(locale="it-IT", timezone_id="Europe/Rome", viewport={"width": 1280, "height": 900})
            page.goto(url, wait_until="load", timeout=timeout * 1000)
            page.wait_for_timeout(5000)
            # quello che la chat della ricerca sa trovare (stesse fonti dell'app: dati, menu, treni, voli, meteo...)
            try:
                voc = page.evaluate("async () => window.__puVocabolario ? await window.__puVocabolario() : null")
                if voc:
                    VOCABOLARIO.update({k: set(v) for k, v in voc.items()})
                else:
                    avvisi.append("Copertura della chat non misurata: index.html non ha ancora la ricerca intelligente.")
            except Exception as exc:
                avvisi.append(f"Copertura della chat non misurata ({type(exc).__name__}).")
            for sid, sezione in sezioni.items():
                try:
                    page.evaluate("id => window.__puVista && window.__puVista.apri(document.getElementById(id))", sid)
                    # I servizi in diretta partono quando la videata viene aperta.
                    page.wait_for_timeout(1800 if sid in {"sez-aeroporto", "sez-treni", "sez-trenibari", "sez-statistiche"} else 450)
                    root = page.query_selector("#vs-corpo")
                    if root:
                        sezione["rendered"] = unici(root.evaluate(js_testi))
                    # Aeroporto e treni ridisegnano la tabella quando si passa
                    # da Partenze ad Arrivi: si raccolgono entrambe le schede.
                    if sid in {"sez-aeroporto", "sez-treni", "sez-trenibari"}:
                        schede = page.locator("#vs-corpo button.ae-scheda")
                        for i in range(schede.count()):
                            schede.nth(i).click()
                            page.wait_for_timeout(900)
                            root = page.query_selector("#vs-corpo")
                            if root:
                                sezione["rendered"] = unici(sezione["rendered"] + root.evaluate(js_testi))
                    page.evaluate("() => window.__puVista && window.__puVista.chiudi()")
                except Exception as exc:
                    avvisi.append(f"{sezione['nome']}: videata dinamica non letta ({type(exc).__name__}).")
                    try:
                        page.evaluate("() => window.__puVista && window.__puVista.chiudi()")
                    except Exception:
                        pass
            # Il servizio Rosticcerie mostra un PDF-immagine, ma la stessa fonte
            # pubblica anche il testo riconosciuto del menu: è prezioso per le
            # ricerche e viene conservato integralmente.
            try:
                menu = page.evaluate(r"""
                async () => {
                  const r = await fetch('https://sebastiano-mazzarisi.github.io/Menu/?t=' + Date.now(), {cache:'no-store'});
                  if (!r.ok) throw new Error('HTTP ' + r.status);
                  const t = await r.text(), i = t.search(/const DATA\s*=\s*\{/);
                  if (i < 0) throw new Error('DATA non trovato');
                  const da = t.indexOf('{', i); let liv = 0, str = false, esc = false, fine = -1;
                  for (let p = da; p < t.length; p++) {
                    const c = t[p];
                    if (str) { if (esc) esc = false; else if (c === '\\') esc = true; else if (c === '"') str = false; continue; }
                    if (c === '"') str = true;
                    else if (c === '{') liv++;
                    else if (c === '}' && --liv === 0) { fine = p + 1; break; }
                  }
                  if (fine < 0) throw new Error('DATA incompleto');
                  return JSON.parse(t.slice(da, fine));
                }
                """)
                if menu and "sez-rosticcerie" in sezioni:
                    sezioni["sez-rosticcerie"]["rendered"] = unici(
                        sezioni["sez-rosticcerie"]["rendered"] + appiattisci(menu, "menu-online")
                    )
            except Exception as exc:
                avvisi.append(f"Rosticcerie: testo del menu online non raccolto ({type(exc).__name__}).")

            # Fonti in diretta che non sono sempre tutte visibili nella videata.
            # Si salvano i JSON grezzi: in questo modo diventano ricercabili anche
            # campi futuri che l'interfaccia ancora non mostra.
            fonti_dirette = [
                ("sez-meteo", "open-meteo", "https://api.open-meteo.com/v1/forecast?latitude=40.849&longitude=17.122&current=temperature_2m,weather_code,wind_speed_10m,wind_direction_10m&hourly=temperature_2m,weather_code,precipitation_probability&daily=weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset,precipitation_probability_max&timezone=Europe%2FRome&forecast_days=5", None),
                ("sez-treni", "treni-putignano", "https://imt-menu-default-rtdb.europe-west1.firebasedatabase.app/putignano-utile/treni/dati/putignano.json", None),
                ("sez-trenibari", "treni-bari", "https://imt-menu-default-rtdb.europe-west1.firebasedatabase.app/putignano-utile/treni/dati/bari.json", None),
                ("sez-treni", "fermate-treni", "https://imt-menu-default-rtdb.europe-west1.firebasedatabase.app/putignano-utile/treni/dati/fermate.json", None),
                ("sez-aeroporto", "voli-in-volo", "https://imt-menu-default-rtdb.europe-west1.firebasedatabase.app/putignano-utile/treni/dati/in_volo.json", None),
                ("sez-aeroporto", "voli-atterrati", "https://imt-menu-default-rtdb.europe-west1.firebasedatabase.app/putignano-utile/treni/dati/atterrati.json", None),
                ("sez-aeroporto", "voli-partenze", "https://info.aeroportidipuglia.it/wp-admin/admin-ajax.php", "action=getVoliPartenze"),
                ("sez-aeroporto", "voli-arrivi", "https://info.aeroportidipuglia.it/wp-admin/admin-ajax.php", "action=getVoliArrivi"),
            ]
            for sid, etichetta, fonte, corpo in fonti_dirette:
                try:
                    dati = page.evaluate(
                        r"""async x => {
                          const op = {cache:'no-store'};
                          if (x.corpo) { op.method='POST'; op.headers={'Content-Type':'application/x-www-form-urlencoded'}; op.body=x.corpo; }
                          const r = await fetch(x.fonte, op);
                          if (!r.ok) throw new Error('HTTP ' + r.status);
                          return await r.json();
                        }""",
                        {"fonte": fonte, "corpo": corpo},
                    )
                    if dati is not None and sid in sezioni:
                        sezioni[sid]["data"].extend(appiattisci(dati, "diretta." + etichetta))
                except Exception as exc:
                    avvisi.append(f"{sezioni.get(sid, {}).get('nome', sid)}: fonte {etichetta} non raccolta ({type(exc).__name__}).")
            browser.close()
    except Exception as exc:
        avvisi.append(f"Videate dinamiche non raccolte ({type(exc).__name__}: {exc}).")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
    return avvisi


def valore_testuale(valore: Any) -> str | None:
    if valore is None:
        return None
    if isinstance(valore, bool):
        return "sì" if valore else "no"
    if isinstance(valore, (str, int, float)):
        return pulisci(valore)
    return None


def appiattisci(valore: Any, percorso: str) -> list[str]:
    """Conserva ogni valore scalare col suo percorso, inclusi numeri e URL."""
    risultato: list[str] = []
    scalare = valore_testuale(valore)
    if scalare is not None:
        if scalare:
            risultato.append(f"{percorso}: {scalare}")
        return risultato
    if isinstance(valore, list):
        if not valore:
            risultato.append(f"{percorso}: []")
        for i, elemento in enumerate(valore, 1):
            risultato.extend(appiattisci(elemento, f"{percorso}[{i}]"))
    elif isinstance(valore, dict):
        if not valore:
            risultato.append(f"{percorso}: {{}}")
        for chiave, elemento in valore.items():
            nuovo = f"{percorso}.{chiave}" if percorso else str(chiave)
            risultato.extend(appiattisci(elemento, nuovo))
    return risultato


def carica_json(sezioni: OrderedDict[str, dict[str, Any]]) -> tuple[list[str], list[str]]:
    avvisi: list[str] = []
    generali: list[str] = []
    for nome_file, rotte in JSON_ROUTES.items():
        file = BASE / nome_file
        if not file.exists():
            avvisi.append(f"Archivio mancante: {nome_file}.")
            continue
        try:
            dati = json.loads(file.read_text(encoding="utf-8-sig"))
        except Exception as exc:
            avvisi.append(f"Archivio non leggibile: {nome_file} ({exc}).")
            continue
        if not isinstance(dati, dict):
            generali.extend(appiattisci(dati, nome_file))
            continue

        # Metadati semplici alla radice (data, fonte, nota...) accompagnano ogni
        # servizio alimentato da quel file.
        metadati: list[str] = []
        for chiave, valore in dati.items():
            if chiave not in rotte and valore_testuale(valore) is not None:
                metadati.extend(appiattisci(valore, f"{nome_file}.{chiave}"))
        for sid in set(rotte.values()):
            if sid in sezioni:
                sezioni[sid]["data"].extend(metadati)

        usate: set[str] = set()
        for percorso, sid in rotte.items():
            corrente: Any = dati
            ok = True
            for parte in percorso.split("/"):
                if not isinstance(corrente, dict) or parte not in corrente:
                    ok = False
                    break
                corrente = corrente[parte]
            if not ok:
                avvisi.append(f"Percorso mancante: {nome_file}/{percorso}.")
                continue
            usate.add(percorso.split("/")[0])
            righe = appiattisci(corrente, f"{nome_file}.{percorso.replace('/', '.')}")
            if sid in sezioni:
                sezioni[sid]["data"].extend(righe)
            else:
                generali.extend(righe)

        # Strutture non assegnate: si conservano comunque, senza omissioni.
        for chiave, valore in dati.items():
            if chiave in usate or valore_testuale(valore) is not None:
                continue
            generali.extend(appiattisci(valore, f"{nome_file}.{chiave}"))

    # Qualunque nuovo JSON aggiunto in futuro entra automaticamente nel DB,
    # anche prima di aggiungere una rotta specifica qui sopra.
    gia_letti = set(JSON_ROUTES)
    speciali = {"aeroporti.json": "sez-aeroporto", "manifest.json": "sez-impostazioni"}
    for file in sorted(BASE.glob("*.json"), key=lambda p: p.name.lower()):
        if file.name in gia_letti:
            continue
        try:
            dati = json.loads(file.read_text(encoding="utf-8-sig"))
            righe = appiattisci(dati, file.name)
            sid = speciali.get(file.name)
            if sid and sid in sezioni:
                sezioni[sid]["data"].extend(righe)
            else:
                generali.extend(righe)
        except Exception as exc:
            avvisi.append(f"Archivio non leggibile: {file.name} ({exc}).")
    for sezione in sezioni.values():
        sezione["data"] = unici(sezione["data"])
    return unici(generali), avvisi


def estrai_parole_chiave() -> dict[str, str]:
    testo = INDEX.read_text(encoding="utf-8")
    blocco = re.search(r"const\s+PAROLE\s*=\s*\{(.*?)\n\s*\};", testo, re.S)
    if not blocco:
        return {}
    return {
        sid: html.unescape(valore)
        for sid, valore in re.findall(r'"(sez-[^"]+)"\s*:\s*"([^"]*)"', blocco.group(1))
    }


def scrivi_database(
    sezioni: OrderedDict[str, dict[str, Any]], generali: list[str], avvisi: list[str], output: Path
) -> tuple[int, int]:
    parole_chiave = estrai_parole_chiave()
    ora = datetime.now().astimezone()
    righe: list[str] = [
        "PUTIGNANO UTILE — ARCHIVIO TESTUALE RICERCABILE",
        f"Creato il: {ora.strftime('%d/%m/%Y %H:%M:%S %Z')}",
        f"Sorgente: {INDEX.name} e archivi JSON collegati",
        "Nota: ogni riga mantiene il servizio e, per i dati strutturati, il percorso originale del valore.",
        "",
    ]
    if avvisi:
        righe.extend(["AVVISI DI RACCOLTA", *[f"- {x}" for x in avvisi], ""])

    totale_valori = 0
    separatore = "=" * 100
    for sid, sezione in sezioni.items():
        statiche = unici(sezione["static"])
        dinamiche = [x for x in unici(sezione["rendered"]) if x not in set(statiche)]
        dati = unici(sezione["data"])
        totale_valori += len(statiche) + len(dinamiche) + len(dati)
        righe.extend(
            [
                separatore,
                f"SERVIZIO: {sezione['nome']}",
                f"ID: {sid}",
                f"AREA: {AREA_NOMI.get(sezione['area'], sezione['area'] or 'Non indicata')}",
            ]
        )
        if sezione.get("tempo"):
            righe.append(f"NOME STATISTICHE: {sezione['tempo']}")
        if parole_chiave.get(sid):
            righe.append(f"PAROLE CHIAVE: {parole_chiave[sid]}")
        righe.extend(["", "--- TESTI DELLA VIDEATA ---", *statiche])
        if dinamiche:
            righe.extend(["", "--- TESTI CALCOLATI O CARICATI DALL'APP ---", *dinamiche])
        if dati:
            righe.extend(["", "--- DATI STRUTTURATI COMPLETI ---", *dati])
        righe.append("")

    if generali:
        totale_valori += len(generali)
        righe.extend(
            [
                separatore,
                "SERVIZIO: Informazioni generali e dati non associati a una singola videata",
                "ID: generale",
                "AREA: Generale",
                "",
                "--- DATI STRUTTURATI COMPLETI ---",
                *generali,
                "",
            ]
        )
    righe.extend([separatore, f"FINE ARCHIVIO — {len(sezioni)} servizi — {totale_valori} righe informative", ""])

    output.parent.mkdir(parents=True, exist_ok=True)
    fd, provvisorio = tempfile.mkstemp(prefix=output.name + ".", suffix=".tmp", dir=output.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(righe))
        os.replace(provvisorio, output)
    finally:
        if os.path.exists(provvisorio):
            os.unlink(provvisorio)
    return len(sezioni), totale_valori


# ---------------------------------------------------------------- copertura della chat
NOISE = set("""della delle degli dello nella nelle negli sulla sulle alla alle agli dalla dalle questo questa sono come anche
oppure ogni tutti tutte dove quando caricamento json https html http true false null""".split())


def norm(testo: str) -> str:
    import unicodedata
    t = unicodedata.normalize("NFD", str(testo).lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[’'`]", " ", t)
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def parole_contenuto(righe: Iterable[str]) -> set[str]:
    """Parole vere di un servizio: senza percorsi dei dati, attributi tecnici, codici e indirizzi web."""
    out: set[str] = set()
    for r in righe:
        if re.match(r"^(href|alt|title|placeholder|aria-label|valore):", r) or re.match(r"https?://", r):
            continue
        r = re.sub(r"^[\w\[\]./-]+: ", "", r)          # "file.json.voci[3].nome: valore" -> "valore"
        if re.fullmatch(r"\S*[/?=&_]\S*", r) or re.fullmatch(r"[A-Za-z0-9+/=_-]{16,}", r):
            continue                                      # indirizzi, percorsi e codici (non sono parole da cercare)
        for w in norm(r).split():
            if len(w) >= 4 and w.isalpha() and w not in NOISE:
                out.add(w)
    return out


def scrivi_copertura(sezioni: "OrderedDict[str, dict[str, Any]]") -> list[dict[str, Any]]:
    """Confronta, servizio per servizio, le parole dell'archivio con quelle che la chat sa trovare."""
    if not VOCABOLARIO:
        return []
    righe_out, ris = [], []
    for sid, sezione in sezioni.items():
        parole = parole_contenuto(unici(sezione["static"]) + unici(sezione["rendered"]) + unici(sezione["data"]))
        if not parole:
            continue
        mancano = sorted(parole - VOCABOLARIO.get(sid, set()))
        perc = round(100 * (len(parole) - len(mancano)) / len(parole), 1)
        ris.append({"id": sid, "nome": sezione["nome"], "strumento": sid in STRUMENTI, "parole": len(parole),
                    "percentuale": perc, "mancano": mancano[:200]})
    ora = datetime.now().astimezone()
    righe_out += ["PUTIGNANO UTILE — COPERTURA DELLA CHAT DELLA RICERCA",
                  f"Creato il: {ora.strftime('%d/%m/%Y %H:%M:%S')}",
                  "Per ogni servizio: quante parole di Utile-db.txt la chat sa trovare, e quali mancano.",
                  "Gli strumenti (Parcheggio, Esatto!, Contatti, Suggerimenti, Impostazioni, Statistiche) non contano.", ""]
    for x in sorted(ris, key=lambda x: (x["strumento"], x["percentuale"])):
        segno = "   " if x["strumento"] else ("OK " if x["percentuale"] >= 90 else "!! ")
        righe_out.append(f"{segno}{x['nome']:<22} {x['percentuale']:5.1f}% di {x['parole']:>5} parole"
                         + (" (strumento)" if x["strumento"] else ""))
        if x["mancano"] and not x["strumento"]:
            righe_out.append("      mancano: " + ", ".join(x["mancano"][:40]) + (" …" if len(x["mancano"]) > 40 else ""))
    COPERTURA_TXT.write_text("\n".join(righe_out) + "\n", encoding="utf-8")
    COPERTURA_JSON.write_text(json.dumps({"creato": int(time.time() * 1000), "servizi": ris}, ensure_ascii=False, indent=1), encoding="utf-8")
    return ris


def main() -> int:
    parser = argparse.ArgumentParser(description="Crea Utile-db.txt con tutti i testi di Putignano Utile.")
    parser.add_argument("--senza-browser", action="store_true", help="non apre Chrome; raccoglie HTML statico e JSON")
    parser.add_argument("--output", type=Path, default=OUTPUT, help="file di destinazione (predefinito: Utile-db.txt)")
    parser.add_argument("--timeout", type=int, default=60, help="timeout del browser in secondi")
    parser.add_argument("--senza-copertura", action="store_true", help="non misura la copertura della chat")
    args = parser.parse_args()

    if not INDEX.exists():
        print(f"ERRORE: non trovo {INDEX}", file=sys.stderr)
        return 2
    # Blocco non attendente: una seconda esecuzione pianificata non si
    # sovrappone alla precedente e non può sostituire il file mentre è in uso.
    lock = open(LOCK_FILE, "a+b")
    try:
        if os.name == "nt":
            import msvcrt

            lock.seek(0)
            if lock.read(1) == b"":
                lock.seek(0)
                lock.write(b"1")
                lock.flush()
            lock.seek(0)
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                print("Aggiornamento già in corso: questa esecuzione termina senza modificare il database.")
                return 3

        sezioni = sezioni_statiche()
        avvisi: list[str] = []
        if not args.senza_browser:
            avvisi.extend(raccogli_videate(sezioni, max(10, args.timeout)))
        generali, avvisi_json = carica_json(sezioni)
        avvisi.extend(avvisi_json)
        n_servizi, n_valori = scrivi_database(sezioni, generali, avvisi, args.output.resolve())
        print(f"Creato {args.output.resolve()}")
        print(f"Servizi: {n_servizi} | righe informative: {n_valori} | avvisi: {len(avvisi)}")
        if not args.senza_copertura:
            cop = scrivi_copertura(sezioni)
            if cop:
                bassi = [f"{x['nome']} {x['percentuale']}%" for x in cop if not x["strumento"] and x["percentuale"] < 90]
                print(f"Copertura della chat: {COPERTURA_TXT.name}" + (" | sotto il 90%: " + ", ".join(bassi) if bassi else " | tutti i servizi al 90% o più"))
        return 0
    finally:
        try:
            if os.name == "nt":
                import msvcrt

                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        lock.close()


if __name__ == "__main__":
    raise SystemExit(main())
