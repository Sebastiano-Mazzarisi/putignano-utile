# Nome: Controlla-Palestra.py
# Descrizione: controlla se l'orario settimanale della palestra Joy Fit (PDF "Palestra-orari.pdf" su Google Drive)
#              e' cambiato rispetto a quello pubblicato in Putignano Utile. Confronta la data scritta nel titolo
#              del PDF e il contenuto del file con quelli salvati (dati.json e joyfit-settimana.pdf).
# Uso: python Controlla-Palestra.py         (lo lancia ogni ora Pubblica-Palestra.bat)
#      python Controlla-Palestra.py --forza (fa come se fosse cambiato)
# Uscita: codice 10 = orario cambiato (bisogna ricostruire e pubblicare), 0 = nessun cambiamento, 1 = errore.
# File letti: dati.json, joyfit-settimana.pdf (nella stessa cartella). Non modifica nessun file.
import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aggiorna_dati as ad   # stesse regole di lettura del PDF usate da aggiorna_dati.py


def main():
    forza = "--forza" in sys.argv
    print("Controllo dell'orario settimanale della palestra...")
    try:
        req = urllib.request.Request(ad.URL_PDF_JOYFIT, headers=ad.HEADERS)
        with urllib.request.urlopen(req, timeout=60) as resp:
            nuovo = resp.read()
        if not nuovo.startswith(b"%PDF"):
            raise ValueError("il file scaricato non e' un PDF (il file su Drive e' ancora condiviso con link?)")
        data_nuova = ad.leggi_orari_joyfit(nuovo).get("data_pdf", "")
    except Exception as e:
        print(f"ERRORE: {e}")
        return 1

    data_vecchia = ""
    try:
        with open(ad.OUTPUT_FILE, encoding="utf-8") as f:
            data_vecchia = (json.load(f).get("joyfit") or {}).get("data_pdf", "")
    except Exception:
        pass
    vecchio = b""
    if os.path.exists(ad.FILE_PDF_JOYFIT):
        with open(ad.FILE_PDF_JOYFIT, "rb") as f:
            vecchio = f.read()

    print(f"  Data nel titolo: pubblicata '{data_vecchia or '-'}', su Drive '{data_nuova or '-'}'")
    cambiata_data = data_nuova != data_vecchia
    cambiato_file = nuovo != vecchio
    if forza or cambiata_data or cambiato_file:
        motivo = "richiesto con --forza" if forza else ("data cambiata" if cambiata_data else "contenuto del PDF cambiato")
        print(f"ORARIO CAMBIATO ({motivo}): si ricostruisce tutto")
        return 10
    print("Nessun cambiamento")
    return 0


if __name__ == "__main__":
    sys.exit(main())
