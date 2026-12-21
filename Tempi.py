"""Tempi.py - Putignano Utile
Scarica dal database (Firebase) i tempi di permanenza registrati dal sito
e li scrive in Tempi.csv, una riga per ogni sessione di un dispositivo.
Poi crea Tempi.html: tre tabelle (videate, tipi di dispositivo, provenienze) con Tempi, Sessioni e Media,
ordinabili cliccando sulle intestazioni. Tempi.html legge i dati dal vivo dal database ogni volta
che si apre e ogni minuto: basta crearla una volta e riaprirla quando serve.

Colonne: Data;Ora;Inizio;Emergenze;Farmacie;...;Notizie;Impostazioni;Codice;Dispositivo;Provenienza
I tempi sono in secondi.

Uso:  python Tempi.py            (crea/aggiorna Tempi.csv e Tempi.html nella cartella dello script)
      python Tempi.py --out C:\\Temp\\Tempi.csv   (Tempi.html viene creato accanto al CSV)
      python Tempi.py --solo-html    (rifà Tempi.html dal Tempi.csv esistente, senza scaricare)
"""
import argparse
import csv
import html
import json
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

BASE_URL = "https://imt-menu-default-rtdb.europe-west1.firebasedatabase.app/putignano-utile"
CARTELLA = Path(__file__).resolve().parent

# colonne di riserva, usate solo se il sito non ha ancora scritto "tempi_colonne"
COLONNE_DEFAULT = ["Inizio", "Emergenze", "Farmacie", "Ambulanze", "Veterinari", "Meteo", "Carnevale",
                   "Palestra", "Supermercati", "Carburanti", "Servizi", "Che butto?", "Rosticcerie",
                   "Necrologi", "Notizie", "Impostazioni"]

# servizi rinominati: i tempi registrati con il nome di prima si sommano a quelli con il nome nuovo
RINOMINATI = {"Decessi": "Necrologi", "Treni": "Treni-Putignano", "Treni Bari": "Treni-Bari", "Aeroporto": "Aerei-Bari", "Aerei-Palese": "Aerei-Bari"}


# codici dei dispositivi da non considerare nella tabella (basta l'inizio del codice):
# restano comunque in Tempi.csv
CODICI_ESCLUSI = ["e4c0e612", "8bf5362a"]   # PC e iPhone di Nino (gestore)

# tipi di dispositivo, nell'ordine della seconda tabella di Tempi.html
TIPI_DISPOSITIVO = ["Windows", "iOS", "Android", "Mac", "iPad", "Altro"]

# provenienze, nell'ordine della terza tabella di Tempi.html ("Non rilevata" = sessioni registrate
# prima che il sito annotasse la provenienza)
PROVENIENZE = ["Facebook", "QR Code", "WhatsApp", "Condivisione", "PDF", "Instagram", "Motori di ricerca",
               "Altro sito", "App (Home)", "Diretto", "Non rilevata"]


