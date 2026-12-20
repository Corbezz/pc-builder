#!/usr/bin/env python3
"""
Scraper prezzi per PC Builder.

Per ogni componente di prodotti.json cerca il prezzo più basso su idealo.it
(comparatore prezzi italiano), poi:
  1. salva tutto in prezzi.json
  2. aggiorna i prezzi dentro index.html (blocco tra /*PREZZI_INIZIO*/ e /*PREZZI_FINE*/)

Uso:
  pip install requests beautifulsoup4
  python scraper_prezzi.py                  # aggiorna tutti i prezzi
  python scraper_prezzi.py --solo "AIO 240 mm"   # prova un solo prodotto
  python scraper_prezzi.py --solo-html      # rimette prezzi.json dentro index.html senza scaricare nulla
  python scraper_prezzi.py --browser        # usa un vero browser (Playwright): serve se idealo blocca le richieste semplici

Se idealo blocca le richieste dal tuo PC, usa scraper_browser.js (vedi LEGGIMI.md).
"""
import argparse
import datetime as dt
import json
import random
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote

QUI = Path(__file__).resolve().parent
URL = "https://www.idealo.it/risultati.html?q={q}"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept-Language": "it-IT,it;q=0.9",
    "Accept": "text/html,application/xhtml+xml",
}

# Parole che indicano una variante diversa (es. "Ti", "XT"): se compaiono nel titolo
# ma non nelle "parole" del prodotto, il risultato viene scartato.
VARIANTI = {"ti", "xt", "xtx", "super", "gre", "plus", "pro", "max", "ii", "evo", "xl", "dx", "fx"}
# Risultati da scartare sempre: PC completi, accessori, usato.
ESCLUDI = {"pc", "notebook", "laptop", "computer", "bundle", "barebone", "workstation",
           "waterblock", "eisblock", "backplate", "riser", "cavo", "cable", "bracket", "staffa",
           "adattatore", "adapter", "mounting", "ricondizionato", "usato", "refurbished",
           "sodimm", "filtro", "compatibile", "phs"}
CATEGORIE = ["ssd", "hdd", "ryzen", "core", "geforce", "radeon", "ddr4", "ddr5", "windows"]


def norm(s: str) -> str:
    s = s.lower().replace("so-dimm", "sodimm")
    s = re.sub(r"(\d+)\s*(gb|tb|w|mm)\b", r"\1\2", s)
    return re.sub(r"[^a-z0-9+]+", " ", s).strip()


def corrisponde(titolo: str, parole: str) -> bool:
    """Stesse regole della versione browser: tutte le parole devono esserci."""
    n = norm(titolo)
    tk = set(n.split())
    pw = parole.split()
    neg = [p[1:] for p in pw if p.startswith("-")]
    pw = [p for p in pw if not p.startswith("-")]
    ps = {p.lstrip("~") for p in pw}
    if any(x in tk for x in neg):
        return False
    for p in pw:
        if p.startswith("~"):
            if p[1:] not in n:
                return False
        elif p not in tk:
            return False
    if any(v in tk and v not in ps for v in VARIANTI):
        return False
    if tk & ESCLUDI:
        return False
    if "ddr4" not in ps and "ddr5" not in ps and ({"ddr4", "ddr5"} & tk):
        return False
    return sum(1 for c in CATEGORIE if c in tk and c not in ps) < 2


def leggi_prezzo(testo: str):
    m = re.search(r"€\s*([\d.]+,\d{2}|[\d.]+)", testo)
    return float(m.group(1).replace(".", "").replace(",", ".")) if m else None


def cerca(sessione, nome, cfg):
    from bs4 import BeautifulSoup

    r = sessione.get(URL.format(q=quote(cfg["cerca"])), headers=HEADERS, timeout=25)
    if r.status_code != 200:
        raise RuntimeError(f"idealo ha risposto {r.status_code}")
    soup = BeautifulSoup(r.text, "html.parser")
    candidati = []
    for el in soup.select('[data-testid="result-item"]')[:20]:
        t = el.select_one('[data-testid="product-summary-title"]')
        p = el.select_one('[data-testid="detailed-price-info-price"]')
        if not t or not p:
            continue
        titolo = t.get_text(" ", strip=True)
        prezzo = leggi_prezzo(p.get_text(" ", strip=True))
        if not prezzo or re.search(r"\busato\b", el.get_text(" "), re.I):
            continue
        if not corrisponde(titolo, cfg["parole"]):
            continue
        # scarta prezzi assurdi rispetto al riferimento (accessori o errori)
        if not (cfg["rif"] * 0.3 <= prezzo <= cfg["rif"] * 8):
            continue
        img = el.select_one('img[data-testid="result-item-image"]')
        src = img.get("src", "") if img else ""
        candidati.append({"p": prezzo, "modello": titolo,
                          "img": src if src.startswith("https://") else ""})
    if not candidati:
        return None
    return min(candidati, key=lambda c: c["p"])


