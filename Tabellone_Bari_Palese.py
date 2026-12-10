# Nome.py: Tabellone_Bari_Palese.py
# Data e ora ultima modifica: 2026-12-10 18:48
# Descrizione: Tabellone voli Bari Palese (LIBD/BRI) senza API tramite scraping della pagina FlightAware
# File di input: Pagina web FlightAware LIBD
# File di output: tabellone_aerei.html
# Parametri: URL_FONTE, FILE_OUTPUT ("tabellone_aerei.html"), INTERVALLO_AGGIORNAMENTO_SEC (300)

from datetime import datetime, timedelta
from html import escape
import json
import os
import re
import time
import webbrowser
from bs4 import BeautifulSoup
import requests

URL_FONTE = "https://www.flightaware.com/live/airport/LIBD"
FILE_OUTPUT = "tabellone_aerei.html"
INTERVALLO_AGGIORNAMENTO_SEC = 300
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "it-IT,it;q=0.9,en-US;q=0.8,en;q=0.7",
}


def parse_ora_12h_24h(testo_ora: str):
    """
    Converte stringhe tipo '08:25a CET' o '12:15p CET' in oggetto datetime di oggi (o None se non valido).
    """
    if not testo_ora:
        return None
    m = re.search(r"\b(\d{1,2}):(\d{2})\s*([ap])m?\b", testo_ora.strip(), re.IGNORECASE)
    if not m:
        return None
    ore = int(m.group(1))
    minuti = int(m.group(2))
    ampm = m.group(3).lower()

    if ampm == "p" and ore != 12:
        ore += 12
    elif ampm == "a" and ore == 12:
        ore = 0

    if ore > 23 or minuti > 59:
        return None

    now_dt = datetime.now().astimezone()
    return now_dt.replace(hour=ore, minute=minuti, second=0, microsecond=0)


def estrai_righe_tabella(table, is_partenza: bool):
    """
    Estrae i voli da una tabella HTML di FlightAware.
    Colonne tipiche: Ident | Type | From/To | Depart | Arrive
    """
    righe_estratte = []
    tbody = table.find("tbody") or table
    for tr in tbody.find_all("tr"):
        celle = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
        if len(celle) < 4:
            continue

        volo = celle[0].strip()
        scalo = celle[2].strip() if len(celle) >= 3 else "N/D"
        ora_dep = celle[3].strip() if len(celle) >= 4 else ""
        ora_arr = celle[4].strip() if len(celle) >= 5 else ""

        ora_rif_raw = ora_dep if is_partenza else ora_arr
        dt_rif = parse_ora_12h_24h(ora_rif_raw)

        orario_24h = dt_rif.strftime("%H:%M") if dt_rif else (ora_rif_raw or "--:--")
        luogo = f"{scalo} ({volo})" if volo else scalo

        righe_estratte.append(
            {
                "orario": orario_24h,
                "luogo": luogo,
                "ritardo": "IN ORARIO",
                "classe_ritardo": "regolare",
                "dt_rif": dt_rif,
                "ts_sort": int(dt_rif.timestamp()) if dt_rif else 0,
            }
        )
    return righe_estratte


