"""Tempi.py - Putignano Utile
Scarica dal database (Firebase) i tempi di permanenza registrati dal sito
e li scrive in Tempi.csv, una riga per ogni sessione di un dispositivo.
Poi legge Tempi.csv e crea Tempi.html: una tabella ordinabile cliccando
sull'intestazione di qualsiasi colonna.

Colonne: Data;Ora;Inizio;Emergenze;Farmacie;...;Notizie;Impostazioni;Codice;Dispositivo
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
                   "Decessi", "Notizie", "Impostazioni"]


def leggi(percorso):
    with urllib.request.urlopen(f"{BASE_URL}/{percorso}.json", timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def _mmss(sec):
    sec = int(sec)
    if sec <= 0:
        return ""
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def crea_html(csv_path, html_path, sep=";"):
    """Legge Tempi.csv e scrive Tempi.html con la tabella ordinabile."""
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        righe = list(csv.reader(f, delimiter=sep))
    if not righe:
        return 0
    testa, dati = righe[0], [r for r in righe[1:] if r]
    i_cod, i_disp = testa.index("Codice"), testa.index("Dispositivo")
    videate = testa[2:i_cod]

    def num(x):
        try:
            return int(float(x or 0))
        except ValueError:
            return 0

    totali = [0] * len(videate)
    dispositivi, codici = {}, set()
    corpo = []
    for r in dati:
        secondi = [num(v) for v in r[2:i_cod]]
        tot = sum(secondi)
        for k, v in enumerate(secondi):
            totali[k] += v
        dispositivi[r[i_disp]] = dispositivi.get(r[i_disp], 0) + 1
        codici.add(r[i_cod])
        g, m, a = (r[0].split("/") + ["", "", ""])[:3]
        chiave_data = f"{a}{m}{g}{r[1].replace(':', '')}"
        celle = [f'<td data-v="{chiave_data}">{html.escape(r[0])}</td>',
                 f'<td data-v="{chiave_data}">{html.escape(r[1])}</td>']
        celle += [f'<td class="n" data-v="{v}">{_mmss(v)}</td>' for v in secondi]
        celle.append(f'<td class="n tot" data-v="{tot}">{_mmss(tot)}</td>')
        celle.append(f'<td class="cod" data-v="{html.escape(r[i_cod])}" title="{html.escape(r[i_cod])}">{html.escape(r[i_cod][:8])}</td>')
        celle.append(f'<td data-v="{html.escape(r[i_disp])}">{html.escape(r[i_disp])}</td>')
        corpo.append("<tr>" + "".join(celle) + "</tr>")

    n = len(dati)
    tot_gen = sum(totali)
    intest = ["Data", "Ora"] + videate + ["Totale", "Codice", "Dispositivo"]
    tipi = ["t", "t"] + ["n"] * (len(videate) + 1) + ["t", "t"]
    th = "".join(f'<th data-tipo="{t}" title="Clicca per ordinare">{html.escape(c)}<span class="freccia"></span></th>'
                 for c, t in zip(intest, tipi))
    piede = ('<tr><td colspan="2">Totale</td>' + "".join(f'<td class="n">{_mmss(v)}</td>' for v in totali)
             + f'<td class="n tot">{_mmss(tot_gen)}</td><td colspan="2"></td></tr>'
             + '<tr><td colspan="2">Media per sessione</td>'
             + "".join(f'<td class="n">{_mmss(round(v / n)) if n else ""}</td>' for v in totali)
             + f'<td class="n tot">{_mmss(round(tot_gen / n)) if n else ""}</td><td colspan="2"></td></tr>')
    riepilogo = " · ".join(f"{k}: {v}" for k, v in sorted(dispositivi.items(), key=lambda x: -x[1]))
    adesso = datetime.now().strftime("%d/%m/%Y %H:%M")

    pagina = f"""<!DOCTYPE html>
