"""Cerca automaticamente i decessi di Putignano degli ultimi 30 giorni.

Fonti:
  1. Funer24, pagina della citta' (tutte le agenzie che pubblicano su Funer24)
  2. Pagine Facebook pubbliche delle agenzie di Putignano (lette senza login)
  3. Google News (necrologi online)
  4. Monopoli Times, sezione Necrologi di Putignano (letta direttamente, con testo completo e agenzia)
  5. Portali di necrologi con una pagina dedicata a Putignano: Ricordi di Vita e VIVIX
I manifesti vengono letti localmente con Tesseract (nessun servizio OCR esterno).
Output: decessi.json, decessi.js e Decessi.html (pagina di controllo).
Manuale: Manuale-Aggiorna_Decessi.md
"""
from __future__ import annotations

import argparse, hashlib, html, io, json, os, re, shutil, sys, tempfile, time, unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote_plus, urljoin, urlsplit, urlunsplit, parse_qsl, urlencode

try:
    import feedparser, pytesseract, requests
    from bs4 import BeautifulSoup
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps
except ImportError as e:  # messaggio chiaro invece di un errore tecnico
    sys.exit(f"Manca una libreria ({e.name}). Installa con:\n"
             "  python -m pip install requests beautifulsoup4 feedparser pytesseract pillow playwright opencv-python")

try: sys.stdout.reconfigure(errors="replace")  # niente crash per lettere accentate nel log
except Exception: pass

BASE = Path(__file__).resolve().parent
JSON_FILE, JS_FILE, HTML_FILE = BASE / "decessi.json", BASE / "decessi.js", BASE / "Decessi.html"
CORREZIONI = BASE / "decessi-correzioni.json"
# Cache OCR fuori da Dropbox (file temporanei solo in C:\Temp)
CACHE = Path(os.getenv("DECESSI_CACHE") or (r"C:\Temp\Putignano-Utile\cache_decessi" if os.name == "nt"
             else Path(tempfile.gettempdir()) / "Putignano-Utile" / "cache_decessi"))
VECCHIA_CACHE = BASE / ".cache_decessi"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128.0 Safari/537.36", "Accept-Language": "it-IT,it;q=0.9"}

# --- Fonti (per aggiungere un'agenzia basta una riga qui) ---------------------------------
FUNER24_CITTA = "https://app.funer24.com/necrologi/putignano/"
FB_PAGES = [
    ("Onoranze Funebri F.lli Pinto", "https://www.facebook.com/100057272326578/"),
    ("La Flora di Fanigliuolo", "https://www.facebook.com/61553841729881/"),
    ("Agenzia Funebre Giuseppe", "https://www.facebook.com/100063614736774/"),
]
# Portali con una pagina dei necrologi di Putignano: (nome, pagina elenco, schema dei link ai singoli necrologi).
# Si aprono solo i necrologi della sezione di Putignano (i portali mostrano anche annunci di altri comuni).
PORTALI = [
    ("Ricordi di Vita", "https://www.ricordidivita.it/bari-e-provincia/putignano/necrologi",
     r"/bari-e-provincia/putignano/necrologi/[a-z0-9-]+-\d+\.html"),
    ("VIVIX", "https://vivix.it/defunti-putignano", r"^(?:https?://vivix\.it)?/d-\d+$"),
]
# Necrologi24 Putignano non serve: ripubblica solo annunci gia' presenti su Funer24.
# Giornali online fatti con WordPress: necrologi della categoria della citta' (nome sito, indirizzo, categoria)
WP_SITI = [
    ("Monopoli Times", "https://www.monopolitimes.com", "Putignano"),
]

