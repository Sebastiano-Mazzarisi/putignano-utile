# Nome: Backup-Putignano.py
# Descrizione: copia di sicurezza COMPLETA del progetto Putignano Utile, da cui si può ripristinare tutto anche
#              perdendo il disco del PC. Crea un unico file zip in
#                  C:\Dropbox\Prog\Servizi\Backup\PutignanoUtile_backup_AAAA-MM-GG_HHMM.zip
#              (la cartella Backup è in Dropbox, quindi la copia finisce anche nel cloud; non va su GitHub
#              perché "Backup/" è in .gitignore). Lo zip contiene:
#                Servizi/      tutta la cartella del sito e dei programmi, compresa la storia Git (.git),
#                              la chiave treni-firma.txt e i file che restano solo sul PC (esclusa la cartella Backup)
#                TV/           il programma della Guida TV (C:\Dropbox\Prog\TV)
#                Firebase/     i dati di Putignano Utile sul database Firebase (statistiche, tempi, mi piace,
#                              suggerimenti, treni e voli), un file JSON per ramo + uno unico per l'importazione
#                Sistema/      versione di Python, pacchetti installati, attività pianificate e avvii automatici
#                              di Putignano Utile, stato di Git: servono a rimettere in piedi un PC nuovo
#                RIPRISTINO.md le istruzioni passo passo per ripristinare tutto
#              Alla fine controlla lo zip (lo rilegge per intero). Le copie vecchie non vengono mai cancellate,
#              a meno di chiederlo con --tieni N (solo quelle fatte da questo programma).
# Uso:         doppio clic su Backup-Putignano.bat, oppure  python Backup-Putignano.py
#              Opzioni: --senza-git  (esclude la storia Git, che comunque è su GitHub: zip più piccolo)
#                       --tieni N    (tiene solo le ultime N copie fatte da questo programma; predefinito: tutte)
# File temporanei: C:\Temp\Backup-Putignano (cancellati alla fine)
# Manuale: Manuale-Backup-Putignano.md

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path

try:                                    # certificati dei siti controllati da Windows (come in Treni-Putignano.py)
    import truststore
    truststore.inject_into_ssl()
except Exception:
    pass

SERVIZI = Path(__file__).resolve().parent                       # C:\Dropbox\Prog\Servizi
ALTRE_CARTELLE = {"TV": Path(r"C:\Dropbox\Prog\TV")}           # altre cartelle che fanno parte del progetto
CARTELLA_BACKUP = SERVIZI / "Backup"
TEMP = Path(r"C:\Temp\Backup-Putignano")
PREFISSO = "PutignanoUtile_backup_"
COPIE_DA_TENERE = 0          # 0 = non cancella mai le copie vecchie

FIREBASE = "https://imt-menu-default-rtdb.europe-west1.firebasedatabase.app/putignano-utile"
# rami di Firebase da salvare (sono quelli leggibili senza chiave; il resto del ramo "treni" si ricrea da solo)
RAMI_FIREBASE = ["totale", "giorni", "online", "provenienze", "dispositivi", "utenti", "tempi", "tempi_colonne",
                 "sessioni", "mipiace", "mipiace_nomi", "suggerimenti", "treni/dati"]

ESCLUSI_CARTELLE = {"Backup", "__pycache__"}                    # solo al primo livello di Servizi: Backup
ESCLUSI_NOMI = {"Thumbs.db", "desktop.ini", ".DS_Store"}
GIA_COMPRESSI = {".zip", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".mp3", ".mp4", ".m4a", ".glb", ".woff2",
                 ".pdf", ".docx", ".xlsx", ".pack", ".gz", ".ico"}


LOG = SERVIZI / "Backup-log.txt"          # registro dell'ultima copia (non va su GitHub: è in .gitignore)