<html lang="it"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Putignano Utile - Tempi di permanenza</title>
<style>
 body {{ font-family: "Segoe UI", Arial, sans-serif; margin: 18px; color: #0f172a; background: #f8fafc; }}
 h1 {{ font-size: 1.4rem; margin: 0 0 4px; color: #1e3a8a; }}
 .info {{ color: #475569; margin-bottom: 12px; font-size: .92rem; }}
 .info b {{ color: #0f172a; }}
 .contenitore {{ overflow: auto; max-height: calc(100vh - 130px); border: 1px solid #cbd5e1; border-radius: 10px; background: #fff; }}
 table {{ border-collapse: collapse; font-size: .85rem; white-space: nowrap; }}
 th, td {{ padding: 5px 9px; border-bottom: 1px solid #e2e8f0; }}
 th {{ position: sticky; top: 0; background: #1e3a8a; color: #fff; cursor: pointer; user-select: none; z-index: 1; }}
 th:hover {{ background: #2563eb; }}
 th .freccia {{ display: inline-block; width: 1em; margin-left: 3px; }}
 tbody tr:nth-child(even) {{ background: #f1f5f9; }}
 tbody tr:hover {{ background: #fef9c3; }}
 td.n {{ text-align: right; font-variant-numeric: tabular-nums; }}
 td.tot {{ font-weight: 700; background: #eef2ff; }}
 td.cod {{ font-family: Consolas, monospace; color: #475569; }}
 tfoot td {{ position: sticky; bottom: 0; background: #e2e8f0; font-weight: 700; }}
 tfoot tr:first-child td {{ bottom: 29px; }}
 .nota {{ color: #64748b; font-size: .8rem; margin-top: 8px; }}
</style></head><body>
<h1>Putignano Utile – Tempi di permanenza</h1>
<div class="info">Sessioni: <b>{n}</b> · Dispositivi diversi: <b>{len(codici)}</b> · Tempo totale: <b>{_mmss(tot_gen) or "0:00"}</b> · {html.escape(riepilogo)} · aggiornato il {adesso}</div>
<div class="contenitore"><table id="t">
<thead><tr>{th}</tr></thead>
<tbody>{"".join(corpo)}</tbody>
<tfoot>{piede}</tfoot>
</table></div>
<div class="nota">Tempi in minuti:secondi (ore:minuti:secondi oltre l'ora); cella vuota = 0. Clicca su un'intestazione per ordinare, clicca di nuovo per invertire. Passa sul codice per vederlo intero.</div>
<script>
(function () {{
  const t = document.getElementById("t"), corpo = t.tBodies[0], th = t.tHead.rows[0].cells;
  let col = 0, su = false;
  function ordina(c) {{
    su = (c === col) ? !su : (th[c].dataset.tipo === "t");
    col = c;
    const num = th[c].dataset.tipo === "n";
    const righe = Array.from(corpo.rows);
    righe.sort((a, b) => {{
      let x = a.cells[c].dataset.v, y = b.cells[c].dataset.v;
      if (num) {{ x = +x; y = +y; }}
      const r = num ? x - y : x.localeCompare(y, "it");
      return su ? r : -r;
    }});
    righe.forEach(r => corpo.appendChild(r));
    Array.from(th).forEach((h, i) => h.querySelector(".freccia").textContent = i === c ? (su ? "▲" : "▼") : "");
  }}
  Array.from(th).forEach((h, i) => h.addEventListener("click", () => ordina(i)));
  col = 0; su = true; ordina(0);   // all'apertura: sessioni più recenti in alto
}})();
</script>
</body></html>
"""
    Path(html_path).write_text(pagina, encoding="utf-8")
    return n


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
        w.writerow(["Data", "Ora"] + colonne + ["Codice", "Dispositivo"])
        for s in sessioni:
            d = s.get("durate") or {}
            w.writerow([s.get("data", ""), s.get("ora", "")] + [int(d.get(c, 0) or 0) for c in colonne]
                       + [s.get("codice", ""), s.get("dispositivo", "")])
    print(f"Sessioni scritte: {len(sessioni)}  ->  {a.out}")
    crea_html(a.out, html_path, a.sep)
    print(f"Tabella creata  ->  {html_path}")


if __name__ == "__main__":
    main()