MESI = {n: i + 1 for i, n in enumerate("gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split())}
RE_MESI = "|".join(MESI)
PARENTI = "moglie marito figli figlie figlio figlia nipoti nipote pronipoti fratello fratelli sorella sorelle cognati cognate cognato cognata nuora genero familiari parenti".split()
NON_NOMI = {"necrologio", "necrologi", "ricordi", "anni", "onoranze", "funebri", "agenzia", "annuncio", "lutto", "putignano", "flora", "servizi"}
# Post/manifesti che NON sono un nuovo decesso
RE_NON_DECESSO = re.compile(r"anniversari|trigesim|trigseim|ringraziamento|ricorrenza|\bmesi? dalla|\banni dalla|promozion|preventiv|€", re.I)
# Parole tipiche dell'annuncio di morte
RE_DECESSO = re.compile(r"lasciat|mancare|mancat|addormentat|spent[oa]|tornat[oa] alla casa|salit[oa] al cielo|scompars|ne danno|annunci|vita terrena|serenamente", re.I)
S = requests.Session(); S.headers.update(HEADERS)
SCARTATI = set()   # link scartati in questo giro: tolti anche dalle voci salvate prima
AVVISI = []   # problemi non bloccanti da mostrare in rosso nella pagina di controllo
FOTO_DIR = BASE / "foto-decessi"   # foto ritagliate, pubblicate con il sito
FOTO_LATO = 600                     # lato massimo in pixel (nitide anche ingrandite sul telefono)
try:
    import cv2, numpy as np     # facoltativo: senza OpenCV le foto non vengono ritagliate
    _haar = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml" if hasattr(cv2, "data") else None
    CASC = cv2.CascadeClassifier(str(_haar)) if _haar and _haar.exists() else None
except ImportError:
    cv2 = None; CASC = None


def get(url):
    r = S.get(url, timeout=25, allow_redirects=True); r.raise_for_status(); return r


def get_json(url, pausa=6):
    """Dati JSON di un sito. A volte il sito risponde con una pagina al posto dei dati (manutenzione, controllo, sovraccarico):
    si riprova altre due volte e, se continua, l'errore dice che cosa ha risposto."""
    for prova in range(3):
        if prova: time.sleep(pausa * prova)
        r = get(url)
        try: return r.json()
        except ValueError: pass
    m = re.search(r"<title[^>]*>(.*?)</title>", r.text, re.I | re.S)
    cosa = f"una pagina web ({pulisci(m[1])[:60]})" if m else "una risposta vuota" if not r.text.strip() else "un testo non riconosciuto: " + pulisci(r.text)[:60]
    raise RuntimeError(f"{urlsplit(url).netloc} non ha dato i dati: ha risposto con {cosa}")


def pulisci(s):
    return re.sub(r"\s+", " ", html.unescape(s or "").replace("\u00ad", "")).strip(" ,;.-")


# --- OCR ------------------------------------------------------------------------------------
def configura_ocr():
    for p in (os.getenv("TESSERACT_CMD", ""), r"C:\Program Files\Tesseract-OCR\tesseract.exe", r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"):
        if p and Path(p).is_file(): pytesseract.pytesseract.tesseract_cmd = p; return
    if not shutil.which("tesseract"):
        print("[AVVISO] Tesseract non trovato: i manifesti non verranno letti (vedi manuale).")


def migra_cache():
    """Sposta la vecchia cache dalla cartella Dropbox a C:\\Temp e la rimuove da Dropbox."""
    CACHE.mkdir(parents=True, exist_ok=True)
    if VECCHIA_CACHE.is_dir():
        for f in VECCHIA_CACHE.glob("*.txt"):
            if not (CACHE / f.name).exists(): shutil.copy2(f, CACHE / f.name)
        shutil.rmtree(VECCHIA_CACHE, ignore_errors=True)


def prepara(im):
    im = im.convert("RGB")
    if im.width < 1500:
        k = min(3, 1800 / im.width); im = im.resize((int(im.width*k), int(im.height*k)), Image.Resampling.LANCZOS)
    im = ImageOps.autocontrast(ImageOps.grayscale(im), cutoff=1)
    return ImageEnhance.Contrast(im).enhance(1.35).filter(ImageFilter.SHARPEN)


ESCLUSE_NOME = {"putignano", "onoranze", "funebri", "flora", "agenzia", "pinto", "annuncio", "ved", "vedova", "in", "dal", "di"}


def nome_grande(im):
    """Nel manifesto il nome del defunto e' la scritta piu' grande: la cerca per altezza dei caratteri."""
    d = pytesseract.image_to_data(im, lang="ita", config="--psm 11", output_type=pytesseract.Output.DICT)
    w = []
    for i, t in enumerate(d["text"]):
        t = t.strip(" ,.;:()'’\"")
        if len(t) >= 2 and re.fullmatch(r"[A-Za-zÀ-ÿ'’]+", t) and float(d["conf"][i]) >= 40:
            w.append((d["left"][i], d["top"][i], d["height"][i], t))
    if not w: return ""
    hmax = max(x[2] for x in w)
    gr = sorted([x for x in w if x[2] >= 0.55*hmax and x[3].lower() not in ESCLUSE_NOME], key=lambda x: (x[1], x[0]))
    if not gr: return ""
    righe = []
    for x in gr:
        if righe and abs(x[1]-righe[-1][-1][1]) < 0.6*hmax: righe[-1].append(x)
        else: righe.append([x])
    top = max(righe, key=lambda r: max(z[2] for z in r)); i = righe.index(top); scelte = [top]
    if i > 0 and top[0][1]-righe[i-1][0][1] < 2.2*hmax: scelte.insert(0, righe[i-1])          # nome su due righe
    if i+1 < len(righe) and righe[i+1][0][1]-top[0][1] < 2.2*hmax: scelte.append(righe[i+1])
    return nome_valido(" ".join([z[3] for r in scelte for z in sorted(r)][:6]))


def ocr(url):
    """Testo del manifesto + nome (scritta piu' grande). Risultato in cache per non rileggerlo."""
    h = hashlib.sha1(chiave_img(url).encode()).hexdigest(); f = CACHE / (h + ".json")
    if not f.exists() and (CACHE / (h + ".txt")).exists():              # cache della versione precedente
        return {"testo": (CACHE / (h + ".txt")).read_text(encoding="utf-8"), "nome": ""}
    if f.exists():
        try: return json.loads(f.read_text(encoding="utf-8"))
        except Exception: pass
    im = prepara(Image.open(io.BytesIO(get(url).content)))
    r = {"testo": pytesseract.image_to_string(im, lang="ita", config="--psm 6"), "nome": nome_grande(im)}
    f.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8"); return r


def chiave_img(url):
    """Le immagini Facebook cambiano firma a ogni visita: per la cache conta solo il nome del file."""
    p = urlsplit(url)
    return p.netloc.split(".")[-2] + p.path if "fbcdn" in p.netloc else url


def img_piena(url):
    """Indirizzo Facebook dell'immagine a piena risoluzione (senza il ritaglio 'ctp')."""
    p = urlsplit(url)
    return urlunsplit((p.scheme, p.netloc, p.path, urlencode([(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if k != "ctp"]), ""))


# --- Lettura dei testi ----------------------------------------------------------------------
def date_testo(t, anno):
    out = []
    for m in re.finditer(r"\b([0-3]?\d)\s+(" + RE_MESI + r")(?:\s+(20\d{2}))?\b", t.lower()):
        try: out.append(date(int(m[3] or anno), MESI[m[2]], int(m[1])))
        except ValueError: pass
    return out


def data_morte(t, oggi, fallback=None):
    """Data del decesso: 'il giorno 10 novembre' o 'Putignano, 28 novembre 2026'; altrimenti la piu' vecchia
    (le altre date del manifesto sono veglia e funerale, che vengono dopo)."""
    low = (t or "").lower()
    for p in (r"il giorno\s+([0-3]?\d\s+(?:" + RE_MESI + r")(?:\s+20\d{2})?)", r"putignano\s*,?\s*(?:li\s+)?([0-3]?\d\s+(?:" + RE_MESI + r")(?:\s+20\d{2})?)"):
        m = re.search(p, low)
        if m and (ds := date_testo(m[1], oggi.year)) and oggi - timedelta(days=120) <= ds[0] <= oggi: return ds[0]
    ds = [d for d in date_testo(low, oggi.year) if oggi-timedelta(days=120) <= d <= oggi]
    return min(ds) if ds else fallback


def data_testo(t, oggi, fallback=None):  # compatibilita'
    return data_morte(t, oggi, fallback)


def eta(t):
    t = pulisci(t).lower()
    for p in (r"(?:all['’]?\s?et[àa] di|di anni)\s*(\d{1,3})", r"\b(\d{1,3})\s+anni\b"):
        m = re.search(p, t)
        if m and 0 < int(m[1]) < 115: return int(m[1])
    return None


def familiari(t):
    t = re.sub(r"-\s*\n\s*", "", t or "")  # parole spezzate a fine riga dall'OCR
    m = re.search(r"(?:ne danno (?:il triste |l['’]\s?)?annuncio|lo annunciano con infinita tristezza|ne danno annuncio|lo annunciano)\s*[:;,.]?", t, re.I)
    parte = t[m.end():] if m else " ".join(x for x in t.splitlines() if any(p in x.lower() for p in PARENTI))
    parte = re.split(r"\b(?:Putignano|I funerali|Il funerale|La Santa Messa|La funzione|Si dispensa|Con il presente|Il car[oa]|La salma|Le esequie)\b", parte, maxsplit=1, flags=re.I)[0]
    parte = pulisci(parte)
    fine = re.search(r"\b(?:parenti|familiari)\s+tutti\b", parte, re.I)
    if fine: parte = parte[:fine.end()]               # taglia i residui OCR dopo "i parenti tutti"
    else: parte = re.sub(r"(?:[\s.,;]+\S{1,2})+$", "", parte)  # oppure le lettere isolate in coda
    parte = pulisci(parte)
    return parte[:900] if any(p in parte.lower() for p in PARENTI) else ""


def nome_valido(n):
    n = pulisci(n)
    parole = n.split()
    if not 2 <= len(parole) <= 6 or re.search(r"\d", n): return ""
    if any(w.lower() in NON_NOMI for w in parole): return ""
    return n.title() if n.isupper() or n.islower() else n


def nome_testo(t):
    t = pulisci(t)
    lett = r"([A-Za-zÀ-ÿ'’ ]{4,60}?)"
    for p in (r"(?:necrologio|lutto)\s+(?:di\s+)?" + lett + r"\s*(?:[-–—|,(]|\d|$)",   # "Necrologio di Mario Rossi - ..."
              r"^" + lett + r"\s*[-–—|]\s*necrologio"):                                # "Mario Rossi - Necrologio ..."
        m = re.search(p, t, re.I)
        if m and (n := nome_valido(m[1])): return n
    return ""


def cognome_post(t):
    """"Defunta Dalena", "Def.stefano impedovo": le parole scritte nel post, per confermare la lettura del manifesto."""
    m = re.search(r"\bdef(?:unt[oa])?\b[.\s]*([A-Za-zÀ-ÿ'’ ]{3,40})", pulisci(t), re.I)
    return [w for w in parole_nome(m[1]) if len(w) > 2] if m else []


def nome_corsivo(im, attese=()):
    """Nome scritto con lettere corsive molto alte e strette, che la lettura normale non riconosce.
    Si isola la riga del nome (la scritta piu' grande sopra "Ne danno il triste annuncio"), togliendo foto e cornici,
    e si rilegge allargandola in piu' misure. Vale solo se due letture coincidono, o se una contiene il
    cognome scritto nel post (attese)."""
    if cv2 is None: return ""
    im = im.convert("RGB")
    if im.width < 1100: im = im.resize((1100, int(im.height * 1100 / im.width)), Image.Resampling.LANCZOS)
    a = np.array(im); H, W = a.shape[:2]
    g = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY); sat = cv2.cvtColor(a, cv2.COLOR_RGB2HSV)[..., 1]
    d = pytesseract.image_to_data(im, lang="ita", config="--psm 11", output_type=pytesseract.Output.DICT)
    sotto = [d["top"][i] for i, t in enumerate(d["text"]) if re.search(r"danno|ann?un|triste", t, re.I) and d["top"][i] > 0.2 * H]
    fine = min(sotto) if sotto else int(0.65 * H)
    ink = ((g < 120) & ((sat < 90) | (g < 60))).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
    lettere = []
    for i in range(1, n):
        x, y, w, h, area = st[i]
        if y + h / 2 > fine or h < 0.035 * W or h > 0.28 * W or w > 0.6 * W: continue
        if area > 0.55 * w * h and w > 0.03 * W: continue                        # foto e riquadri pieni
        if x < 3 or x + w > W - 3 or y < 3: continue                             # cornici e pezzi al bordo
        lettere.append((x, y, w, h, i))
    righe = []                                                                   # lettere alla stessa altezza
    for c in sorted(lettere, key=lambda c: -c[3]):
        for r in righe:
            if min(c[1] + c[3], r[0][1] + r[0][3]) - max(c[1], r[0][1]) > 0.5 * c[3]: r.append(c); break
        else: righe.append([c])
    righe = [r for r in righe if len(r) >= 3 or sum(c[2] for c in r) > 0.3 * W]
    voti = {}
    for r in sorted(righe, key=lambda r: -sum(c[2] * c[3] for c in r))[:3]:
        y0, y1 = min(c[1] for c in r), max(c[1] + c[3] for c in r)
        x0, x1 = min(c[0] for c in r), max(c[0] + c[2] for c in r)
        m = 14; y0, y1, x0, x1 = max(0, y0 - m), min(fine, H, y1 + m), max(0, x0 - m), min(W, x1 + m)
        if y1 - y0 < 20: continue
        solo = np.isin(lab, [c[4] for c in r]) | (cv2.dilate(np.isin(lab, [c[4] for c in r]).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)
        pulita = np.where(solo, g, 255).astype(np.uint8)[y0:y1, x0:x1]
        intera = g[y0:y1, x0:x1]
        for base in (intera, pulita):
            for s in (1, 1.3, 1.6, 2, 2.5, 3):
                k = 170 / base.shape[0]
                q = cv2.copyMakeBorder(cv2.resize(base, None, fx=k * s, fy=k, interpolation=cv2.INTER_CUBIC), 30, 30, 30, 30, cv2.BORDER_CONSTANT, value=255)
                t = pulisci(pytesseract.image_to_string(q, lang="ita", config="--psm 7"))
                t = " ".join(w for w in re.findall(r"[A-Za-zÀ-ÿ'’]+", t) if len(w) > 1)
                t = nome_valido(t)
                if t and all(re.fullmatch(r"[A-ZÀ-Þ]['’]?[A-Za-zà-ÿ'’]*|di|de|del|della|la|lo", w) for w in t.split()): voti[t] = voti.get(t, 0) + 1
        if voti: break
    if not voti: return ""
    if attese:
        ok = {t: v for t, v in voti.items() if set(attese) <= set(parole_nome(t))}
        return max(ok, key=ok.get) if ok else ""
    t = max(voti, key=voti.get)
    return t if voti[t] >= 3 else ""


def nome_plausibile(n):
    """Scarta le letture che non sono un nome ("Ne danno il triste...", "Circondata dall'affetto...")."""
    parole = n.split()
    if any(w.lower() in PARENTI or re.match(r"(?i)circondat|dall|affett|cari$|danno|triste|annunci|mancat|venut|anni$|perdita|famiglia", w) for w in parole): return False
    return all(w[0].isupper() or w.lower() in ("di", "de", "del", "della", "in", "ved") for w in parole)


def nome_difficile(url, attese):
    """nome_corsivo con il risultato in cache, accanto al testo gia' letto del manifesto."""
    f = CACHE / (hashlib.sha1(chiave_img(url).encode()).hexdigest() + ".json")
    r = {}
    try: r = json.loads(f.read_text(encoding="utf-8"))
    except Exception: pass
    if "corsivo" not in r:
        r["corsivo"] = nome_corsivo(Image.open(io.BytesIO(get(url).content)), attese)
        if "testo" in r: f.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    return r["corsivo"]


def nome_a_mano(link, man):
    """decessi-correzioni.json, "nomi": {"nome del file del manifesto (o link del post)": "Nome Cognome"}."""
    try: nomi = json.loads(CORREZIONI.read_text(encoding="utf-8")).get("nomi", {})
    except Exception: return ""
    return next((v for k, v in nomi.items() if k and (k == link or k in man)), "")


# --- Foto del defunto -----------------------------------------------------------------------
def _immagine(url):
    dati = np.frombuffer(get(url).content, np.uint8)
    return cv2.imdecode(dati, cv2.IMREAD_COLOR)


def _segnaposto(img):
    """La sagoma grigia di Funer24 (nessuna foto caricata): pochissimi colori diversi."""
    g = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (96, 96), interpolation=cv2.INTER_AREA)
    livelli = np.bincount((g // 4).ravel(), minlength=64)
    sfumature = int((livelli > g.size * 0.004).sum())      # toni di grigio davvero presenti (le foto ne hanno tanti, anche in b/n)
    return sfumature < 18


def _ha_volto(reg):
    if CASC is None: return False
    g = cv2.cvtColor(reg, cv2.COLOR_BGR2GRAY)
    k = 400 / max(g.shape)
    if k > 1: g = cv2.resize(g, None, fx=k, fy=k)
    return len(CASC.detectMultiScale(g, 1.1, 4, minSize=(40, 40))) > 0


RICORRENTI = BASE / "decessi-immagini-ricorrenti.json"   # immagini sacre/di repertorio imparate (solo sul PC)


def _impronta(reg):
    """Impronta dell'immagine (64 bit, "dHash"): uguale anche se la stessa immagine e' piu' grande o piu' piccola."""
    g = cv2.resize(cv2.cvtColor(reg, cv2.COLOR_BGR2GRAY), (9, 8), interpolation=cv2.INTER_AREA)
    bit = (g[:, 1:] > g[:, :-1]).flatten()
    return "".join("1" if b else "0" for b in bit)


def _distanza(a, b):
    return sum(x != y for x, y in zip(a, b))


def _ricorrenti():
    try:
        return json.loads(RICORRENTI.read_text(encoding="utf-8"))
    except Exception:
        return {"sacre": [], "viste": {}}


def _e_ricorrente(impronta, nome, archivio):
    """Immagine sacra o di repertorio: gia' segnata come tale, oppure gia' vista nel manifesto di
    un'ALTRA persona (le agenzie riusano sempre le stesse Madonne, gli stessi Cristi, gli stessi fiori)."""
    if any(_distanza(impronta, h) <= 8 for h in archivio.get("sacre", [])):
        return True
    for h, nomi in archivio.get("viste", {}).items():
        # "un'altra persona": la stessa persona puo' arrivare da due fonti con il nome scritto diverso
        if _distanza(impronta, h) <= 8 and any(not _stesso_nome(n, nome) for n in nomi):
            archivio.setdefault("sacre", []).append(h)    # da ora in poi e' riconosciuta subito
            return True
    return False


def _stesso_nome(a, b):
    """Stessa persona? ("Franca Castellana" = "Franca Castellana in Abbatepaolo")"""
    pa, pb = set(parole_nome(a)), set(parole_nome(b))
    return bool(pa and pb) and (pa == pb or (min(len(pa), len(pb)) >= 2 and (pa <= pb or pb <= pa)))


def _ricorda(impronte, nome, archivio):
    viste = archivio.setdefault("viste", {})
    for h in impronte:
        nomi = viste.setdefault(h, [])
        if nome not in nomi:
            nomi.append(nome)
    if len(viste) > 400:   # si tengono solo le ultime
        for k in list(viste)[:len(viste) - 400]:
            viste.pop(k, None)
    try:
        RICORRENTI.write_text(json.dumps(archivio, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass


def e_un_manifesto(img):
    """L'immagine e' un manifesto funebre intero (largo, quasi tutto sfondo chiaro) e non un ritratto?
    Serve per le fonti che danno "l'immagine dell'articolo" (es. Monopoli Times): e' il manifesto."""
    H, W = img.shape[:2]
    chiaro = float((cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) > 200).mean())
    return W / max(1, H) >= 1.15 and chiaro >= 0.35


def foto_nel_manifesto(img, nome=""):
    """Il riquadro della foto nel manifesto: rettangolo pieno, nella parte alta, su sfondo bianco.
    Se ce ne sono piu' d'uno (es. foto + Madonna o Cristo) si scartano le immagini sacre/di repertorio
    (riconosciute perche' gia' viste nei manifesti di altre persone) e vince quello con un volto;
    a parita', quello piu' a destra (nei manifesti l'immagine sacra sta di solito a sinistra)."""
    H, W = img.shape[:2]
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY); hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    mask = ((g < 235) | (hsv[..., 1] > 35)).astype(np.uint8) * 255
    k = max(3, W // 150)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((k, k), np.uint8))
    chiusa = mask.copy()      # maschera prima di togliere le linee sottili: serve per le cornici
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((k * 3, k * 3), np.uint8))   # via testo e linee sottili
    cand = []

    def _posto_giusto(x, y, w, h):
        area = w * h
        return 0.015 * W * H <= area <= 0.35 * W * H and y + h / 2 <= 0.55 * H and 0.55 <= w / h <= 1.4

    def _aggiungi(x, y, w, h, pieno):
        # lo stesso riquadro trovato in due modi conta una volta sola
        for c in cand:
            cx, cy, cw, ch = c["box"]
            ix = max(0, min(x + w, cx + cw) - max(x, cx)); iy = max(0, min(y + h, cy + ch) - max(y, cy))
            if ix * iy > 0.6 * min(w * h, cw * ch): return
        reg = img[y:y + h, x:x + w]
        if cv2.cvtColor(reg, cv2.COLOR_BGR2GRAY).std() < 25: return
        cand.append({"volto": _ha_volto(reg), "pieno": pieno, "area": w * h, "x": x + w / 2, "reg": reg,
                     "impronta": _impronta(reg), "box": (x, y, w, h)})

    # 1) riquadri "pieni": foto con sfondo scuro o colorato
    for c in cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        x, y, w, h = cv2.boundingRect(c)
        if not _posto_giusto(x, y, w, h): continue
        pieno = cv2.contourArea(cv2.convexHull(c)) / (w * h)          # rettangolo ~1, ovale ~0.78, croci e fiori meno
        if pieno >= 0.85: _aggiungi(x, y, w, h, pieno)
    # 2) riquadri "incorniciati": foto con sfondo chiaro (muro bianco, cielo) racchiuse da una cornice sottile;
    #    il riquadro pieno ne perde i pezzi chiari, ma il contorno della cornice e' un rettangolo perfetto
    for c in cv2.findContours(chiusa, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)[0]:
        x, y, w, h = cv2.boundingRect(c)
        if not _posto_giusto(x, y, w, h): continue
        pieno = cv2.contourArea(c) / (w * h)
        if pieno >= 0.95:
            b = max(2, k // 3)                                          # si toglie la cornice
            _aggiungi(x + b, y + b, w - 2 * b, h - 2 * b, pieno)
    if not cand: return None
    archivio = _ricorrenti()
    for c in cand:
        c["sacra"] = _e_ricorrente(c["impronta"], nome, archivio) if nome else False
    if nome:
        _ricorda([c["impronta"] for c in cand], nome, archivio)
    buoni = [c for c in cand if not c["sacra"]] or cand
    # volto prima di tutto; poi, se le immagini sono piu' d'una, quella piu' a destra; poi la piu' "piena" e grande
    piu = len(buoni) > 1   # calcolato prima: durante sort() l'elenco risulta vuoto
    buoni.sort(key=lambda c: (c["volto"], round(c["x"] / W, 1) if piu else 0, c["pieno"], c["area"]), reverse=True)
    return buoni[0]["reg"]


def foto(nome, giorno, profilo="", manifesto=""):
    """Salva in foto-decessi/ un ritratto del defunto e ne restituisce il percorso ("" se non c'e').
    profilo = foto della persona (es. Funer24 o immagine dell'articolo), manifesto = manifesto funebre.
    Se il "profilo" e' in realta' un manifesto intero, la foto si cerca dentro il manifesto."""
    if cv2 is None: return ""
    FOTO_DIR.mkdir(exist_ok=True)
    # "v600" nel nome: cambiando dimensione le foto si rifanno da sole e le vecchie vengono tolte
    f = FOTO_DIR / (hashlib.sha1(f"{nome}|{giorno}|v{FOTO_LATO}".lower().encode()).hexdigest()[:16] + ".jpg")
    if f.exists():
        gia = cv2.imread(str(f))
        # una "foto" salvata che in realta' e' il manifesto intero (versioni precedenti) si rifa'
        if gia is None or not e_un_manifesto(gia): return f"foto-decessi/{f.name}"
        f.unlink()
    scelta = None
    for url, tipo in ((profilo, "profilo"), (manifesto, "manifesto")):
        if not url: continue
        try:
            img = _immagine(url)
            if img is None: continue
            if tipo == "profilo" and not e_un_manifesto(img):
                scelta = None if _segnaposto(img) else img
            else:
                scelta = foto_nel_manifesto(img, nome)
        except Exception as e: print("  foto non leggibile:", e)
        if scelta is not None: break
    if scelta is None: return ""
    k = FOTO_LATO / max(scelta.shape[:2])
    if k < 1: scelta = cv2.resize(scelta, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(f), scelta, [cv2.IMWRITE_JPEG_QUALITY, 82])
    return f"foto-decessi/{f.name}"


def pulisci_foto(voci):
    """Toglie le foto di chi non e' piu' nell'elenco (fuori dai 30 giorni o scartato)."""
    if not FOTO_DIR.is_dir(): return
    usate = {Path(x.get("foto", "")).name for x in voci if x.get("foto")}
    for f in FOTO_DIR.glob("*.jpg"):
        if f.name not in usate:
            try: f.unlink()
            except OSError: pass


def item(nome, giorno, anni, fam, agenzia, link, manifesto=""):
    dettagli = ([f"Età: {anni} anni"] if anni else []) + ([f"Familiari: {fam}"] if fam else [])
    return {"nome": pulisci(nome), "titolo": pulisci(nome), "eta": anni, "familiari": fam,
            "dettaglio": ". ".join(dettagli) or "Età e familiari non indicati",
            "agenzia": agenzia, "data_iso": giorno.isoformat(), "data_it": giorno.strftime("%d/%m/%Y"),
            "link": link, "manifesto": manifesto}


# --- Fonte 1: Funer24 (pagina della citta') -------------------------------------------------
def data_italiana(s):
    m = re.search(r"(\d{1,2})\s+([A-Za-zÀ-ÿ]+)\s+(\d{4})", s or "")
    if m and m[2].lower() in MESI:
        try: return date(int(m[3]), MESI[m[2].lower()], int(m[1]))
        except ValueError: return None
    return None


def nasc_anno(s):
    m = re.search(r"(\d{1,4})\s*$", s or "")
    return int(m[1]) if m else 9999


def funer24(oggi, soglia):
    print("[Funer24] pagina di Putignano...")
    links = []
    for pagina in range(1, 16):                      # 8 annunci per pagina: si va avanti finche' si esce dal periodo
        soup = BeautifulSoup(get(FUNER24_CITTA + (f"?page={pagina}" if pagina > 1 else "")).text, "html.parser")
        nuovi, date_url = [], []
        for a in soup.select('a[href*="/necrologi/pagina-necrologio/"]'):
            u = urljoin(FUNER24_CITTA, a.get("href", "")).split("?")[0]
            if "-putignano-" in u.lower() and u not in links and u not in nuovi: nuovi.append(u)
        if not nuovi: break
        for u in nuovi:
            sm = re.search(r"-(\d{2})-(\d{2})-(20\d{2})-\d+$", u)
            try: d = date(int(sm[3]), int(sm[2]), int(sm[1])) if sm else None
            except ValueError: d = None
            if d and d <= oggi + timedelta(days=7): date_url.append(d)   # date con anno sbagliato (es. 2029) ignorate
        links += nuovi
        if date_url and max(date_url) < soglia - timedelta(days=3): break
    out = []
    for u in links:
        sm = re.search(r"-(\d{2})-(\d{2})-(20\d{2})-\d+$", u)
        try: ds = date(int(sm[3]), int(sm[2]), int(sm[1])) if sm else None
        except ValueError: ds = None
        if ds and ds > oggi + timedelta(days=7): ds = None
        if ds and ds < soglia - timedelta(days=3): continue
        try: p = BeautifulSoup(get(u).text, "html.parser")
        except Exception as e: print("  pagina non leggibile:", u, e); continue
        txt = pulisci(p.get_text(" ", strip=True))
        dm = re.search(r"Data\s+di\s+morte\s*:?\s*(\d{1,2}\s+[A-Za-zÀ-ÿ]+\s+\d{4})", txt, re.I)
        ds = data_italiana(dm[1]) if dm else ds
        if not ds or not soglia <= ds <= oggi: continue
        h = p.find(["h1", "h2"]); n = pulisci(h.get_text(" ", strip=True)) if h else ""
        if not n: n = u.split("/pagina-necrologio/")[1].split("-putignano-")[0].replace("-", " ").title()
        ag = re.search(r"Servizio offerto da:\s*(.+?)\s+" + re.escape(n), txt) or re.search(r"Servizio offerto da:\s*((?:\S+\s+){1,5}?)(?:Altre info|Residente)", txt)
        agenzia = pulisci(ag[1]) if ag else "Funer24"
        anni = None
        dn = re.search(r"Data\s+di\s+nascita\s*:?\s*(\d{1,2}\s+[A-Za-zÀ-ÿ]+\s+\d{4})", txt, re.I)
        if dn and (nasc := data_italiana(dn[1])) and nasc.year >= 1900:   # "01 Gennaio 0101" = data non inserita
            anni = ds.year - nasc.year - ((ds.month, ds.day) < (nasc.month, nasc.day))
        img = p.select_one("img.social_v2_image")
        man = img.get("src", "") if img and "media/manifesto/" in img.get("src", "") else ""
        if not man:
            mm = re.search(r"https://cdn\.funer24\.com/media/manifesto/foto_pagina_necrologio_desktop/[^\"' )]+", str(p))
            man = mm[0] if mm else ""
        eta_pagina = re.search(r"\bdi\s+(\d+)\s+anni\b", txt)
        finto = (dn and nasc_anno(dn[1]) < 1900) or (eta_pagina and int(eta_pagina[1]) > 115)
        if finto and not man:      # data di nascita fittizia / eta' impossibile e nessun manifesto: annuncio di prova
            print("  - scartato (annuncio di prova o incompleto):", n, u); SCARTATI.add(u); continue
        ot = ""
        try: ot = ocr(man)["testo"] if man else ""
        except Exception as e: print("  OCR", n, e)
        x = item(n, ds, anni or eta(ot), familiari(ot), agenzia, u, man)
        prof = next((i.get("src", "") for i in p.select('img[src*="media/necrologi/"]') if i.get("src")), "")
        x["foto"] = foto(n, ds.isoformat(), prof, man)
        out.append(x); print("  +", ds.strftime("%d/%m"), n, "-", agenzia, "(con foto)" if x["foto"] else "")
    print("  trovati:", len(out)); return out


# --- Fonte 2: Facebook ----------------------------------------------------------------------
JS_POST = r"""() => [...document.querySelectorAll('[role="article"]')].map(a => {
  if (a.parentElement && a.parentElement.closest('[role="article"]')) return null;   // commenti
  const txt = a.innerText || '';
  const m = txt.match(/(\d{1,2}) (gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre)(?: (\d{4}))? alle ore/i);
  const rel = txt.match(/\n(\d+) (min|h|g|sett)\n/);
  const img = [...a.querySelectorAll('img')].filter(i => i.naturalWidth >= 300).map(i => i.src)[0] || '';
  const link = [...a.querySelectorAll('a[href*="permalink.php"],a[href*="/posts/"],a[href*="story_fbid"]')].map(x => x.href)[0] || '';
  const righe = txt.split('\n').map(s => s.trim()).filter(Boolean);
  const k = righe.indexOf('·');
  const testo = k >= 0 ? righe.slice(k + 1).join(' ').split(/Tutte le reazioni|Mi piace|Commenta/)[0].trim() : '';
  if (!m && !rel) return null;
  return {data: m ? m[0] : '', rel: rel ? rel[1] + ' ' + rel[2] : '', testo, img, link};
}).filter(Boolean)"""


def data_post(p, oggi):
    if p.get("data"):
        m = re.search(r"(\d{1,2}) (" + RE_MESI + r")(?: (\d{4}))?", p["data"].lower())
        if m:
            try:
                d = date(int(m[3] or oggi.year), MESI[m[2]], int(m[1]))
                return d if d <= oggi + timedelta(days=1) else d.replace(year=d.year - 1)
            except ValueError: pass
    m = re.match(r"(\d+) (min|h|g|sett)", p.get("rel", ""))
    if m: return oggi - timedelta(days={"min": 0, "h": 0, "g": int(m[1]), "sett": 7*int(m[1])}[m[2]])
    return None


def fb_link(u):
    u = html.unescape(u or "").replace("\\/", "/")
    p = urlsplit(u); q = dict(parse_qsl(p.query))
    if "story_fbid" in q: return f"https://www.facebook.com/permalink.php?story_fbid={q['story_fbid']}&id={q.get('id', '')}"
    m = re.search(r"https?://(?:www\.)?facebook\.com/([^/]+)/posts/(?:[^/]+/)?([\w]+)", u)
    return f"https://www.facebook.com/{m[1]}/posts/{m[2]}/" if m else u.split("?")[0]


# Profilo del browser dedicato a questo script (fuori da Dropbox): conserva cookie, consensi ed eventuale login
PROFILO_FB = Path(os.getenv("DECESSI_PROFILO") or (Path(os.getenv("LOCALAPPDATA", tempfile.gettempdir())) / "PutignanoUtile" / "profilo-facebook"))
DIAGNOSI = CACHE.parent / "diagnosi"
MIN_POST = 3      # sotto questa soglia la pagina viene riletta con un browser normale (finestra fuori schermo)


def _browser_exe():
    for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"):
        if Path(p).exists(): return p
    return None


def _apri(pw, visibile):
    PROFILO_FB.mkdir(parents=True, exist_ok=True)
    args = ["--disable-notifications"] + (["--window-position=-3000,0"] if visibile else [])
    return pw.chromium.launch_persistent_context(str(PROFILO_FB), headless=not visibile, executable_path=_browser_exe(), args=args,
                                                 locale="it-IT", viewport={"width": 1280, "height": 1000})


def _leggi_pagina(ctx, ag, url, diagnosi=False):
    pg = ctx.new_page()
    try:
        pg.goto(url, wait_until="domcontentloaded", timeout=45000); pg.wait_for_timeout(3000)
        for bottone in ("Rifiuta cookie facoltativi", "Consenti solo i cookie essenziali", "Rifiuta"):   # banner cookie: scelta minima
            try: pg.get_by_role("button", name=bottone).first.click(timeout=800); break
            except Exception: pass
        letti, fermo = 0, 0
        for _ in range(25):                     # scorre come con la rotella finche' arrivano post nuovi
            for c in pg.locator('[aria-label="Chiudi"]').all():
                try: c.click(timeout=500)
                except Exception: pass
            pg.keyboard.press("Escape")
            pg.mouse.move(640, 500); pg.mouse.wheel(0, 2500); pg.wait_for_timeout(1500)
            n = pg.evaluate("document.querySelectorAll('[role=\"article\"]').length")
            fermo = fermo + 1 if n <= letti else 0; letti = max(letti, n)
            if fermo >= 4: break
        post = pg.evaluate(JS_POST)
        if diagnosi:
            DIAGNOSI.mkdir(parents=True, exist_ok=True)
            nome = re.sub(r"\W+", "_", ag)
            pg.screenshot(path=str(DIAGNOSI / f"{nome}.png"), full_page=True)
            (DIAGNOSI / f"{nome}.json").write_text(json.dumps(post, ensure_ascii=False, indent=1), encoding="utf-8")
        return post
    finally:
        pg.close()


def scopri_fb(pagine, diagnosi=False):
    from playwright.sync_api import sync_playwright
    risultati = []
    with sync_playwright() as pw:
        ctx = _apri(pw, visibile=False); scarse = []
        for ag, url in pagine:
            print("[Facebook]", ag)
            try:
                post = _leggi_pagina(ctx, ag, url, diagnosi)
                print("  post letti:", len(post))
                if len(post) < MIN_POST: scarse.append((ag, url, post))
                else: risultati += [(ag, p) for p in post]
            except Exception as e:
                print("  non leggibile:", e); scarse.append((ag, url, []))
        ctx.close()
        if scarse:                              # seconda prova con un browser normale (finestra fuori schermo)
            print("[Facebook] seconda lettura con browser normale per:", ", ".join(a for a, _, _ in scarse))
            try: ctx = _apri(pw, visibile=True)
            except Exception as e: print("   browser normale non avviabile:", str(e).splitlines()[0]); ctx = None
            for ag, url, primi in scarse:
                try: post = _leggi_pagina(ctx, ag, url, diagnosi) if ctx else []
                except Exception as e: print("  ", ag, "non leggibile:", e); post = []
                post = post if len(post) >= len(primi) else primi
                print("  ", ag, "- post letti:", len(post))
                if len(post) < MIN_POST:
                    AVVISI.append({"fonte": "Facebook - " + ag, "messaggio": f"solo {len(post)} post letti: lanciare 'python Aggiorna_Decessi.py --login' (vedi manuale)"})
                risultati += [(ag, p) for p in post]
            if ctx: ctx.close()
    return risultati


def login_facebook():
    """Apre il browser dedicato su Facebook: si accede una volta a mano, poi la sessione resta salvata nel profilo."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        PROFILO_FB.mkdir(parents=True, exist_ok=True)
        ctx = pw.chromium.launch_persistent_context(str(PROFILO_FB), headless=False, executable_path=_browser_exe(), locale="it-IT", no_viewport=True)
        pg = ctx.pages[0] if ctx.pages else ctx.new_page(); pg.goto("https://www.facebook.com/")
        input("Accedi a Facebook nella finestra che si e' aperta, poi torna qui e premi INVIO... ")
        ctx.close()
    print("Accesso salvato nel profilo:", PROFILO_FB)


def fb_posts(posts, oggi, soglia):
    out, visti = [], set()
    for ag, p in posts:
        link = fb_link(p.get("link")); dp = data_post(p, oggi)
        if (link, p.get("img")) in visti or not dp or dp < soglia - timedelta(days=3): continue
        visti.add((link, p.get("img")))
        testo = pulisci(p.get("testo"))
        if RE_NON_DECESSO.search(testo): continue                       # "Trigesimo di...", "Anniversario di..."
        n = nome_testo(testo); man = img_piena(p["img"]) if p.get("img") else ""
        o = {"testo": "", "nome": ""}
        if man:
            try: o = ocr(man)
            except Exception as e: print("  OCR non riuscito:", e)
        ot = o["testo"]
        if not n:                                                      # post senza testo: decide il manifesto
            if not ot or RE_NON_DECESSO.search(ot[:400]) or not RE_DECESSO.search(ot): continue
            attese = cognome_post(testo)                                # "Defunta Dalena": conferma la lettura
            n = o.get("nome") or ""
            if n and (not nome_plausibile(n) or not set(attese) <= set(parole_nome(n))): n = ""
            if not n: n = nome_a_mano(link, man)
            if not n:
                try: n = nome_difficile(man, attese)
                except Exception as e: print("  lettura del corsivo non riuscita:", e)
            if not n and len(attese) >= 2: n = " ".join(attese).title()  # nome e cognome scritti nel post
        if not n:
            print("  ? manifesto senza nome leggibile:", link)
            d = data_morte(ot, min(dp, oggi), dp)
            if soglia <= d <= oggi:
                AVVISI.append({"fonte": ag, "messaggio": f"annuncio del {d:%d/%m/%Y} con il nome non leggibile"
                               + (f" (post: {testo[:60]})" if testo else "") + f": {link} - scrivere il nome in decessi-correzioni.json, "
                               + f'"nomi": {{"{Path(urlsplit(man).path).name}": "Nome Cognome"}}'})
            continue
        d = data_morte(ot, min(dp, oggi), dp)     # il decesso non puo' essere successivo al post che lo annuncia
        if soglia <= d <= oggi:
            x = item(n, d, eta(ot), familiari(ot), ag, link, man)
            x["foto"] = foto(n, d.isoformat(), "", man)
            out.append(x); print("  +", d.strftime("%d/%m"), n, "-", ag, "(con foto)" if x["foto"] else "")
    print("[Facebook] trovati:", len(out)); return out


# --- Fonte 3: Google News -------------------------------------------------------------------
def parla_di_putignano(testo, nome):
    """Vero solo se 'Putignano' compare come luogo e non solo come cognome del defunto."""
    resto = re.sub(re.escape(nome), " ", testo, flags=re.I) if nome else testo
    return "putignano" in resto.lower()


def web_news(oggi, soglia):
    q = 'necrologio Putignano ("anni" OR "è venuto a mancare")'
    f = feedparser.parse(get("https://news.google.com/rss/search?q="+quote_plus(q)+"&hl=it&gl=IT&ceid=IT:it").content); out = []
    for e in f.entries:
        title = pulisci(getattr(e, "title", "")); n = nome_testo(title)
        if not n or not parla_di_putignano(title, n): continue
        pub = date(*e.published_parsed[:3]) if getattr(e, "published_parsed", None) else None
        if pub and not soglia <= pub <= oggi: continue
        link = getattr(e, "link", ""); text = title
        fonte = pulisci(getattr(getattr(e, "source", None) or {}, "get", lambda *_: "")("title", "")) or "Necrologio web"
        try:
            r = get(link)
            # Google risponde spesso con la pagina dei cookie (consent.google.com) o con la propria pagina:
            # in quel caso si tiene il link di Google News, che nel browser porta all'articolo
            if "google." not in urlsplit(r.url).netloc:
                link = r.url; text += " " + pulisci(BeautifulSoup(r.text, "html.parser").get_text(" ", strip=True))
        except Exception: pass
        d = data_morte(text, oggi, pub)
        if d and soglia <= d <= oggi: out.append(item(n, d, eta(text), familiari(text), fonte, link))
    print("[Web] trovati:", len(out)); return out


# --- Fonte 4: giornali online WordPress (Monopoli Times) ------------------------------------
def wp_necrologi(oggi, soglia):
    """Necrologi della categoria della citta' letti con l'interfaccia pubblica di WordPress (testo completo,
    agenzia funebre = autore dell'articolo, foto del defunto = immagine dell'articolo)."""
    out = []
    for nome_sito, sito, citta in WP_SITI:
        cat = next((c["id"] for c in get_json(f"{sito}/wp-json/wp/v2/categories?search={quote_plus(citta)}&per_page=20")
                    if c.get("name", "").strip().lower() == citta.lower()), None)
        if not cat: AVVISI.append({"fonte": nome_sito, "messaggio": f"categoria {citta} non trovata"}); continue
        dopo = (soglia - timedelta(days=3)).isoformat() + "T00:00:00"
        posts = get_json(f"{sito}/wp-json/wp/v2/posts?categories={cat}&after={dopo}&per_page=50&_embed=author,wp:featuredmedia")
        for p in posts:
            titolo = pulisci(BeautifulSoup((p.get("title") or {}).get("rendered", ""), "html.parser").get_text(" "))
            if not re.match(r"necrologio\b", titolo, re.I) or RE_NON_DECESSO.search(titolo): continue
            testo = pulisci(BeautifulSoup((p.get("content") or {}).get("rendered", ""), "html.parser").get_text(" "))
            m = re.match(r"necrologio\s*[-–—:]?\s*(?:di\s+)?([^,–—(\d]+)", titolo, re.I)
            n = nome_valido(m[1]) if m else ""
            if not n or not parla_di_putignano(titolo + " " + testo, n): continue
            pub = date.fromisoformat(p.get("date", "")[:10]) if p.get("date") else None
            d = data_morte(testo, oggi, pub)
            if not d or not soglia <= d <= oggi: continue
            emb = p.get("_embedded") or {}
            autore = pulisci(((emb.get("author") or [{}])[0] or {}).get("name", ""))
            agenzia = autore if autore and "redazione" not in autore.lower() else nome_sito
            img = ((emb.get("wp:featuredmedia") or [{}])[0] or {}).get("source_url", "")
            x = item(n, d, eta(titolo + " " + testo), familiari(testo), agenzia, p.get("link", ""))
            x["foto"] = foto(n, d.isoformat(), img, "") if img else ""
            out.append(x); print("  +", d.strftime("%d/%m"), n, "-", agenzia, "(con foto)" if x["foto"] else "")
    print("[Giornali] trovati:", len(out)); return out


# --- Fonte 5: portali di necrologi (Ricordi di Vita, VIVIX) ---------------------------------
MESI_BREVI = {m[:3]: i for m, i in MESI.items()}


def date_brevi(t):
    """Date scritte con il mese abbreviato, es. '12 mag. 2025' o '3 dic 2026'."""
    out = []
    for m in re.finditer(r"\b([0-3]?\d)\s+(" + "|".join(MESI_BREVI) + r")[a-z]*\.?\s+(20\d{2})\b", (t or "").lower()):
        try: out.append(date(int(m[3]), MESI_BREVI[m[2]], int(m[1])))
        except ValueError: pass
    return out


def _agenzia_nota(testo):
    """Nome dell'agenzia di Putignano citata nel testo (chiavi di agenzie-funebri.json), altrimenti ''."""
    try: ag = json.loads((BASE / "agenzie-funebri.json").read_text(encoding="utf-8")).get("agenzie", [])
    except Exception: return ""
    low = (testo or "").lower()
    return next((a["nome"] for a in ag if any(k in low for k in a.get("chiavi", []))), "")


def portali_necrologi(oggi, soglia, gia_visti=()):
    """Necrologi dei portali con una pagina dedicata a Putignano. Data del decesso = la piu' recente fra
    quelle scritte nella scheda (le altre sono la nascita e le ricorrenze); si tengono solo quelli del periodo."""
    out = []
    for nome_portale, pagina, schema in PORTALI:
        try:
            soup = BeautifulSoup(get(pagina).text, "html.parser")
        except Exception as e:
            AVVISI.append({"fonte": nome_portale, "messaggio": f"pagina non raggiungibile: {e}"}); continue
        link = []
        for a in soup.find_all("a", href=True):
            u = urljoin(pagina, a["href"].split("#")[0].split("?")[0])
            if re.search(schema, urlsplit(u).path if schema.startswith("/") else u) and u not in link: link.append(u)
        for u in link[:25]:
            if u in gia_visti: continue
            try:
                d_soup = BeautifulSoup(get(u).text, "html.parser")
            except Exception: continue
            testo = pulisci(d_soup.get_text(" ", strip=True))
            titolo = pulisci((d_soup.find("h1") or d_soup.find("title") or d_soup).get_text(" ", strip=True))
            n = nome_valido(re.split(r"\s[-–—|]\s|,", titolo)[0]) or nome_testo(titolo)
            if not n or RE_NON_DECESSO.search(titolo + " " + u): continue   # anniversari, trigesimi, ringraziamenti
            if nome_portale == "VIVIX" and not parla_di_putignano(testo, n): continue
            date_ok = [x for x in date_brevi(testo) + date_testo(testo, oggi.year) if soglia <= x <= oggi]
            if not date_ok: continue
            d = max(date_ok)
            agenzia = _agenzia_nota(testo) or nome_portale
            x = item(n, d, eta(testo), familiari(testo), agenzia, u)
            out.append(x); print("  +", d.strftime("%d/%m"), n, "-", agenzia, f"({nome_portale})")
    print("[Portali] trovati:", len(out)); return out


# --- Unione, correzioni manuali, salvataggio ------------------------------------------------
def precedenti(soglia, oggi):
    """Voci dei giri precedenti ancora nel periodo (le fonti tolgono gli annunci vecchi, Facebook ne mostra pochi)."""
    try:
        d = json.loads(JSON_FILE.read_text(encoding="utf-8")); a = d.get("decessi", d)
    except Exception: return []
    out = []
    for x in a:
        if not x.get("nome") or not soglia.isoformat() <= x.get("data_iso", "") <= oggi.isoformat(): continue
        if x.get("familiari"):
            x["familiari"] = familiari("Ne danno il triste annuncio: " + x["familiari"]) or x["familiari"]
        x["dettaglio"] = item(x["nome"], date.fromisoformat(x["data_iso"]), x.get("eta"), x.get("familiari", ""), "", "")["dettaglio"]
        out.append(x)
    return out


def parole_nome(n):
    k = unicodedata.normalize("NFKD", n or "").encode("ascii", "ignore").decode().lower()
    return [w for w in re.split(r"[^a-z]+", k) if len(w) > 1 and w not in ("in", "ved", "nata")]


def stessa_persona(a, b):
    pa, pb = set(parole_nome(a["nome"])), set(parole_nome(b["nome"]))
    if not pa or not pb: return False
    giorni = abs((date.fromisoformat(a["data_iso"]) - date.fromisoformat(b["data_iso"])).days)
    if pa == pb: return giorni <= 10
    return giorni <= 4 and min(len(pa), len(pb)) >= 2 and (pa <= pb or pb <= pa)  # es. "Maria Campanella" = "Maria Campanella In Lerario"


def unisci(voci):
    punteggio = lambda z: 3*bool(z.get("eta")) + len(z.get("familiari") or "") + 20*bool(z.get("manifesto")) + 50*("funer24" in z.get("link", ""))
    scelte = []
    for x in sorted((v for v in voci if v.get("nome") and v.get("data_iso")), key=punteggio, reverse=True):
        doppio = next((y for y in scelte if stessa_persona(x, y)), None)
        if not doppio: scelte.append(x); continue
        for campo in ("eta", "familiari", "manifesto", "foto"):                # completa la voce scelta con i dati dell'altra fonte
            if not doppio.get(campo) and x.get(campo): doppio[campo] = x[campo]
        altre = doppio.setdefault("altre_fonti", [])
        if x.get("link") and x["link"] != doppio.get("link") and x["link"] not in altre: altre.append(x["link"])
    for x in scelte:
        x["dettaglio"] = item(x["nome"], date.fromisoformat(x["data_iso"]), x.get("eta"), x.get("familiari", ""), "", "")["dettaglio"]
    return sorted(scelte, key=lambda x: (x["data_iso"], x["nome"]), reverse=True)


def applica_correzioni(voci):
    """decessi-correzioni.json (facoltativo): {"escludi": ["link o nome"], "correggi": {"link o nome": {"nome": "...", "eta": 80}}}"""
    if not CORREZIONI.exists(): return voci
    try: c = json.loads(CORREZIONI.read_text(encoding="utf-8"))
    except Exception as e: print("[AVVISO] decessi-correzioni.json non valido:", e); return voci
    corrisponde = lambda x, k: k and (k == x.get("link") or k.lower() == x.get("nome", "").lower() or k in x.get("altre_fonti", []))
    out = []
    for x in voci:
        if any(corrisponde(x, k) for k in c.get("escludi", [])): continue
        for k, v in c.get("correggi", {}).items():
            if corrisponde(x, k): x.update({kk: vv for kk, vv in v.items() if kk in ("nome", "eta", "familiari", "data_iso", "foto")})
        if "data_iso" in x: x["data_it"] = date.fromisoformat(x["data_iso"]).strftime("%d/%m/%Y")
        x["titolo"] = x["nome"]
        x["dettaglio"] = item(x["nome"], date.fromisoformat(x["data_iso"]), x.get("eta"), x.get("familiari", ""), "", "")["dettaglio"]
        out.append(x)
    return out


def salva(voci, oggi, soglia, errori):
    now = datetime.now(); payload = {"aggiornato_alle": now.strftime("%d/%m/%Y %H:%M"), "dal_data_it": soglia.strftime("%d/%m/%Y"), "dal_data_iso": soglia.isoformat(), "al_data_it": oggi.strftime("%d/%m/%Y"), "giorni": (oggi-soglia).days+1, "totale": len(voci), "errori_fonti": errori, "decessi": voci}
    JSON_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    JS_FILE.write_text("window.DATI_DECESSI = "+json.dumps(payload, ensure_ascii=False, indent=2)+";\n", encoding="utf-8")
    # Decessi.html: pagina di CONTROLLO (manifesto accanto ai dati letti, voci incomplete ed errori in evidenza)
    rows = []; e = html.escape
    for x in voci:
        avvisi = [t for t, ok in (("età mancante", x.get("eta")), ("familiari mancanti", x.get("familiari")), ("manifesto mancante", x.get("manifesto"))) if not ok]
        img = (f'<a href="{e(x["manifesto"], quote=True)}" target="_blank" rel="noopener"><img src="{e(x["manifesto"], quote=True)}" alt="Manifesto" loading="lazy"></a>'
               if x.get("manifesto") else '<div class="noimg">nessun manifesto</div>')
        anni = f"{x['eta']} anni" if x.get("eta") else "età ?"
        altre = "".join(f' · <a href="{e(u, quote=True)}" target="_blank" rel="noopener">altra fonte</a>' for u in x.get("altre_fonti", []))
        avv = "".join(f'<span class="avv">{a}</span>' for a in avvisi) or '<span class="ok">completo</span>'
        rows.append(f'<article class="{"warn" if avvisi else ""}">{img}<div class="dati"><div class="data">{x["data_it"]} · {e(x.get("agenzia",""))} {avv}</div>'
                    f'<h2>{f'<img class="ritratto" src="{e(x["foto"], quote=True)}" alt="">' if x.get("foto") else ""}{e(x["nome"])} <small>{anni}</small></h2>'
                    f'<p>{e(x.get("familiari") or "—")}</p><a href="{e(x.get("link",""), quote=True)}" target="_blank" rel="noopener">Apri fonte</a>{altre}</div></article>')
    per_fonte = {}
    for x in voci: per_fonte[x.get("agenzia", "?")] = per_fonte.get(x.get("agenzia", "?"), 0) + 1
    riepilogo = " · ".join(f"{e(k)}: {v}" for k, v in sorted(per_fonte.items()))
    incomplete = sum(1 for x in voci if not (x.get("eta") and x.get("familiari") and x.get("manifesto")))
    err = "".join(f'<li><b>{e(z["fonte"])}</b>: {e(z["messaggio"][:300])}</li>' for z in errori)
    err = f'<div class="err"><b>Fonti non lette in questo giro</b> (restano le voci del giro precedente):<ul>{err}</ul></div>' if errori else '<div class="okbox">Tutte le fonti lette correttamente.</div>'
    persone = "1 persona" if len(voci) == 1 else f"{len(voci)} persone"
    css = ("body{font-family:system-ui;max-width:1000px;margin:auto;padding:24px;background:#f3f6fa;color:#172033}"
           "article{display:flex;gap:16px;background:#fff;border:1px solid #dce2ea;border-radius:12px;padding:16px;margin:14px 0}"
           "article.warn{border-left:6px solid #e0a100}img.ritratto{width:56px;height:56px;object-fit:cover;border-radius:50%;vertical-align:middle;margin-right:10px;flex:none}img{width:180px;flex:none;align-self:flex-start;border-radius:6px;border:1px solid #ccc}"
           ".noimg{width:180px;flex:none;min-height:120px;display:flex;align-items:center;justify-content:center;background:#eee;color:#888;border-radius:6px}"
           ".dati{flex:1}h2{margin:6px 0}small,.data{color:#586174}p{line-height:1.5}a{color:#174ea6;font-weight:700}"
           ".avv{background:#fff1c2;color:#7a5600;border-radius:9px;padding:1px 8px;margin-left:6px;font-size:.85em}"
           ".ok{background:#dff5e3;color:#1d6b2c;border-radius:9px;padding:1px 8px;margin-left:6px;font-size:.85em}"
           ".err{background:#fde3e3;border:1px solid #e8a0a0;border-radius:10px;padding:10px 14px}"
           ".okbox{background:#dff5e3;border-radius:10px;padding:10px 14px}"
           "@media(max-width:600px){article{flex-direction:column}img,.noimg{width:100%}}")
    doc = (f'<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
           f'<title>Controllo decessi · Putignano Utile</title><style>{css}</style></head><body>'
           f'<h1>Controllo decessi recenti a Putignano</h1>'
           f'<p>Dal {soglia.strftime("%d/%m/%Y")} al {oggi.strftime("%d/%m/%Y")} · {persone} · aggiornato {now.strftime("%d/%m/%Y alle %H:%M")}<br>'
           f'Per fonte: {riepilogo or "—"} · Voci da controllare: <b>{incomplete}</b></p>{err}'
           f'{"".join(rows) or "<article>Nessun annuncio trovato.</article>"}</body></html>')
    HTML_FILE.write_text(doc, encoding="utf-8")

def main():
    ap = argparse.ArgumentParser(description="Decessi recenti a Putignano (vedi Manuale-Aggiorna_Decessi.md)")
    ap.add_argument("--giorni", type=int, default=30, help="ampiezza del periodo (default 30)")
    ap.add_argument("--senza-facebook", action="store_true", help="salta le pagine Facebook (piu' veloce)")
    ap.add_argument("--oggi", help="data di riferimento AAAA-MM-GG (per prove)")
    ap.add_argument("--login", action="store_true", help="accesso a Facebook una volta sola nel browser dedicato")
    ap.add_argument("--diagnosi", action="store_true", help="salva schermate e post letti in C:\\Temp\\Putignano-Utile\\diagnosi")
    a = ap.parse_args()
    if a.login: login_facebook(); return
    oggi = date.fromisoformat(a.oggi) if a.oggi else date.today(); soglia = oggi-timedelta(days=max(1, a.giorni)-1)
    configura_ocr(); migra_cache(); old = precedenti(soglia, oggi); new = []; errors = []
    print("===", soglia.strftime("%d/%m/%Y"), "-", oggi.strftime("%d/%m/%Y"), "===")
    fonti = (("Funer24", lambda: funer24(oggi, soglia)),
             ("Facebook", lambda: [] if a.senza_facebook else fb_posts(scopri_fb(FB_PAGES, a.diagnosi), oggi, soglia)),
             ("Giornali", lambda: wp_necrologi(oggi, soglia)),
             ("Portali", lambda: portali_necrologi(oggi, soglia, {x.get("link") for x in old})),
             ("Web", lambda: web_news(oggi, soglia)))
    for label, fun in fonti:
        try: new.extend(fun())
        except Exception as e: print("[ERRORE]", label, e); errors.append({"fonte": label, "messaggio": str(e)})
    old = [x for x in old if x.get("link") not in SCARTATI and "consent.google." not in x.get("link", "")]
    if cv2 is None: AVVISI.append({"fonte": "Foto", "messaggio": "OpenCV non installato: foto non ritagliate (python -m pip install opencv-python)"})
    final = applica_correzioni(unisci(new + old))
    for x in final:                                   # foto sparita dalla cartella: si toglie il riferimento
        if x.get("foto") and not (BASE / x["foto"]).exists(): x["foto"] = ""
    salva(final, oggi, soglia, errors + AVVISI); pulisci_foto(final)
    print("Salvate", len(final), "voci in decessi.json, decessi.js e Decessi.html")


if __name__ == "__main__": main()