def leggi(percorso):
    with urllib.request.urlopen(f"{BASE_URL}/{percorso}.json", timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def crea_html(csv_path, html_path, sep=";"):
    """Scrive Tempi.html. La pagina legge i dati DAL VIVO dal database ogni volta che si apre
    (e ogni minuto mentre resta aperta): è sempre aggiornata, anche senza rilanciare Tempi.py.
    Dentro c'è anche una copia dei dati di Tempi.csv, usata solo se il database non risponde."""
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        righe = list(csv.reader(f, delimiter=sep))
    copia, colonne = [], list(COLONNE_DEFAULT)
    if righe:
        testa = righe[0]
        i_cod = testa.index("Codice")
        colonne = testa[2:i_cod]
        for r in righe[1:]:
            if not r:
                continue
            rec = dict(zip(testa, r))
            copia.append({"data": rec.get("Data", ""), "ora": rec.get("Ora", ""), "codice": rec.get("Codice", ""),
                          "dispositivo": rec.get("Dispositivo", ""), "provenienza": rec.get("Provenienza", ""),
                          "durate": {c: int(float(rec.get(c) or 0)) for c in colonne}})
    config = {"url": BASE_URL, "esclusi": CODICI_ESCLUSI, "dispositivi": TIPI_DISPOSITIVO,
              "provenienze": PROVENIENZE, "colonne": colonne, "copia": copia,
              "copia_del": datetime.now().strftime("%d/%m/%Y %H:%M")}
    pagina = MODELLO_HTML.replace("__CONFIG__", json.dumps(config, ensure_ascii=False).replace("</", "<\\/"))
    Path(html_path).write_text(pagina, encoding="utf-8")
    crea_leggi()
    return len(copia)


def crea_leggi():
    """Scrive Leggi.html nella cartella del sito: stessa pagina di Tempi.html ma senza la copia dei dati
    (online non devono finire i codici dei dispositivi). Viene pubblicata con .Pubblica.bat e si apre
    dal sito, sul PC di Nino, toccando data e contatori in alto."""
    config = {"url": BASE_URL, "esclusi": CODICI_ESCLUSI, "dispositivi": TIPI_DISPOSITIVO,
              "provenienze": PROVENIENZE, "colonne": COLONNE_DEFAULT, "copia": [], "copia_del": ""}
    pagina = MODELLO_HTML.replace("__CONFIG__", json.dumps(config, ensure_ascii=False).replace("</", "<\\/"))
    pagina = pagina.replace('<meta charset="utf-8">', '<meta charset="utf-8">\n<meta name="robots" content="noindex, nofollow">')
    (CARTELLA / "Leggi.html").write_text(pagina, encoding="utf-8")


MODELLO_HTML = r"""<!DOCTYPE html>
<html lang="it"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Putignano Utile - Tempi di permanenza</title>
<style>
 body { font-family: "Segoe UI", Arial, sans-serif; margin: 18px; color: #0f172a; background: #f8fafc; }
 @font-face { font-family: "Titolo PU"; src: url("titolo-pu.woff2") format("woff2"); font-weight: 900; }
 h1 { font-size: 1.4rem; margin: 0 0 4px; color: #1e3a8a; }
 .pu-titolo { font-family: "Titolo PU", "Segoe UI", Arial, sans-serif; font-weight: 900; }
 h2 { font-size: 1.05rem; margin: 0 0 6px; color: #1e3a8a; }
 #tabelle { display: flex; flex-wrap: wrap; gap: 22px; align-items: flex-start; }
 .info { color: #475569; margin-bottom: 6px; font-size: .92rem; }
 .info b { color: #0f172a; }
 .stato { font-size: .85rem; color: #047857; margin-bottom: 12px; }
 .stato.errore { color: #b91c1c; }
 button { font: inherit; font-size: .85rem; font-weight: 700; padding: 4px 12px; border-radius: 8px; border: 1px solid #1e3a8a; background: #fff; color: #1e3a8a; cursor: pointer; margin-left: 8px; box-shadow: 0 1px 3px rgba(0,0,0,.15); }
 table { border-collapse: collapse; font-size: .92rem; background: #fff; border: 1px solid #cbd5e1; border-radius: 10px; overflow: hidden; min-width: 300px; }
 th, td { padding: 5px 12px; border-bottom: 1px solid #e2e8f0; }
 th { background: #1e3a8a; color: #fff; cursor: pointer; user-select: none; text-align: left; }
 th.n { text-align: right; }
 th:hover { background: #2563eb; }
 th .freccia { display: inline-block; width: 1em; margin-left: 3px; }
 tbody tr:nth-child(even) { background: #f1f5f9; }
 tbody tr:hover { background: #fef9c3; }
 td.n { text-align: right; font-variant-numeric: tabular-nums; }
 tfoot td { background: #e2e8f0; font-weight: 800; border-top: 2px solid #1e3a8a; }
 .nota { color: #64748b; font-size: .8rem; margin-top: 14px; max-width: 640px; }
 .colonna { display: flex; flex-direction: column; gap: 18px; }
 .riepilogo { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; max-width: 340px; }
 .riepilogo span { background: #e6eef8; color: #1e3a8a; font-weight: 800; font-size: .8rem; padding: 3px 9px; border-radius: 999px; }
 .scorre { max-height: 45vh; overflow: auto; border: 1px solid #cbd5e1; border-radius: 10px; background: #fff; }
 table.disp { border: 0; border-radius: 0; min-width: 0; width: 100%; font-size: .88rem; }
 table.disp th { position: sticky; top: 0; cursor: default; }
 table.disp th:hover { background: #1e3a8a; }
 table.disp td { white-space: nowrap; }
 table.disp td.cod { font-family: Consolas, monospace; font-size: .82rem; }
 table.disp tr.mio td { background: #fffbea; font-weight: 800; }
 .piccola { color: #64748b; font-size: .78rem; margin-top: 4px; max-width: 340px; }
 #periodi { margin-bottom: 20px; }
 #periodi table { min-width: 0; font-size: 1rem; }
 #periodi th { cursor: default; }
 #periodi th:hover { background: #1e3a8a; }
 #periodi td { padding: 7px 16px; }
 #periodi td:first-child { font-weight: 800; }
</style></head><body>
<h1><span class="pu-titolo">Putignano <span style="color:#f5a314">Utile</span></span> – Tempi di permanenza</h1>
<div class="info" id="info"></div>
<div class="stato" id="stato">Caricamento dei dati...</div>
<div id="periodi"></div>
<div id="tabelle"></div>
<div class="nota">Tempi: tempo totale, in minuti:secondi (ore:minuti:secondi oltre l'ora).
Sessioni: quante sessioni (un utente che entra ed esce) hanno toccato quella videata; nelle tabelle per dispositivo e provenienza, quante sessioni di quel tipo.
Media: tempo medio di permanenza per sessione (Tempo diviso Sessioni).
I dati si leggono dal vivo dal database all'apertura e ogni minuto. Clic su un'intestazione per ordinare, di nuovo per invertire; clic sulla prima colonna per tornare all'ordine iniziale.</div>
<script>
const CFG = __CONFIG__;
const mmss = s => { s = Math.round(s); if (s <= 0) return "0:00"; const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = s % 60;
  return h ? `${h}:${String(m).padStart(2, "0")}:${String(x).padStart(2, "0")}` : `${m}:${String(x).padStart(2, "0")}`; };
const esc = t => String(t).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const ordineSalvato = { mipiace: { col: 1, su: false } };   // Mi piace: all'apertura dal più amato
const MOSTRA_MI_PIACE = false;   // "Mi piace" nascosti per ora (anche nel sito): true per rimostrare la tabella

// Prima tabella: Dispositivi diversi, Sessioni, Tempo totale e Media per Oggi, Da inizio mese, Da sempre (ora italiana)
function tabellaPeriodi(validi, totale) {
  const giorno = t => new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Rome" }).format(new Date(t));   // AAAA-MM-GG
  const giornoSess = s => s.t ? giorno(s.t) : String(s.data || "").split("/").reverse().join("-");
  const oggi = giorno(Date.now()), mese = oggi.slice(0, 7);
  const righe = [["Oggi", s => giornoSess(s) === oggi], ["Da inizio mese", s => giornoSess(s).startsWith(mese)], ["Da sempre", () => true]]
    .map(([nome, filtro]) => { const g = validi.filter(filtro);
      const tempo = g.reduce((a, s) => a + totale(s), 0);
      return `<tr><td>${nome}</td><td class="n">${new Set(g.map(s => s.codice)).size}</td><td class="n">${g.length}</td>` +
        `<td class="n">${mmss(tempo)}</td><td class="n">${mmss(g.length ? tempo / g.length : 0)}</td></tr>`; }).join("");
  return `<table><thead><tr><th></th><th class="n">Dispositivi</th><th class="n">Sessioni</th><th class="n">Tempo</th><th class="n">Media</th></tr></thead><tbody>${righe}</tbody></table>`;
}

function tabella(id, titolo, prima, righe, totTempo, totSess) {
  const corpo = righe.map((r, k) => `<tr><td data-v="${String(k).padStart(3, "0")}">${esc(r.nome)}</td>` +
    `<td class="n" data-v="${r.tempo}">${mmss(r.tempo)}</td><td class="n" data-v="${r.sess}">${r.sess}</td>` +
    `<td class="n" data-v="${r.sess ? r.tempo / r.sess : 0}">${mmss(r.sess ? r.tempo / r.sess : 0)}</td></tr>`).join("");
  return `<div class="blocco"><h2>${titolo}</h2><table data-id="${id}"><thead><tr>` +
    `<th data-tipo="t">${prima}<span class="freccia"></span></th><th class="n" data-tipo="n">Tempi<span class="freccia"></span></th>` +
    `<th class="n" data-tipo="n">Sessioni<span class="freccia"></span></th><th class="n" data-tipo="n">Media<span class="freccia"></span></th></tr></thead><tbody>${corpo}</tbody>` +
    `<tfoot><tr><td>Totale</td><td class="n">${mmss(totTempo)}</td><td class="n">${totSess}</td><td class="n">${mmss(totSess ? totTempo / totSess : 0)}</td></tr></tfoot></table></div>`;
}

// Mi piace: un rigo per servizio, una colonna con il numero di cuori attivi (dispositivi che hanno cliccato il cuore)
function tabellaCuori(colonne, mipiace, nomi) {
  if (!mipiace && !nomi) mipiace = {};
  const escluso = c => CFG.esclusi.some(e => (c || "").toLowerCase().startsWith(e.toLowerCase()));
  const perNome = {};
  Object.entries(mipiace || {}).forEach(([k, codici]) => {
    const nome = (nomi || {})[k] || k;
    perNome[nome] = (perNome[nome] || 0) + Object.entries(codici || {}).filter(([c, v]) => v && !escluso(c)).length;
  });
  const servizi = colonne.filter(c => c !== "Inizio" && c !== "Impostazioni");
  Object.keys(perNome).forEach(n => { if (!servizi.includes(n)) servizi.push(n); });
  const totale = servizi.reduce((a, n) => a + (perNome[n] || 0), 0);
  const corpo = servizi.map((n, k) => `<tr><td data-v="${String(k).padStart(3, "0")}">${esc(n)}</td>` +
    `<td class="n" data-v="${perNome[n] || 0}">${perNome[n] ? "❤️ " + perNome[n] : "0"}</td></tr>`).join("");
  return `<div class="blocco"><h2>Mi piace</h2><table data-id="mipiace"><thead><tr>` +
    `<th data-tipo="t">Servizio<span class="freccia"></span></th><th class="n" data-tipo="n">Cuori<span class="freccia"></span></th>` +
    `</tr></thead><tbody>${corpo}</tbody><tfoot><tr><td>Totale</td><td class="n">${totale}</td></tr></tfoot></table></div>`;
}

function tabellaDispositivi(utenti, disp) {
  if (!utenti) return "";
  let mio = "";
  try { mio = localStorage.getItem("putignano-utile-id") || ""; } catch (e) {}
  const fmt = (t, op) => new Intl.DateTimeFormat("it-IT", Object.assign({ timeZone: "Europe/Rome" }, op)).format(new Date(t));
  const righe = Object.entries(utenti).filter(([, t]) => typeof t === "number")
    .map(([id, t]) => ({ id, t, d: (disp || {})[id] || "—" })).sort((a, b) => b.t - a.t);
  const conta = {};
  righe.forEach(r => { conta[r.d] = (conta[r.d] || 0) + 1; });
  const ordine = ["iOS", "Android", "Windows", "Mac", "iPad", "Altro", "—"];
  const riep = ordine.filter(k => conta[k]).map(k => `<span>${k === "—" ? "Non ancora noto" : k}: ${conta[k]}</span>`).join("");
  return `<div class="blocco"><h2>Dispositivi registrati</h2><div class="riepilogo"><span>Totale: ${righe.length}</span>${riep}</div>` +
    `<div class="scorre"><table class="disp"><thead><tr><th>Codice</th><th>Data</th><th>Ora</th><th>Dispositivo</th></tr></thead><tbody>` +
    righe.map(r => `<tr class="${r.id === mio ? "mio" : ""}" title="${esc(r.id)}${r.id === mio ? " (questo dispositivo)" : ""}">` +
      `<td class="cod">${esc(r.id.slice(0, 8))}</td><td>${fmt(r.t, { day: "2-digit", month: "2-digit", year: "numeric" })}</td>` +
      `<td>${fmt(r.t, { hour: "2-digit", minute: "2-digit" })}</td><td>${esc(r.d)}</td></tr>`).join("") +
    `</tbody></table></div><div class="piccola">Data e ora del primo accesso, dal più recente. "—" = dispositivo non ancora tornato dopo l'aggiornamento che registra il tipo. In giallo questo dispositivo.</div></div>`;
}

function mostra(sessioni, colonne, fonte, utenti, dispReg, mipiace, nomiCuori) {
  const escluso = c => CFG.esclusi.some(e => (c || "").toLowerCase().startsWith(e.toLowerCase()));
  // servizi rinominati: i tempi registrati col nome di prima si sommano a quelli col nome nuovo
  const RINOMINATI = {"Decessi": "Necrologi", "Treni": "Treni-Putignano", "Treni Bari": "Treni-Bari", "Aeroporto": "Aerei-Bari", "Aerei-Palese": "Aerei-Bari"};
  sessioni.forEach(s => { const d = s.durate || {}; Object.keys(RINOMINATI).forEach(v => { if (v in d) { const n = RINOMINATI[v]; d[n] = (+d[n] || 0) + (+d[v] || 0); delete d[v]; } }); });
  colonne = colonne.map(c => RINOMINATI[c] || c).filter((c, i, a) => a.indexOf(c) === i);
  const validi = sessioni.filter(s => !escluso(s.codice) && !s.gestore);   // gestore = PC e iPhone di Nino
  const esclusi = sessioni.length - validi.length;
  const extra = new Set();
  validi.forEach(s => Object.keys(s.durate || {}).forEach(k => { if (!colonne.includes(k)) extra.add(k); }));
  colonne = colonne.concat([...extra]);
  const totale = s => Object.values(s.durate || {}).reduce((a, b) => a + (+b || 0), 0);
  const totTempo = validi.reduce((a, s) => a + totale(s), 0), n = validi.length;

  const videate = colonne.map(c => ({ nome: c,
    tempo: validi.reduce((a, s) => a + (+(s.durate || {})[c] || 0), 0),
    sess: validi.filter(s => (+(s.durate || {})[c] || 0) > 0).length }));
  const gruppi = (campo, elenco, vuoto) => {
    const val = s => s[campo] || vuoto;
    const nomi = elenco.concat([...new Set(validi.map(val))].filter(x => !elenco.includes(x)).sort());
    return nomi.map(nome => { const g = validi.filter(s => val(s) === nome);
      return { nome, tempo: g.reduce((a, s) => a + totale(s), 0), sess: g.length }; });
  };
  const disp = gruppi("dispositivo", CFG.dispositivi, "Altro");
  const prov = gruppi("provenienza", CFG.provenienze, "Non rilevata");

  const codici = new Set(validi.map(s => s.codice));
  document.getElementById("periodi").innerHTML = tabellaPeriodi(validi, totale);
  document.getElementById("info").innerHTML = `Sessioni: <b>${n}</b> · Dispositivi diversi: <b>${codici.size}</b> · Tempo totale: <b>${mmss(totTempo)}</b>` +
    (esclusi ? ` · ${esclusi === 1 ? "esclusa 1 sessione" : `escluse ${esclusi} sessioni`} (${esc(CFG.esclusi.join(", "))} e dispositivi del gestore)` : "");
  document.getElementById("tabelle").innerHTML =
    `<div class="colonna">` + tabella("videate", "Per videata", "Videata", videate, totTempo, n) +
    tabellaDispositivi(utenti, dispReg) + `</div>` +
    tabella("dispositivi", "Per tipo di dispositivo", "Dispositivo", disp, totTempo, n) +
    tabella("provenienze", "Per provenienza", "Provenienza", prov, totTempo, n) +
    (fonte === "copia" || !MOSTRA_MI_PIACE ? "" : tabellaCuori(colonne, mipiace, nomiCuori));
  document.querySelectorAll("#tabelle table[data-id]").forEach(attivaOrdinamento);
  const ora = new Date().toLocaleTimeString("it-IT", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  const st = document.getElementById("stato");
  st.className = "stato" + (fonte === "copia" ? " errore" : "");
  st.innerHTML = (fonte === "copia"
    ? (CFG.copia.length ? `Database non raggiungibile: mostro la copia di Tempi.csv del ${esc(CFG.copia_del)}.`
                        : "Database non raggiungibile: controlla la connessione e riprova.")
    : `Dati dal vivo, aggiornati alle ${ora} (si aggiornano da soli ogni minuto).`) +
    `<button type="button" onclick="carica()">Aggiorna adesso</button>`;
}

function attivaOrdinamento(t) {
  const id = t.dataset.id, corpo = t.tBodies[0], th = t.tHead.rows[0].cells;
  function ordina(c, inverti) {
    const st = ordineSalvato[id] || { col: -1, su: true };
    st.su = inverti ? ((c === st.col) ? !st.su : th[c].dataset.tipo === "t") : st.su;
    st.col = c; ordineSalvato[id] = st;
    const num = th[c].dataset.tipo === "n";
    const righe = Array.from(corpo.rows);
    righe.sort((a, b) => { const x = a.cells[c].dataset.v, y = b.cells[c].dataset.v;
      const r = num ? (+x) - (+y) : x.localeCompare(y, "it"); return st.su ? r : -r; });
    righe.forEach(r => corpo.appendChild(r));
    Array.from(th).forEach((h, i) => h.querySelector(".freccia").textContent = i === c ? (st.su ? "▲" : "▼") : "");
  }
  Array.from(th).forEach((h, i) => h.addEventListener("click", () => ordina(i, true)));
  // dopo un aggiornamento automatico resta l'ordinamento scelto
  if (ordineSalvato[id] && ordineSalvato[id].col >= 0) ordina(ordineSalvato[id].col, false);
}

async function carica() {
  try {
    const leggi = p => fetch(`${CFG.url}/${p}.json`, { cache: "no-store" }).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });
    const [tempi, colonne, utenti, disp, mipiace, nomiCuori] = await Promise.all([leggi("tempi"), leggi("tempi_colonne"),
      leggi("utenti").catch(() => null), leggi("dispositivi").catch(() => null),
      leggi("mipiace").catch(() => null), leggi("mipiace_nomi").catch(() => null)]);
    const sessioni = Object.values(tempi || {}).filter(s => s && typeof s === "object").sort((a, b) => (a.t || 0) - (b.t || 0));
    mostra(sessioni, Array.isArray(colonne) && colonne.length ? colonne : CFG.colonne, "vivo", utenti || {}, disp, mipiace, nomiCuori);
  } catch (e) {
    mostra(CFG.copia, CFG.colonne, "copia");
  }
}
carica();
setInterval(carica, 60000);
</script>
</body></html>
"""


def main():
    ap = argparse.ArgumentParser(description="Scarica i tempi di Putignano Utile in Tempi.csv")
    ap.add_argument("--out", default=str(CARTELLA / "Tempi.csv"), help="file CSV da creare")
    ap.add_argument("--sep", default=";", help="separatore delle colonne (predefinito ;)")
    ap.add_argument("--solo-html", action="store_true", help="rifà Tempi.html dal CSV esistente senza scaricare i dati")
    a = ap.parse_args()
    html_path = str(Path(a.out).with_suffix(".html"))

    if a.solo_html:
        if not Path(a.out).exists():
            print(f"ERRORE: {a.out} non esiste: lancia prima Tempi.py senza --solo-html")
            sys.exit(1)
        n = crea_html(a.out, html_path, a.sep)
        print(f"Sessioni in tabella: {n}  ->  {html_path}")
        return

    try:
        tempi = leggi("tempi") or {}
        colonne = leggi("tempi_colonne") or COLONNE_DEFAULT
    except Exception as e:
        print(f"ERRORE: impossibile leggere i dati dal database: {e}")
        sys.exit(1)

    for s in tempi.values():
        d = s.get("durate") if isinstance(s, dict) else None
        if isinstance(d, dict):
            for vecchio, nuovo in RINOMINATI.items():
                if vecchio in d:
                    d[nuovo] = int(d.get(nuovo, 0) or 0) + int(d.pop(vecchio) or 0)
    colonne = list(dict.fromkeys(RINOMINATI.get(c, c) for c in colonne))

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
        w.writerow(["Data", "Ora"] + colonne + ["Codice", "Dispositivo", "Provenienza"])
        for s in sessioni:
            d = s.get("durate") or {}
            w.writerow([s.get("data", ""), s.get("ora", "")] + [int(d.get(c, 0) or 0) for c in colonne]
                       + [s.get("codice", ""), s.get("dispositivo", ""), s.get("provenienza", "")])
    print(f"Sessioni scritte: {len(sessioni)}  ->  {a.out}")
    crea_html(a.out, html_path, a.sep)
    print(f"Tabelle create  ->  {html_path}  (la pagina legge i dati dal vivo a ogni apertura)")


if __name__ == "__main__":
    main()