def recupera_voli_da_web():
    """
    Scarica la pagina FlightAware di LIBD e filtra:
    - Arrivi: da 5 ore fa fino ad ora
    - Partenze: da 2 ore fa fino a fine giornata (23:59)
    """
    resp = requests.get(URL_FONTE, headers=HEADERS, timeout=25)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")
    tabelle = soup.find_all("table")

    now_dt = datetime.now().astimezone()
    inizio_arrivi = now_dt - timedelta(hours=5)
    fine_arrivi = now_dt

    inizio_partenze = now_dt - timedelta(hours=2)
    fine_partenze = now_dt.replace(hour=23, minute=59, second=59, microsecond=0)

    arrivi_filtrati = []
    partenze_filtrate = []

    for tbl in tabelle:
        intestazioni = " ".join(th.get_text(" ", strip=True).lower() for th in tbl.find_all("th"))
        if "from" in intestazioni and ("arrive" in intestazioni or "arr" in intestazioni):
            for item in estrai_righe_tabella(tbl, is_partenza=False):
                dt_v = item["dt_rif"]
                if dt_v is None or (inizio_arrivi <= dt_v <= fine_arrivi):
                    arrivi_filtrati.append(
                        {
                            "orario": item["orario"],
                            "luogo": item["luogo"],
                            "ritardo": item["ritardo"],
                            "classe_ritardo": item["classe_ritardo"],
                            "ts_sort": item["ts_sort"],
                        }
                    )
        elif "to" in intestazioni and ("depart" in intestazioni or "dep" in intestazioni):
            for item in estrai_righe_tabella(tbl, is_partenza=True):
                dt_v = item["dt_rif"]
                if dt_v is None or (inizio_partenze <= dt_v <= fine_partenze):
                    partenze_filtrate.append(
                        {
                            "orario": item["orario"],
                            "luogo": item["luogo"],
                            "ritardo": item["ritardo"],
                            "classe_ritardo": item["classe_ritardo"],
                            "ts_sort": item["ts_sort"],
                        }
                    )

    arrivi_filtrati.sort(key=lambda x: x["ts_sort"])
    partenze_filtrate.sort(key=lambda x: x["ts_sort"])
    return arrivi_filtrati, partenze_filtrate


def costruisci_tabella_html(titolo: str, intestazione_luogo: str, voli: list, id_tbody: str) -> str:
    if not voli:
        righe_html = '<tr><td colspan="3" class="vuoto">NESSUN VOLO DISPONIBILE NELLA FASCIA ORARIA</td></tr>'
    else:
        righe = []
        for idx, volo in enumerate(voli):
            classe_riga = "pari" if idx % 2 == 0 else "dispari"
            righe.append(
                f"<tr class='{classe_riga}'>"
                f"<td class='orario'>{escape(str(volo['orario']))}</td>"
                f"<td class='luogo'>{escape(str(volo['luogo']))}</td>"
                f"<td class='ritardo-col {escape(str(volo['classe_ritardo']))}'>{escape(str(volo['ritardo']))}</td>"
                f"</tr>"
            )
        righe_html = "\n".join(righe)

    return f"""
    <section class="pannello">
        <div class="pannello-header">
            <h2>{escape(titolo)}</h2>
            <span class="conteggio">{len(voli)} voli</span>
        </div>
        <div class="table-wrap">
            <table>
                <thead>
                    <tr>
                        <th class="c-ora">Orario</th>
                        <th>{escape(intestazione_luogo)}</th>
                        <th class="c-rit">Ritardo</th>
                    </tr>
                </thead>
                <tbody id="{escape(id_tbody)}">
                    {righe_html}
                </tbody>
            </table>
        </div>
    </section>
    """


