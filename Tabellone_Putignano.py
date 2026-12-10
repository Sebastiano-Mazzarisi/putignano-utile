# Nome.py: Tabellone_Putignano.py
# Data e ora ultima modifica: 2026-12-10 18:06
# Descrizione: Tabellone ferroviario sempre acceso per Putignano (S13103) a due colonne (Arrivi e Partenze) senza binari, da 2 ore fa a fine giornata
# File di input: Nessuno (chiamata HTTP a endpoint JSON ViaggiaTreno)
# File di output: Tabellone_Putignano.html
# Parametri: CODICE_STAZIONE ("S13103"), FILE_OUTPUT ("Tabellone_Putignano.html"), INTERVALLO_AGGIORNAMENTO_SEC (60)

from datetime import datetime, timedelta
from html import escape
from urllib.parse import quote
import os
import time
import webbrowser
import requests

CODICE_STAZIONE = "S13103"  # Putignano
FILE_OUTPUT = "Tabellone_Putignano.html"
INTERVALLO_AGGIORNAMENTO_SEC = 60
BASE_URL = "http://www.viaggiatreno.it/infomobilita/resteasy/viaggiatreno"
HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json, text/plain, */*",
}

MESI_EN = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
GIORNI_EN = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def format_timestamp_vt(dt_obj: datetime) -> str:
    offset = dt_obj.strftime("%z") or "+0100"
    return (
        f"{GIORNI_EN[dt_obj.weekday()]} {MESI_EN[dt_obj.month]} {dt_obj.day:02d} {dt_obj.year} "
        f"{dt_obj.strftime('%H:%M:%S')} GMT{offset}"
    )


def format_orario(timestamp_ms) -> str:
    if not timestamp_ms:
        return "--:--"
    return datetime.fromtimestamp(timestamp_ms / 1000).strftime("%H:%M")


def recupera_finestra(tipo_movimento: str, dt_riferimento: datetime) -> list:
    data_str = format_timestamp_vt(dt_riferimento)
    endpoint = f"{BASE_URL}/{tipo_movimento}/{CODICE_STAZIONE}/{quote(data_str, safe='')}"
    resp = requests.get(endpoint, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    dati = resp.json()
    return dati if isinstance(dati, list) else []


def recupera_giornata_da_due_ore_fa(tipo_movimento: str) -> list:
    """
    Recupera tutti i treni da 2 ore fa fino a fine giornata (23:59),
    interrogando finestre successive di 2 ore e rimuovendo i duplicati.
    """
    now = datetime.now().astimezone()
    inizio = now - timedelta(hours=2)
    fine_giornata = now.replace(hour=23, minute=59, second=59, microsecond=0)

    treni_unici = {}
    cursore = inizio
    while cursore <= fine_giornata:
        lista = recupera_finestra(tipo_movimento, cursore)
        for t in lista:
            if not isinstance(t, dict):
                continue
            num = str(t.get("numeroTreno") or "")
            ts = (
                (t.get("orarioArrivo") if tipo_movimento == "arrivi" else t.get("orarioPartenza"))
                or t.get("orarioPartenza")
                or t.get("orarioArrivo")
            )

            if isinstance(ts, (int, float)) and ts > 0:
                dt_treno = datetime.fromtimestamp(ts / 1000).astimezone()
                if dt_treno < inizio or dt_treno > fine_giornata:
                    continue
                chiave = f"{num}_{int(ts)}"
            else:
                chiave = f"{num}_{len(treni_unici)}"

            treni_unici[chiave] = t

        cursore += timedelta(hours=2)

    def chiave_ordinamento(item):
        val = (
            (item.get("orarioArrivo") if tipo_movimento == "arrivi" else item.get("orarioPartenza"))
            or item.get("orarioPartenza")
            or item.get("orarioArrivo")
        )
        return int(val) if isinstance(val, (int, float)) else 0

    risultato = list(treni_unici.values())
    risultato.sort(key=chiave_ordinamento)
    return risultato


def estrai_riga(t: dict, is_partenza: bool) -> dict:
    localita = (t.get("destinazione") if is_partenza else t.get("origine")) or "N/D"
    num = str(t.get("numeroTreno") or "").strip()
    cat = str(t.get("categoriaDescrizione") or t.get("categoria") or "").strip()
    sigla = f"{cat} {num}".strip()

    ts_orario = (t.get("orarioPartenza") if is_partenza else t.get("orarioArrivo")) or t.get("orarioPartenza")
    orario = format_orario(ts_orario)

    ritardo_raw = t.get("ritardo")
    ritardo = int(ritardo_raw) if isinstance(ritardo_raw, (int, float)) else 0
    soppresso = t.get("provvedimento") == 1

    if soppresso:
        ritardo_testo = "SOPPRESSO"
        classe_ritardo = "soppresso"
    elif ritardo > 0:
        ritardo_testo = f"+{ritardo}'"
        classe_ritardo = "ritardo"
    elif ritardo == 0:
        ritardo_testo = "IN ORARIO"
        classe_ritardo = "regolare"
    else:
        ritardo_testo = f"{ritardo}'"
        classe_ritardo = "regolare"

    return {
        "localita": str(localita).upper(),
        "sigla": sigla,
        "orario": orario,
        "ritardo": ritardo_testo,
        "classe_ritardo": classe_ritardo,
    }


def costruisci_colonna_html(titolo: str, intestazione_luogo: str, treni: list, is_partenza: bool) -> str:
    if not treni:
        righe_html = '<tr><td colspan="3" class="vuoto">NESSUN TRENO PREVISTO NELLA FASCIA ORARIA</td></tr>'
    else:
        righe = []
        for idx, t in enumerate(treni):
            r = estrai_riga(t, is_partenza)
            classe_riga = "pari" if idx % 2 == 0 else "dispari"
            righe.append(
                f"<tr class='{classe_riga}'>"
                f"<td class='luogo'>{escape(r['localita'])} <span class='num-treno'>({escape(r['sigla'])})</span></td>"
                f"<td class='orario'>{escape(r['orario'])}</td>"
                f"<td class='ritardo-col {r['classe_ritardo']}'>{escape(r['ritardo'])}</td>"
                f"</tr>"
            )
        righe_html = "\n".join(righe)

    return f"""
    <section class="colonna">
        <div class="col-header">
            <h2>{escape(titolo)}</h2>
            <span class="conteggio">{len(treni)} treni</span>
        </div>
        <div class="table-wrap">
            <table>
                <thead>
                    <tr>
                        <th>{escape(intestazione_luogo)}</th>
                        <th class="c-ora">Orario</th>
                        <th class="c-rit">Ritardo</th>
                    </tr>
                </thead>
                <tbody>
                    {righe_html}
                </tbody>
            </table>
        </div>
    </section>
    """


def genera_html(arrivi: list, partenze: list, ora_aggiornamento: str, avviso_errore: str = ""):
    col_arrivi = costruisci_colonna_html("ARRIVI", "Arrivo da", arrivi, is_partenza=False)
    col_partenze = costruisci_colonna_html("PARTENZE", "Partenza per", partenze, is_partenza=True)
    banner_errore = (
        f'<div class="errore-banner">Attenzione aggiornamento: {escape(avviso_errore)}</div>'
        if avviso_errore
        else ""
    )

    html_content = f"""<!DOCTYPE html>
<html lang="it">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta http-equiv="refresh" content="{INTERVALLO_AGGIORNAMENTO_SEC}">
    <title>Tabellone Stazione di Putignano</title>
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
            --err: #f87171;
        }}
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            background: var(--bg);
            color: var(--white);
            font-family: "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            padding: 12px;
        }}
        .board-header {{
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 10px;
            background: #090e1a;
            border: 2px solid var(--border);
            border-radius: 8px;
            padding: 12px 18px;
            margin-bottom: 12px;
        }}
        .station-title {{
            display: flex;
            align-items: baseline;
            gap: 12px;
        }}
        .station-title h1 {{
            font-size: 1.65rem;
            letter-spacing: 1px;
            color: var(--amber);
            text-transform: uppercase;
        }}
        .station-sub {{
            font-size: 0.95rem;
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
            letter-spacing: 1px;
        }}
        .last-sync {{
            font-size: 0.8rem;
            color: var(--muted);
        }}
        .errore-banner {{
            background: #3b0d0c;
            border: 1px solid var(--err);
            color: #fecaca;
            padding: 8px 14px;
            border-radius: 6px;
            margin-bottom: 12px;
            font-size: 0.9rem;
        }}
        .grid-due-colonne {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 14px;
        }}
        @media (max-width: 980px) {{
            .grid-due-colonne {{ grid-template-columns: 1fr; }}
        }}
        .colonna {{
            background: var(--panel);
            border: 2px solid var(--border);
            border-radius: 8px;
            overflow: hidden;
        }}
        .col-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            background: #162238;
            padding: 10px 14px;
            border-bottom: 2px solid var(--border);
        }}
        .col-header h2 {{
            font-size: 1.25rem;
            letter-spacing: 1.5px;
            color: var(--white);
        }}
        .conteggio {{
            font-size: 0.9rem;
            color: var(--amber);
            font-weight: 700;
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
            padding: 10px 10px;
            text-align: left;
            border-bottom: 2px solid var(--border);
        }}
        th.c-ora, td.orario {{ text-align: center; width: 92px; }}
        th.c-rit, td.ritardo-col {{ text-align: right; width: 124px; }}
        td {{
            padding: 11px 10px;
            border-bottom: 1px solid #1c2840;
            font-size: 1.05rem;
        }}
        tr.pari {{ background: var(--row-even); }}
        tr.dispari {{ background: var(--row-odd); }}
        .luogo {{
            font-weight: 700;
            letter-spacing: 0.3px;
        }}
        .num-treno {{
            font-weight: 500;
            font-size: 0.85rem;
            color: var(--muted);
        }}
        .orario {{
            font-weight: 800;
            font-variant-numeric: tabular-nums;
            color: var(--white);
        }}
        .ritardo-col {{
            font-weight: 800;
            font-variant-numeric: tabular-nums;
            white-space: nowrap;
        }}
        .regolare {{ color: var(--ok); }}
        .ritardo {{ color: var(--warn); }}
        .soppresso {{ color: var(--err); }}
        .vuoto {{
            text-align: center;
            color: var(--muted);
            padding: 24px;
            font-weight: 600;
        }}
    </style>
</head>
<body>
    <header class="board-header">
        <div class="station-title">
            <h1>Stazione di Putignano</h1>
            <span class="station-sub">Dalle ultime 2 ore fino a fine giornata</span>
        </div>
        <div class="clock-box">
            <div class="live-clock" id="orologio">--:--:--</div>
            <div class="last-sync">Dati aggiornati: {escape(ora_aggiornamento)}</div>
        </div>
    </header>

    {banner_errore}

    <main class="grid-due-colonne">
        {col_arrivi}
        {col_partenze}
    </main>

    <script>
        function aggiornaOrologio() {{
            const now = new Date();
            document.getElementById("orologio").textContent = now.toLocaleTimeString("it-IT");
        }}
        aggiornaOrologio();
        setInterval(aggiornaOrologio, 1000);
    </script>
</body>
</html>
"""
    with open(FILE_OUTPUT, "w", encoding="utf-8") as f:
        f.write(html_content)


def main():
    primo_avvio = True
    print(f"Avvio tabellone sempre acceso per Putignano ({CODICE_STAZIONE}). Premi CTRL+C per interrompere.")

    while True:
        ora_agg = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        try:
            arrivi = recupera_giornata_da_due_ore_fa("arrivi")
            partenze = recupera_giornata_da_due_ore_fa("partenze")
            genera_html(arrivi, partenze, ora_agg)
            print(f"[{ora_agg}] Aggiornato: {len(arrivi)} arrivi, {len(partenze)} partenze.")
        except Exception as e:
            print(f"[{ora_agg}] Errore recupero dati: {e}")
            if primo_avvio:
                genera_html([], [], ora_agg, avviso_errore=str(e))

        if primo_avvio:
            primo_avvio = False
            try:
                webbrowser.open("file://" + os.path.abspath(FILE_OUTPUT))
            except Exception:
                pass

        time.sleep(INTERVALLO_AGGIORNAMENTO_SEC)


if __name__ == "__main__":
    main()