def scrivi(testo):
    print(testo, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(testo + "\n")
    except Exception:
        pass


def comando(args):
    """Risultato di un comando di Windows (testo), senza mai fermare il backup."""
    try:
        r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
                           cwd=str(SERVIZI), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return (r.stdout or "") + (("\n" + r.stderr) if r.stderr else "")
    except Exception as e:
        return f"(comando non riuscito: {e})"


def leggi_firebase(ramo):
    req = urllib.request.Request(f"{FIREBASE}/{ramo}.json", headers={"User-Agent": "Putignano-Utile-Backup/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def salva_firebase(dest):
    """Un file per ramo + putignano-utile.json unico (stessa struttura del database, pronto da importare)."""
    dest.mkdir(parents=True, exist_ok=True)
    tutto, esito = {}, []
    for ramo in RAMI_FIREBASE:
        dati, errore = None, None
        for prova in range(3):
            try:
                dati, errore = leggi_firebase(ramo), None
                break
            except Exception as e:
                errore = e
                time.sleep(3)
        if errore is not None:
            esito.append(f"{ramo}: NON SALVATO ({errore})")
            continue
        (dest / (ramo.replace("/", "_") + ".json")).write_text(json.dumps(dati, ensure_ascii=False, indent=1), encoding="utf-8")
        nodo = tutto
        parti = ramo.split("/")
        for p in parti[:-1]:
            nodo = nodo.setdefault(p, {})
        nodo[parti[-1]] = dati
        esito.append(f"{ramo}: salvato ({len(json.dumps(dati)):,} caratteri)".replace(",", "."))
    (dest / "putignano-utile.json").write_text(json.dumps(tutto, ensure_ascii=False), encoding="utf-8")
    for nome in ("Regole.Firebase.Suggerimenti.txt",):
        if (SERVIZI / nome).exists():
            shutil.copy2(SERVIZI / nome, dest / nome)
    (dest / "LEGGIMI.txt").write_text(
        "Dati di Putignano Utile sul database Firebase (progetto imt-menu, ramo /putignano-utile),\n"
        f"salvati il {datetime.now():%d/%m/%Y alle %H:%M}.\n\n" + "\n".join(esito) + "\n\n"
        "putignano-utile.json contiene tutti i rami insieme, con la stessa struttura del database.\n"
        "Le regole di sicurezza del database non si possono leggere senza accesso da amministratore:\n"
        "restano nella console di Firebase (vedi RIPRISTINO.md).\n", encoding="utf-8")
    return esito


def salva_sistema(dest):
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "python.txt").write_text(f"{sys.version}\n{sys.executable}\n{platform.platform()}\n", encoding="utf-8")
    (dest / "pacchetti-python.txt").write_text(comando([sys.executable, "-m", "pip", "freeze"]), encoding="utf-8")
    attivita = comando(["schtasks", "/query", "/fo", "LIST", "/v"])
    blocchi = [b for b in attivita.split("\n\n") if "Putignano" in b]
    (dest / "attivita-pianificate.txt").write_text("\n\n".join(blocchi) or "(nessuna attività di Putignano Utile)", encoding="utf-8")
    for nome in ("Putignano Utile - Pubblica", "Putignano Utile - Decessi", "Putignano Utile - Palestra", "Putignano Utile - Backup"):
        xml = comando(["schtasks", "/query", "/tn", nome, "/xml"])
        if xml.lstrip().startswith("<?xml") or "<Task" in xml:
            (dest / (nome.replace(" ", "_") + ".xml")).write_text(xml, encoding="utf-8")
    avvio = Path(os.environ.get("APPDATA", "")) / r"Microsoft\Windows\Start Menu\Programs\Startup"
    copiati = []
    if avvio.exists():
        for f in avvio.iterdir():
            if "Putignano" in f.name and f.is_file():
                (dest / "Esecuzione-automatica").mkdir(exist_ok=True)
                shutil.copy2(f, dest / "Esecuzione-automatica" / f.name)
                copiati.append(f.name)
    git = "\n".join(comando(["git"] + a) for a in (["--version"], ["remote", "-v"], ["status", "-sb"], ["log", "-5", "--oneline"]))
    (dest / "git.txt").write_text(git, encoding="utf-8")
    return copiati


def file_da_copiare(radice, nome_in_zip, senza_git):
    for cartella, sottocartelle, files in os.walk(radice):
        rel = Path(cartella).relative_to(radice)
        if rel == Path("."):
            sottocartelle[:] = [d for d in sottocartelle if d not in ESCLUSI_CARTELLE and not (senza_git and d == ".git")]
        else:
            sottocartelle[:] = [d for d in sottocartelle if d != "__pycache__"]
        for f in files:
            if f in ESCLUSI_NOMI:
                continue
            p = Path(cartella) / f
            yield p, (Path(nome_in_zip) / rel / f).as_posix()


def main():
    ap = argparse.ArgumentParser(description="Copia di sicurezza completa di Putignano Utile")
    ap.add_argument("--senza-git", action="store_true", help="non includere la storia Git (.git)")
    ap.add_argument("--tieni", type=int, default=COPIE_DA_TENERE, help="tiene solo le ultime N copie fatte da questo programma (predefinito 0 = tutte)")
    opz = ap.parse_args()

    inizio = time.time()
    adesso = datetime.now()
    nome_zip = f"{PREFISSO}{adesso:%Y-%m-%d_%H%M}.zip"
    try:
        LOG.unlink()
    except Exception:
        pass
    scrivi(f"Copia di sicurezza di Putignano Utile - {adesso:%d/%m/%Y %H:%M}")
    scrivi("=" * 40)
    if TEMP.exists():
        shutil.rmtree(TEMP, ignore_errors=True)
    TEMP.mkdir(parents=True, exist_ok=True)
    CARTELLA_BACKUP.mkdir(parents=True, exist_ok=True)

    scrivi("1/5 Dati del database Firebase...")
    esito_fb = salva_firebase(TEMP / "Firebase")
    for r in esito_fb:
        scrivi("     " + r)
    scrivi("2/5 Python, pacchetti, attività pianificate, Git...")
    avvii = salva_sistema(TEMP / "Sistema")
    if (SERVIZI / "Manuale-Backup-Putignano.md").exists():          # il manuale contiene le istruzioni di ripristino
        shutil.copy2(SERVIZI / "Manuale-Backup-Putignano.md", TEMP / "RIPRISTINO.md")

    scrivi("3/5 Creazione dello zip (qualche minuto)...")
    temp_zip = TEMP / nome_zip
    contati, byte, saltati = 0, 0, []
    with zipfile.ZipFile(temp_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as z:
        sorgenti = [(SERVIZI, "Servizi")] + [(p, n) for n, p in ALTRE_CARTELLE.items() if p.exists()]
        for radice, nome in sorgenti:
            for p, arc in file_da_copiare(radice, nome, opz.senza_git):
                try:
                    modo = zipfile.ZIP_STORED if p.suffix.lower() in GIA_COMPRESSI else zipfile.ZIP_DEFLATED
                    z.write(p, arc, compress_type=modo)
                    contati += 1
                    byte += p.stat().st_size
                    if contati % 200 == 0:
                        scrivi(f"     {contati} file...")
                except Exception as e:
                    saltati.append(f"{arc}: {e}")
        for p in sorted((TEMP / "Firebase").rglob("*")) + sorted((TEMP / "Sistema").rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(TEMP).as_posix())
        if (TEMP / "RIPRISTINO.md").exists():
            z.write(TEMP / "RIPRISTINO.md", "RIPRISTINO.md")
        riepilogo = [f"Copia di sicurezza di Putignano Utile del {adesso:%d/%m/%Y alle %H:%M}",
                     f"File copiati: {contati} ({byte / 1e6:.1f} MB prima della compressione)",
                     "Storia Git: " + ("esclusa" if opz.senza_git else "inclusa"),
                     "Firebase:"] + ["  " + r for r in esito_fb] + \
                    ["Avvii automatici copiati: " + (", ".join(avvii) or "nessuno")] + \
                    (["File non copiati (in uso o illeggibili):"] + ["  " + s for s in saltati] if saltati else ["Nessun file saltato."])
        z.writestr("CONTENUTO.txt", "\n".join(riepilogo) + "\n")

    scrivi("4/5 Controllo dello zip...")
    with zipfile.ZipFile(temp_zip) as z:
        guasto = z.testzip()
        nomi = set(z.namelist())
    indispensabili = ["Servizi/index.html", "Servizi/.Pubblica.bat", "Servizi/Treni-Putignano.py", "Firebase/putignano-utile.json"]
    mancano = [n for n in indispensabili if n not in nomi]
    if guasto or mancano:
        scrivi(f"ERRORE: zip non valido ({guasto or ''} {' '.join(mancano)}). La copia NON è stata salvata.")
        return 1
    finale = CARTELLA_BACKUP / nome_zip
    shutil.move(str(temp_zip), str(finale))

    scrivi("5/5 Pulizia...")
    if opz.tieni > 0:
        copie = sorted(CARTELLA_BACKUP.glob(PREFISSO + "*.zip"))
        for vecchia in copie[:-opz.tieni]:
            try:
                vecchia.unlink()
                scrivi(f"     tolta la copia vecchia {vecchia.name}")
            except Exception:
                pass
    shutil.rmtree(TEMP, ignore_errors=True)

    scrivi("")
    scrivi(f"FATTO in {int(time.time() - inizio)} secondi: {finale}")
    scrivi(f"{contati} file, zip di {finale.stat().st_size / 1e6:.1f} MB" + (f", {len(saltati)} file saltati (vedi CONTENUTO.txt)" if saltati else ""))
    scrivi("La cartella Backup è in Dropbox: la copia viene caricata anche nel cloud.")
    persi = [r for r in esito_fb if "NON SALVATO" in r]
    if persi:
        scrivi("ATTENZIONE: alcuni dati di Firebase non sono stati salvati (connessione?):")
        for r in persi:
            scrivi("     " + r)
    return 0


if __name__ == "__main__":
    sys.exit(main())