def genera_html(arrivi: list, partenze: list, ora_aggiornamento: str, avviso_errore: str = ""):
    tabella_arrivi = costruisci_tabella_html("ARRIVI (ULTIME 5 ORE FINO AD ORA)", "Arrivo da", arrivi, "bodyArrivi")
    tabella_partenze = costruisci_tabella_html("PARTENZE (DA 2 ORE FA A FINE GIORNATA)", "Partenza per", partenze, "bodyPartenze")

    banner_errore = (
        f'<div class="errore-banner">Avviso dati: {escape(avviso_errore)} '
        f'<button type="button" class="btn-demo" onclick="caricaEsempio()">Carica dati di esempio</button></div>'
        if avviso_errore
        else ""
    )

    dati_esempio = json.dumps(
        {
            "arrivi": [
                {"orario": "14:10", "luogo": "Roma Fiumicino (ITY1603)", "ritardo": "IN ORARIO", "classe_ritardo": "regolare"},
                {"orario": "16:25", "luogo": "Milano Malpensa (RYR278)", "ritardo": "+15'", "classe_ritardo": "ritardo"},
                {"orario": "18:15", "luogo": "Bologna (RYR549)", "ritardo": "IN ORARIO", "classe_ritardo": "regolare"},
            ],
            "partenze": [
                {"orario": "17:10", "luogo": "Milano Linate (ITY1638)", "ritardo": "IN ORARIO", "classe_ritardo": "regolare"},
                {"orario": "19:40", "luogo": "Torino (RYR6181)", "ritardo": "+8'", "classe_ritardo": "ritardo"},
                {"orario": "21:50", "luogo": "Venezia (RYR5646)", "ritardo": "IN ORARIO", "classe_ritardo": "regolare"},
            ],
        },
        ensure_ascii=False,
    ).replace("</", "<\\/")

    html_content = f"""<!DOCTYPE html>
<html lang="it">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta http-equiv="refresh" content="{INTERVALLO_AGGIORNAMENTO_SEC}">
    <title>Tabellone Voli Bari Palese</title>
    <style>
        :root {{
            --bg: #05080f;
            --panel: #0b1220;
            --row-even: #0f172a;
            --row-odd: #131d33;
            --border: #24324d;
            --amber: #fbbf24;
            --white: #f8fafc;
            --muted: #94a3b8;
            --ok: #4ade80;
            --warn: #fb923c;
        }}
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            background: var(--bg);
            color: var(--white);
            font-family: "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            padding: 14px;
        }}
        .board-header {{
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 12px;
            background: #090e1a;
            border: 2px solid var(--border);
            border-radius: 8px;
            padding: 12px 18px;
            margin-bottom: 14px;
        }}
        .station-title h1 {{
            font-size: 1.65rem;
            letter-spacing: 1px;
            color: var(--amber);
            text-transform: uppercase;
        }}
        .station-sub {{
            font-size: 0.92rem;
            color: var(--muted);
        }}
        .clock-box {{
            text-align: right;
            font-variant-numeric: tabular-nums;
        }}
        .live-clock {{
            font-size: 1.75rem;
            font-weight: 800;
            color: var(--amber);
        }}
        .last-sync {{
            font-size: 0.8rem;
            color: var(--muted);
        }}
        .errore-banner {{
            background: #2b1808;
            border: 1px solid var(--warn);
            color: #fed7aa;
            padding: 10px 14px;
            border-radius: 6px;
            margin-bottom: 14px;
            font-size: 0.92rem;
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 10px;
        }}
        .btn-demo {{
            background: var(--amber);
            color: #090e1a;
            border: none;
            border-radius: 6px;
            padding: 6px 12px;
            font-weight: 700;
            cursor: pointer;
        }}
        .stack-verticale {{
            display: flex;
            flex-direction: column;
            gap: 18px;
        }}
        .pannello {{
            background: var(--panel);
            border: 2px solid var(--border);
            border-radius: 8px;
            overflow: hidden;
        }}
        .pannello-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            background: #162238;
            padding: 10px 16px;
            border-bottom: 2px solid var(--border);
        }}
        .pannello-header h2 {{
            font-size: 1.2rem;
            letter-spacing: 1px;
        }}
        .conteggio {{
            color: var(--amber);
            font-weight: 700;
            font-size: 0.92rem;
        }}
        .table-wrap {{
            overflow-x: auto;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
        }}
        th {{
            background: #0a101d;
            color: var(--amber);
            font-size: 0.85rem;
            text-transform: uppercase;
            letter-spacing: 0.6px;
            padding: 10px 12px;
            text-align: left;
            border-bottom: 2px solid var(--border);
        }}
        th.c-ora, td.orario {{ text-align: center; width: 96px; }}
        th.c-rit, td.ritardo-col {{ text-align: right; width: 128px; }}
        td {{
            padding: 11px 12px;
            border-bottom: 1px solid #1c2840;
            font-size: 1.05rem;
        }}
        tr.pari {{ background: var(--row-even); }}
        tr.dispari {{ background: var(--row-odd); }}
        .orario {{
            font-weight: 800;
            font-variant-numeric: tabular-nums;
        }}
        .luogo {{
            font-weight: 700;
        }}
        .ritardo-col {{
            font-weight: 800;
            font-variant-numeric: tabular-nums;
            white-space: nowrap;
        }}
        .regolare {{ color: var(--ok); }}
        .ritardo {{ color: var(--warn); }}
        .vuoto {{
            text-align: center;
            color: var(--muted);
            padding: 22px;
            font-weight: 600;
        }}
    </style>
</head>
<body>
    <header class="board-header">
        <div class="station-title">
            <h1>Aeroporto di Bari Palese (BRI / LIBD)</h1>
            <span class="station-sub">Arrivi: ultime 5 ore fino ad ora • Partenze: da 2 ore fa a fine giornata</span>
        </div>
        <div class="clock-box">
            <div class="live-clock" id="orologio">--:--:--</div>
            <div class="last-sync">Dati aggiornati: {escape(ora_aggiornamento)}</div>
        </div>
    </header>

    {banner_errore}

    <main class="stack-verticale">
        {tabella_arrivi}
        {tabella_partenze}
    </main>

    <script>
        const DATI_ESEMPIO = {dati_esempio};

        function aggiornaOrologio() {{
            const now = new Date();
            document.getElementById("orologio").textContent = now.toLocaleTimeString("it-IT");
        }}
        aggiornaOrologio();
        setInterval(aggiornaOrologio, 1000);

        function caricaEsempio() {{
            renderRighe("bodyArrivi", DATI_ESEMPIO.arrivi);
            renderRighe("bodyPartenze", DATI_ESEMPIO.partenze);
        }}

        function renderRighe(tbodyId, elenco) {{
            const tbody = document.getElementById(tbodyId);
            if (!tbody) return;
            if (!elenco || !elenco.length) {{
                tbody.innerHTML = '<tr><td colspan="3" class="vuoto">NESSUN VOLO DISPONIBILE NELLA FASCIA ORARIA</td></tr>';
                return;
            }}
            tbody.innerHTML = elenco.map((v, i) => {{
                const cls = i % 2 === 0 ? "pari" : "dispari";
                return `<tr class="${{cls}}"><td class="orario">${{v.orario}}</td><td class="luogo">${{v.luogo}}</td><td class="ritardo-col ${{v.classe_ritardo}}">${{v.ritardo}}</td></tr>`;
            }}).join("");
        }}
    </script>
</body>
</html>
"""
    with open(FILE_OUTPUT, "w", encoding="utf-8") as f:
        f.write(html_content)


