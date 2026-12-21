#!/usr/bin/env python3
"""
Aggiorna i prezzi del PC Builder con l'API ufficiale di eBay (Browse API, eBay.it).

Per ogni componente di prodotti.json cerca su eBay.it gli annunci NUOVI a prezzo fisso,
tiene quelli che corrispondono davvero al modello (regole in comune.py),
scarta i venditori con pochi feedback e prende il prezzo più basso spedizione inclusa.
Poi scrive prezzi.json e aggiorna index.html.

Serve un account sviluppatore eBay (gratis): https://developer.ebay.com
Le chiavi "Production" vanno nelle variabili d'ambiente EBAY_CLIENT_ID e EBAY_CLIENT_SECRET
(su GitHub: Settings -> Secrets and variables -> Actions).

Uso:
  pip install requests
  set EBAY_CLIENT_ID=...   (Windows)  /  export EBAY_CLIENT_ID=...  (Linux/Mac)
  set EBAY_CLIENT_SECRET=...
  python prezzi_ebay.py
  python prezzi_ebay.py --solo "AIO 240 mm"
"""
import argparse
import base64
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

import requests

from comune import corrisponde, scrivi_html

QUI = Path(__file__).resolve().parent
TOKEN_URL = "https://api.ebay.com/identity/v1/oauth2/token"
SEARCH_URL = "https://api.ebay.com/buy/browse/v1/item_summary/search"
MIN_FEEDBACK = 50        # numero minimo di feedback del venditore
MIN_POSITIVI = 97.0      # percentuale minima di feedback positivi


def token(client_id, secret):
    auth = base64.b64encode(f"{client_id}:{secret}".encode()).decode()
    r = requests.post(
        TOKEN_URL,
        headers={"Authorization": f"Basic {auth}", "Content-Type": "application/x-www-form-urlencoded"},
        data={"grant_type": "client_credentials", "scope": "https://api.ebay.com/oauth/api_scope"},
        timeout=30,
    )
    if r.status_code != 200:
        sys.exit(f"eBay non ha accettato le chiavi ({r.status_code}): {r.text[:300]}")
    return r.json()["access_token"]


def euro(x):
    try:
        return float(x["value"]) if x and x.get("currency") == "EUR" else None
    except (TypeError, ValueError, KeyError):
        return None


def cerca(sess, tok, nome, cfg):
    lo, hi = round(cfg["rif"] * 0.3), round(cfg["rif"] * 8)
    params = {
        "q": cfg["cerca"],
        "filter": f"conditions:{{NEW}},buyingOptions:{{FIXED_PRICE}},price:[{lo}..{hi}],priceCurrency:EUR,deliveryCountry:IT",
        "sort": "price",
        "limit": "50",
    }
    r = sess.get(
        SEARCH_URL,
        params=params,
        headers={"Authorization": f"Bearer {tok}", "X-EBAY-C-MARKETPLACE-ID": "EBAY_IT", "Accept-Language": "it-IT"},
        timeout=30,
    )
    if r.status_code != 200:
        raise RuntimeError(f"eBay ha risposto {r.status_code}")
    migliori = []
    for it in r.json().get("itemSummaries", []):
        titolo = it.get("title", "")
        prezzo = euro(it.get("price"))
        if not prezzo or not corrisponde(titolo, cfg["parole"]):
            continue
        sel = it.get("seller") or {}
        try:
            if int(sel.get("feedbackScore", 0)) < MIN_FEEDBACK or float(sel.get("feedbackPercentage", 0)) < MIN_POSITIVI:
                continue
        except (TypeError, ValueError):
            continue
        sped = (it.get("shippingOptions") or [{}])[0].get("shippingCost")
        totale = prezzo + (euro(sped) or 0)
        img = (it.get("image") or {}).get("imageUrl", "")
        migliori.append({"p": round(totale, 2), "modello": titolo,
                         "img": img if img.startswith("https://") else "",
                         "url": it.get("itemWebUrl", ""), "fonte": "eBay.it"})
    if not migliori:
        return None
    return min(migliori, key=lambda x: x["p"])


def main():
    ap = argparse.ArgumentParser(description="Aggiorna i prezzi con l'API ufficiale di eBay.it")
    ap.add_argument("--prodotti", default=QUI / "prodotti.json", type=Path)
    ap.add_argument("--out", default=QUI / "prezzi.json", type=Path)
    ap.add_argument("--html", default=QUI / "index.html", type=Path)
    ap.add_argument("--solo", help="aggiorna solo questo prodotto")
    a = ap.parse_args()

    cid, sec = os.environ.get("EBAY_CLIENT_ID"), os.environ.get("EBAY_CLIENT_SECRET")
    if not cid or not sec:
        # Senza chiavi non è un errore: il sito resta con i prezzi di prima.
        print("::warning::Mancano le chiavi eBay (EBAY_CLIENT_ID e EBAY_CLIENT_SECRET): prezzi non aggiornati. Vedi LEGGIMI.md")
        return

    prodotti = json.loads(a.prodotti.read_text(encoding="utf-8"))
    if a.solo:
        prodotti = {a.solo: prodotti[a.solo]}
    vecchi = json.loads(a.out.read_text(encoding="utf-8")) if a.out.exists() else {}
    prezzi = dict(vecchi.get("prezzi", {}))

    tok = token(cid, sec)
    s = requests.Session()
    ok = ko = 0
    for i, (nome, cfg) in enumerate(prodotti.items(), 1):
        try:
            r = cerca(s, tok, nome, cfg)
        except Exception as e:
            r = None
            print(f"[{i}/{len(prodotti)}] {nome}: errore ({e})")
        if r:
            prezzi[nome] = r
            ok += 1
            print(f"[{i}/{len(prodotti)}] {nome}: € {r['p']:.2f}  ({r['modello']})")
        else:
            ko += 1
            print(f"[{i}/{len(prodotti)}] {nome}: non trovato, tengo il prezzo di prima")
        time.sleep(0.3)

    if ok == 0:
        sys.exit("Nessun prezzo trovato: non salvo niente.")
    dati = {"aggiornato": dt.date.today().isoformat(), "fonte": "eBay.it", "prezzi": prezzi}
    a.out.write_text(json.dumps(dati, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n✓ {ok} prezzi aggiornati da eBay.it, {ko} non trovati")
    scrivi_html(dati, a.html)


if __name__ == "__main__":
    main()