def scrivi_html(dati, html_path: Path):
    if not html_path.exists():
        print(f"! {html_path.name} non trovato: salto l'aggiornamento della pagina")
        return
    testo = html_path.read_text(encoding="utf-8")
    blocco = "/*PREZZI_INIZIO*/var PREZZI_REALI=" + json.dumps(dati, ensure_ascii=False, separators=(",", ":")) + ";/*PREZZI_FINE*/"
    nuovo, n = re.subn(r"/\*PREZZI_INIZIO\*/.*?/\*PREZZI_FINE\*/", lambda m: blocco, testo, flags=re.S)
    if not n:
        print("! Nella pagina manca il blocco /*PREZZI_INIZIO*/ ... /*PREZZI_FINE*/")
        return
    html_path.write_text(nuovo, encoding="utf-8")
    print(f"✓ Prezzi scritti dentro {html_path.name}")


def scarica_con_browser():
    """Apre idealo.it in Chromium (Playwright) ed esegue scraper_browser.js dentro la pagina."""
    from playwright.sync_api import sync_playwright

    js = (QUI / "scraper_browser.js").read_text(encoding="utf-8")
    inizio = js.index("(async(RITORNA)=>{") + 1
    fine = js.rindex("})(false);") + 1
    funzione = js[inizio:fine]
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        ctx = b.new_context(locale="it-IT", user_agent=HEADERS["User-Agent"], viewport={"width": 1366, "height": 900})
        pg = ctx.new_page()
        r = pg.goto("https://www.idealo.it/", wait_until="domcontentloaded", timeout=60000)
        print(f"idealo.it ha risposto {r.status if r else '?'}")
        pg.wait_for_timeout(3000)
        dati = pg.evaluate(funzione, True)
        b.close()
    return dati.get("prezzi", {})


def main():
    ap = argparse.ArgumentParser(description="Aggiorna i prezzi della pagina da idealo.it")
    ap.add_argument("--prodotti", default=QUI / "prodotti.json", type=Path)
    ap.add_argument("--out", default=QUI / "prezzi.json", type=Path)
    ap.add_argument("--html", default=QUI / "index.html", type=Path)
    ap.add_argument("--solo", help="aggiorna solo questo prodotto (nome come nella pagina)")
    ap.add_argument("--browser", action="store_true", help="usa Chromium con Playwright invece delle richieste semplici")
    ap.add_argument("--solo-html", action="store_true", help="copia prezzi.json dentro la pagina e basta")
    a = ap.parse_args()

    vecchi = {}
    if a.out.exists():
        vecchi = json.loads(a.out.read_text(encoding="utf-8"))
    if a.solo_html:
        scrivi_html(vecchi, a.html)
        return

    if a.browser:
        nuovi = scarica_con_browser()
        prezzi = dict(vecchi.get("prezzi", {}))
        prezzi.update(nuovi)
        print(f"\n✓ {len(nuovi)} prezzi aggiornati con il browser")
        if len(nuovi) < 20:
            sys.exit("Troppi pochi prezzi trovati: probabilmente idealo ha bloccato il browser. Non salvo niente.")
        dati = {"aggiornato": dt.date.today().isoformat(), "fonte": "idealo.it", "prezzi": prezzi}
        a.out.write_text(json.dumps(dati, ensure_ascii=False, indent=1), encoding="utf-8")
        scrivi_html(dati, a.html)
        return

    import requests

    prodotti = json.loads(a.prodotti.read_text(encoding="utf-8"))
    if a.solo:
        if a.solo not in prodotti:
            sys.exit(f"'{a.solo}' non è in {a.prodotti.name}")
        prodotti = {a.solo: prodotti[a.solo]}

    prezzi = dict(vecchi.get("prezzi", {}))
    s = requests.Session()
    ok = ko = 0
    for i, (nome, cfg) in enumerate(prodotti.items(), 1):
        try:
            r = cerca(s, nome, cfg)
        except Exception as e:  # rete, blocco, pagina cambiata
            r = None
            print(f"[{i}/{len(prodotti)}] {nome}: errore ({e})")
        if r:
            prezzi[nome] = r
            ok += 1
            print(f"[{i}/{len(prodotti)}] {nome}: € {r['p']:.2f}  ({r['modello']})")
        else:
            ko += 1
            print(f"[{i}/{len(prodotti)}] {nome}: non trovato, tengo il prezzo di prima")
        time.sleep(random.uniform(1.2, 2.5))  # gentile con il sito

    dati = {"aggiornato": dt.date.today().isoformat(), "fonte": "idealo.it", "prezzi": prezzi}
    a.out.write_text(json.dumps(dati, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n✓ {ok} prezzi aggiornati, {ko} non trovati. Salvato {a.out.name}")
    scrivi_html(dati, a.html)


if __name__ == "__main__":
    main()