def main():
    primo_avvio = True
    cache_arrivi = []
    cache_partenze = []
    ultimo_agg_ok = datetime.now().strftime("%d/%m/%Y %H:%M:%S")

    print(f"Avvio tabellone voli Bari Palese (senza API) -> {FILE_OUTPUT}. Premi CTRL+C per fermare.")

    while True:
        ora_tentativo = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        avviso = ""

        try:
            arrivi_new, partenze_new = recupera_voli_da_web()
            if arrivi_new or partenze_new:
                cache_arrivi = arrivi_new
                cache_partenze = partenze_new
                ultimo_agg_ok = ora_tentativo
            else:
                avviso = "Pagina letta, ma nessuna riga volo trovata (possibile struttura dinamica o filtro HTTP)."
        except Exception as e:
            avviso = str(e)
            print(f"[{ora_tentativo}] Errore lettura pagina: {avviso}")

        genera_html(cache_arrivi, cache_partenze, ultimo_agg_ok, avviso_errore=avviso)
        print(
            f"[{ora_tentativo}] Aggiornato {FILE_OUTPUT}: "
            f"{len(cache_arrivi)} arrivi, {len(cache_partenze)} partenze (ultimo ok: {ultimo_agg_ok})."
        )

        if primo_avvio:
            primo_avvio = False
            try:
                webbrowser.open("file://" + os.path.abspath(FILE_OUTPUT))
            except Exception:
                pass

        time.sleep(INTERVALLO_AGGIORNAMENTO_SEC)


if __name__ == "__main__":
    main()