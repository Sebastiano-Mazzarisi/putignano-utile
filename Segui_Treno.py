# Nome.py: Segui_Treno.py
# Data e ora ultima modifica: 2026-12-10 17:45
# Descrizione: Interfaccia HTML per individuare un treno da un orario indicativo e seguirlo in tempo reale
# File di input: Nessuno (recupero dati da endpoint JSON ViaggiaTreno + fallback di prova)
# File di output: Segui_Treno.html
# Parametri: STAZIONE_PREDEFINITA ("S13103"), FILE_OUTPUT ("Segui_Treno.html"), TIMEOUT_SEC (15)

from datetime import datetime
from urllib.parse import quote
import json
import os
import webbrowser
import requests

STAZIONE_PREDEFINITA = "S13103"  # Putignano
FILE_OUTPUT = "Segui_Treno.html"
BASE_URL = "http://www.viaggiatreno.it/infomobilita/resteasy/viaggiatreno"
HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json, text/plain, */*",
}

MESI_EN = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
GIORNI_EN = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def format_orario(timestamp_ms):
    if not timestamp_ms:
        return "--:--"
    return datetime.fromtimestamp(timestamp_ms / 1000).strftime("%H:%M")


def recupera_movimenti(codice_stazione: str, tipo_movimento: str):
    """
    tipo_movimento: 'partenze' oppure 'arrivi'
    """
    now = datetime.now().astimezone()
    offset = now.strftime("%z") or "+0100"
    data_str = (
        f"{GIORNI_EN[now.weekday()]} {MESI_EN[now.month]} {now.day:02d} {now.year} "
        f"{now.strftime('%H:%M:%S')} GMT{offset}"
    )
    endpoint = f"{BASE_URL}/{tipo_movimento}/{codice_stazione.strip()}/{quote(data_str, safe='')}"
    resp = requests.get(endpoint, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    return resp.json()


def normalizza_treno(t: dict, is_partenza: bool) -> dict:
    num = str(t.get("numeroTreno", "N/D"))
    cat = t.get("categoriaDescrizione") or t.get("categoria") or ""
    ts_orario = t.get("orarioPartenza") if is_partenza else t.get("orarioArrivo")
    ts_orario = ts_orario or t.get("orarioPartenza")
    orario = format_orario(ts_orario)

    minuti_giorno = None
    if ts_orario:
        dt = datetime.fromtimestamp(ts_orario / 1000)
        minuti_giorno = dt.hour * 60 + dt.minute

    ritardo = t.get("ritardo", 0)
    if not isinstance(ritardo, (int, float)):
        ritardo = 0

    binario = (
        (
            t.get("binarioEffettivoPartenzaDescrizione")
            or t.get("binarioProgrammatoPartenzaDescrizione")
            or "-"
        )
        if is_partenza
        else (
            t.get("binarioEffettivoArrivoDescrizione")
            or t.get("binarioProgrammatoArrivoDescrizione")
            or "-"
        )
    )

    localita = (t.get("destinazione") if is_partenza else t.get("origine")) or "N/D"
    origine = t.get("origine") or ("Putignano" if not is_partenza else "N/D")
    destinazione = t.get("destinazione") or ("Putignano" if is_partenza else "N/D")
    ultima_stazione = t.get("stazioneUltimoRilevamento") or "In attesa di rilevamento"
    soppresso = t.get("provvedimento") == 1

    ts_arrivo = t.get("oraArrivo") or ts_orario
    ora_arrivo_teorica = format_orario(ts_arrivo)
    ora_arrivo_stimata = ora_arrivo_teorica
    if ts_arrivo:
        ora_arrivo_stimata = format_orario(ts_arrivo + int(ritardo) * 60 * 1000)

    if soppresso:
        stato_testo = "SOPPRESSO"
        stato_tipo = "soppresso"
    elif ritardo > 0:
        stato_testo = f"+{int(ritardo)} min"
        stato_tipo = "ritardo"
    else:
        stato_testo = "In orario"
        stato_tipo = "regolare"

    return {
        "numero": num,
        "sigla": f"{cat} {num}".strip(),
        "orario": orario,
        "minuti": minuti_giorno,
        "localita": localita,
        "origine": origine,
        "destinazione": destinazione,
        "binario": str(binario),
        "ritardo": int(ritardo),
        "stato_testo": stato_testo,
        "stato_tipo": stato_tipo,
        "ultima_stazione": ultima_stazione,
        "ora_arrivo_teorica": ora_arrivo_teorica,
        "ora_arrivo_stimata": ora_arrivo_stimata,
    }


def genera_html(dati_iniziali: dict, aggiornato_il: str):
    json_dati = json.dumps(dati_iniziali, ensure_ascii=False).replace("</", "<\\/")

    html_content = f"""<!DOCTYPE html>
<html lang="it">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Individua e Segui Treno</title>
    <style>
        :root {{
            --bg: #0f172a;
            --card: #1e293b;
            --card-2: #0b1120;
            --text: #f8fafc;
            --muted: #94a3b8;
            --border: #334155;
            --accent: #38bdf8;
            --ok: #22c55e;
            --warn: #f59e0b;
            --err: #ef4444;
        }}
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            background: var(--bg);
            color: var(--text);
            padding: 18px;
            line-height: 1.45;
        }}
        .app {{
            max-width: 960px;
            margin: 0 auto;
        }}
        header {{
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: baseline;
            gap: 10px;
            margin-bottom: 18px;
            padding-bottom: 12px;
            border-bottom: 2px solid var(--border);
        }}
        h1 {{
            font-size: 1.5rem;
            color: var(--accent);
        }}
        .meta {{
            font-size: 0.9rem;
            color: var(--muted);
        }}
        .box {{
            background: var(--card);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 18px;
            margin-bottom: 18px;
        }}
        .box h2 {{
            font-size: 1.15rem;
            margin-bottom: 14px;
        }}
        .filtri {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
            gap: 12px;
            align-items: end;
        }}
        label {{
            display: block;
            font-size: 0.85rem;
            color: var(--muted);
            margin-bottom: 6px;
        }}
        select, input, button {{
            width: 100%;
            min-height: 44px;
            padding: 10px 12px;
            border-radius: 8px;
            border: 1px solid var(--border);
            background: var(--card-2);
            color: var(--text);
            font-size: 1rem;
        }}
        button {{
            cursor: pointer;
            font-weight: 700;
            background: var(--accent);
            color: #061320;
            border: none;
        }}
        button.secondario {{
            background: var(--card-2);
            color: var(--text);
            border: 1px solid var(--border);
            font-weight: 600;
        }}
        .avviso {{
            margin-top: 12px;
            padding: 10px 14px;
            border-radius: 8px;
            background: var(--card-2);
            border-left: 4px solid var(--warn);
            color: #fde68a;
            font-size: 0.95rem;
        }}
        .candidati {{
            display: grid;
            grid-template-columns: 1fr;
            gap: 10px;
        }}
        .treno-card {{
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 12px;
            padding: 14px 16px;
            border-radius: 10px;
            background: var(--card-2);
            border: 1px solid var(--border);
        }}
        .treno-info {{
            display: flex;
            flex-wrap: wrap;
            align-items: baseline;
            gap: 12px;
        }}
        .ora-grande {{
            font-size: 1.3rem;
            font-weight: 800;
            font-variant-numeric: tabular-nums;
            color: var(--accent);
        }}
        .sigla {{
            font-weight: 700;
            font-size: 1.05rem;
        }}
        .dest {{
            color: #cbd5e1;
            font-weight: 600;
        }}
        .stato {{
            font-weight: 700;
        }}
        .regolare {{ color: var(--ok); }}
        .ritardo {{ color: var(--warn); }}
        .soppresso {{ color: var(--err); }}
        .btn-segui {{
            width: auto;
            min-width: 140px;
            padding: 10px 16px;
        }}
        .tracking-box {{
            border: 2px solid var(--accent);
        }}
        .tracking-header {{
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 10px;
            margin-bottom: 14px;
        }}
        .riga-dettaglio {{
            display: flex;
            justify-content: space-between;
            gap: 12px;
            padding: 10px 0;
            border-top: 1px solid var(--border);
        }}
        .etichetta {{ color: var(--muted); }}
        .valore {{ font-weight: 700; text-align: right; }}
        .vuoto {{
            color: var(--muted);
            padding: 12px 0;
        }}
        .nascosto {{ display: none; }}
    </style>
</head>
<body>
    <div class="app">
        <header>
            <h1>Trova e Segui Treno</h1>
            <div class="meta" id="ultimoAgg">Aggiornato il {aggiornato_il}</div>
        </header>

        <section id="pannelloTracking" class="box tracking-box nascosto">
            <div class="tracking-header">
                <div>
                    <div class="meta">TRENO SEGUITO IN TEMPO REALE</div>
                    <h2 id="trkTitolo" style="margin: 2px 0 0 0; font-size: 1.35rem; color: var(--accent);"></h2>
                </div>
                <button type="button" class="secondario btn-segui" onclick="fermaTracking()">Cambia treno</button>
            </div>
            <div class="riga-dettaglio">
                <span class="etichetta">Tratta</span>
                <span class="valore" id="trkTratta"></span>
            </div>
            <div class="riga-dettaglio">
                <span class="etichetta">Stato</span>
                <span class="valore" id="trkStato"></span>
            </div>
            <div class="riga-dettaglio">
                <span class="etichetta">Ultimo rilevamento</span>
                <span class="valore" id="trkUltimo"></span>
            </div>
            <div class="riga-dettaglio">
                <span class="etichetta">Arrivo previsto / stimato</span>
                <span class="valore" id="trkArrivo"></span>
            </div>
        </section>

        <section class="box">
            <h2>1. Individua il treno dall'orario indicativo</h2>
            <div class="filtri">
                <div>
                    <label for="stazioneSelect">Stazione</label>
                    <select id="stazioneSelect" onchange="aggiornaRisultati()">
                        <option value="S13103">Putignano (S13103)</option>
                        <option value="S11119">Bari Centrale (S11119)</option>
                    </select>
                </div>
                <div>
                    <label for="tipoSelect">Tipo movimento</label>
                    <select id="tipoSelect" onchange="aggiornaRisultati()">
                        <option value="partenze">Partenze</option>
                        <option value="arrivi">Arrivi</option>
                    </select>
                </div>
                <div>
                    <label for="oraIndicativa">Orario indicativo</label>
                    <input type="time" id="oraIndicativa" onchange="aggiornaRisultati()">
                </div>
                <div>
                    <label for="tolleranzaSelect">Margine (+/-)</label>
                    <select id="tolleranzaSelect" onchange="aggiornaRisultati()">
                        <option value="30">± 30 minuti</option>
                        <option value="60" selected>± 60 minuti</option>
                        <option value="120">± 2 ore</option>
                        <option value="1440">Tutta la giornata</option>
                    </select>
                </div>
            </div>
            <div style="margin-top: 12px; display: flex; flex-wrap: wrap; gap: 10px;">
                <button type="button" class="secondario" style="width: auto;" onclick="impostaOraAdesso()">Usa ora attuale</button>
                <button type="button" class="secondario" style="width: auto;" onclick="caricaDatiProva()">Carica dati di prova</button>
            </div>
            <div id="avvisoStato" class="avviso nascosto"></div>
        </section>

        <section class="box">
            <h2>2. Scegli il treno da seguire</h2>
            <div id="listaCandidati" class="candidati"></div>
        </section>
    </div>

    <script>
        let datiApp = {json_dati};
        let trenoSeguito = null;

        const DATI_PROVA = {{
            "S13103": {{
                "partenze": [
                    {{"numero": "4021", "sigla": "REG 4021", "orario": "17:15", "minuti": 1035, "localita": "Bari Centrale", "origine": "Putignano", "destinazione": "Bari Centrale", "binario": "1", "ritardo": 0, "stato_testo": "In orario", "stato_tipo": "regolare", "ultima_stazione": "Putignano", "ora_arrivo_teorica": "18:35", "ora_arrivo_stimata": "18:35"}},
                    {{"numero": "4023", "sigla": "REG 4023", "orario": "17:55", "minuti": 1075, "localita": "Martina Franca", "origine": "Putignano", "destinazione": "Martina Franca", "binario": "2", "ritardo": 5, "stato_testo": "+5 min", "stato_tipo": "ritardo", "ultima_stazione": "Putignano", "ora_arrivo_teorica": "18:30", "ora_arrivo_stimata": "18:35"}},
                    {{"numero": "4025", "sigla": "REG 4025", "orario": "18:30", "minuti": 1110, "localita": "Bari Centrale", "origine": "Putignano", "destinazione": "Bari Centrale", "binario": "1", "ritardo": 0, "stato_testo": "In orario", "stato_tipo": "regolare", "ultima_stazione": "Putignano", "ora_arrivo_teorica": "19:50", "ora_arrivo_stimata": "19:50"}}
                ],
                "arrivi": [
                    {{"numero": "4020", "sigla": "REG 4020", "orario": "17:42", "minuti": 1062, "localita": "Bari Centrale", "origine": "Bari Centrale", "destinazione": "Putignano", "binario": "1", "ritardo": 3, "stato_testo": "+3 min", "stato_tipo": "ritardo", "ultima_stazione": "Casamassima", "ora_arrivo_teorica": "17:42", "ora_arrivo_stimata": "17:45"}}
                ]
            }},
            "S11119": {{
                "partenze": [
                    {{"numero": "9418", "sigla": "FR 9418", "orario": "18:05", "minuti": 1085, "localita": "Milano Centrale", "origine": "Bari Centrale", "destinazione": "Milano Centrale", "binario": "6", "ritardo": 0, "stato_testo": "In orario", "stato_tipo": "regolare", "ultima_stazione": "Bari Centrale", "ora_arrivo_teorica": "01:10", "ora_arrivo_stimata": "01:10"}}
                ],
                "arrivi": []
            }}
        }};

        function parseMinuti(oraStr) {{
            if (!oraStr || !oraStr.includes(":")) return null;
            const [h, m] = oraStr.split(":").map(Number);
            if (Number.isNaN(h) || Number.isNaN(m)) return null;
            return h * 60 + m;
        }}

        function impostaOraAdesso() {{
            const now = new Date();
            const hh = String(now.getHours()).padStart(2, "0");
            const mm = String(now.getMinutes()).padStart(2, "0");
            document.getElementById("oraIndicativa").value = `${{hh}}:${{mm}}`;
            aggiornaRisultati();
        }}

        function caricaDatiProva() {{
            datiApp.stazioni = DATI_PROVA;
            mostraAvviso("Stai visualizzando dati di esempio per testare il filtro orario e il tracking del singolo treno.");
            aggiornaRisultati();
        }}

        function mostraAvviso(msg) {{
            const el = document.getElementById("avvisoStato");
            if (!msg) {{
                el.classList.add("nascosto");
                el.textContent = "";
                return;
            }}
            el.textContent = msg;
            el.classList.remove("nascosto");
        }}

        function aggiornaRisultati() {{
            const stazione = document.getElementById("stazioneSelect").value;
            const tipo = document.getElementById("tipoSelect").value;
            const oraInput = document.getElementById("oraIndicativa").value;
            const toll = Number(document.getElementById("tolleranzaSelect").value);

            const elenco = ((datiApp.stazioni || {{}})[stazione] || {{}})[tipo] || [];
            const targetMin = parseMinuti(oraInput);

            let filtrati = elenco.slice();
            if (targetMin !== null) {{
                filtrati = filtrati.filter(t => {{
                    if (typeof t.minuti !== "number") return true;
                    const diff = Math.abs(t.minuti - targetMin);
                    return diff <= toll;
                }});
                filtrati.sort((a, b) => {{
                    const da = typeof a.minuti === "number" ? Math.abs(a.minuti - targetMin) : 9999;
                    const db = typeof b.minuti === "number" ? Math.abs(b.minuti - targetMin) : 9999;
                    return da - db;
                }});
            }}

            const contenitore = document.getElementById("listaCandidati");
            if (!filtrati.length) {{
                contenitore.innerHTML = '<div class="vuoto">Nessun treno trovato nell\\'intervallo selezionato. Prova ad aumentare il margine o a caricare i dati di prova.</div>';
                return;
            }}

            contenitore.innerHTML = filtrati.map((t, idx) => `
                <div class="treno-card">
                    <div class="treno-info">
                        <span class="ora-grande">${{t.orario}}</span>
                        <span class="sigla">${{t.sigla}}</span>
                        <span class="dest">${{tipo === "partenze" ? "→" : "←"}} ${{t.localita}}</span>
                        <span class="meta">Bin. ${{t.binario}}</span>
                        <span class="stato ${{t.stato_tipo}}">${{t.stato_testo}}</span>
                    </div>
                    <button type="button" class="btn-segui" onclick='avviaTracking(${{JSON.stringify(t)}})'>Segui questo treno</button>
                </div>
            `).join("");
        }}

        function avviaTracking(treno) {{
            trenoSeguito = treno;
            renderTracking();
            document.getElementById("pannelloTracking").classList.remove("nascosto");
            window.scrollTo({{ top: 0, behavior: "smooth" }});
        }}

        function fermaTracking() {{
            trenoSeguito = null;
            document.getElementById("pannelloTracking").classList.add("nascosto");
        }}

        function renderTracking() {{
            if (!trenoSeguito) return;
            const t = trenoSeguito;
            document.getElementById("trkTitolo").textContent = `${{t.sigla}} (ore ${{t.orario}})`;
            document.getElementById("trkTratta").textContent = `${{t.origine}} → ${{t.destinazione}}`;
            const elStato = document.getElementById("trkStato");
            elStato.textContent = t.stato_testo;
            elStato.className = `valore ${{t.stato_tipo}}`;
            document.getElementById("trkUltimo").textContent = t.ultima_stazione;
            document.getElementById("trkArrivo").textContent = `Previsto ${{t.ora_arrivo_teorica}} | Stimato ${{t.ora_arrivo_stimata}}`;
        }}

        (function init() {{
            impostaOraAdesso();
            if (datiApp.errore) {{
                mostraAvviso(`Avviso recupero live: ${{datiApp.errore}}. Puoi usare "Carica dati di prova" o riprovare più tardi.`);
            }} else {{
                mostraAvviso("");
            }}
            aggiornaRisultati();
        }})();
    </script>
</body>
</html>
"""
    with open(FILE_OUTPUT, "w", encoding="utf-8") as f:
        f.write(html_content)


def main():
    ora_agg = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    stazioni_dati = {}
    errori = []

    for cod in ("S13103", "S11119"):
        stazioni_dati[cod] = {"partenze": [], "arrivi": []}
        for tipo in ("partenze", "arrivi"):
            try:
                grezzi = recupera_movimenti(cod, tipo)
                stazioni_dati[cod][tipo] = [normalizza_treno(x, tipo == "partenze") for x in grezzi]
            except Exception as e:
                errori.append(f"{cod} {tipo}: {e}")

    payload = {
        "stazioni": stazioni_dati,
        "errore": " | ".join(errori) if errori else "",
    }
    genera_html(payload, ora_agg)
    print(f"Generato {FILE_OUTPUT} ({ora_agg})")
    if errori:
        print("Dettagli avvisi:", payload["errore"])
    try:
        webbrowser.open("file://" + os.path.abspath(FILE_OUTPUT))
    except Exception:
        pass


if __name__ == "__main__":
    main()