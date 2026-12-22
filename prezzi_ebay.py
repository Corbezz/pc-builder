#!/usr/bin/env python3
"""
Aggiorna i prezzi del PC Builder con l'API ufficiale di eBay (Browse API).
Cerca prima su eBay.it, poi su eBay.de, .fr e .es (solo offerte che spediscono in Italia).

Per ogni componente di prodotti.json cerca su eBay.it gli annunci NUOVI a prezzo fisso,
tiene quelli che corrispondono davvero al modello (regole in comune.py),
scarta i venditori con pochi feedback e prende il prezzo più basso spedizione inclusa.
Il prezzo eBay si affianca a quello già trovato su idealo o Geizhals: il sito mostra il più
basso dei due e indica anche l'altro. Dopo GIORNI_BASE giorni il vecchio prezzo lascia il posto a eBay.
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
GIORNI_BASE = 30         # oltre questi giorni un prezzo idealo/Geizhals è vecchio: se c'è, vale eBay
GIORNI_EBAY = 3          # un'offerta eBay non più ritrovata resta al massimo questi giorni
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


# Negozi in ordine: prima eBay Italia, poi gli eBay europei che spediscono in Italia.
MERCATI = [
    ("EBAY_IT", "eBay.it", "it-IT"),
    ("EBAY_DE", "eBay.de", "de-DE"),
    ("EBAY_FR", "eBay.fr", "fr-FR"),
    ("EBAY_ES", "eBay.es", "es-ES"),
]


def cerca(sess, tok, cfg, mercato=MERCATI[0], base=None):
    """Miglior offerta nuova per un prodotto su un marketplace eBay, o None."""
    mid, sito, lingua = mercato
    # Un prezzo sotto la metà di quello degli altri negozi quasi sempre è una truffa o la sola scatola.
    lo, hi = (base * 0.5, base * 3) if base else (cfg["rif"] * 0.5, cfg["rif"] * 8)
    lo, hi = round(lo, 2), round(hi, 2)
    params = {
        "q": cfg["cerca"],
        "filter": f"conditions:{{NEW}},buyingOptions:{{FIXED_PRICE}},price:[{lo}..{hi}],priceCurrency:EUR,deliveryCountry:IT",
        "sort": "price",
        "limit": "50",
    }
    r = sess.get(
        SEARCH_URL,
        params=params,
        headers={"Authorization": f"Bearer {tok}", "X-EBAY-C-MARKETPLACE-ID": mid,
                 "X-EBAY-C-ENDUSERCTX": "contextualLocation=country=IT", "Accept-Language": lingua},
        timeout=30,
    )
    if r.status_code != 200:
        raise RuntimeError(f"{sito} ha risposto {r.status_code}")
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
        url = it.get("itemWebUrl", "")
        migliori.append({"p": round(totale, 2), "modello": titolo,
                         "img": img if img.startswith("https://") else "",
                         "url": url if url.startswith("https://") else "",
                         "fonte": sito, "negozio": str(sel.get("username", ""))[:60]})
    if not migliori:
        return None
    return min(migliori, key=lambda x: x["p"])


def cerca_ovunque(sess, tok, cfg, base=None):
    """Prova i negozi in ordine e si ferma al primo che ha il prodotto."""
    errori = []
    for m in MERCATI:
        try:
            r = cerca(sess, tok, cfg, m, base)
        except Exception as e:  # un negozio giù non blocca gli altri
            errori.append(str(e))
            continue
        if r:
            return r, errori
        time.sleep(0.2)
    return None, errori


def eta(offerta, oggi):
    """Giorni passati da quando l'offerta è stata vista."""
    try:
        return (oggi - dt.date.fromisoformat(offerta.get("data", ""))).days
    except ValueError:
        return 9999


def unisci(voce, nuova, cfg, oggi):
    """Mette insieme il prezzo già noto e quello eBay; in testa va quello da mostrare."""
    voce = voce or {}
    semplice = {k: v for k, v in voce.items() if k != "offerte"}
    offerte = voce.get("offerte") or ({} if not semplice else
                                      {"ebay" if semplice.get("fonte", "").startswith("eBay") else "base": semplice})
    base, ebay = offerte.get("base"), nuova or offerte.get("ebay")
    if ebay and not nuova and base and eta(ebay, oggi) > GIORNI_EBAY:
        ebay = None
    if nuova and base and not cfg.get("generico"):
        # Stesso modello: tengo nome e foto già controllati, non quelli dell'annuncio
        nuova["modello"] = base.get("modello", nuova["modello"])
        nuova["img"] = base.get("img", "")
    if not base or not ebay:
        scelta = base or ebay
    elif eta(base, oggi) > GIORNI_BASE:
        scelta = ebay
    else:
        scelta = min(base, ebay, key=lambda x: x["p"])
    if not scelta:
        return None
    return {**scelta, "offerte": {k: v for k, v in (("base", base), ("ebay", ebay)) if v}}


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
    giorno = dt.date.today()
    oggi = giorno.isoformat()
    for v in prezzi.values():  # prezzi vecchi senza data/negozio: vengono dall'aggiornamento del 20/12 su idealo
        v.setdefault("data", vecchi.get("aggiornato", ""))
        v.setdefault("fonte", vecchi.get("fonte", "idealo.it"))
    for i, (nome, cfg) in enumerate(prodotti.items(), 1):
        prima = prezzi.get(nome)
        base = ((prima or {}).get("offerte") or {}).get("base") or (prima if prima and not prima["fonte"].startswith("eBay") else None)
        r, errori = cerca_ovunque(s, tok, cfg, base["p"] if base else None)
        if r:
            r["data"] = oggi
        voce = unisci(prima, r, cfg, giorno)
        if voce:
            prezzi[nome] = voce
        if r:
            ok += 1
            print(f"[{i}/{len(prodotti)}] {nome}: € {r['p']:.2f} su {r['fonte']} ({r['negozio']}) - {r['modello']}")
        else:
            ko += 1
            dove = f"tengo € {prima['p']:.2f} di {prima['fonte']} del {prima['data']}" if prima else "nessun prezzo reale"
            print(f"[{i}/{len(prodotti)}] {nome}: non trovato, {dove}" + (f" ({'; '.join(errori)})" if errori else ""))
        time.sleep(0.3)

    if ok == 0:
        sys.exit("Nessun prezzo trovato: non salvo niente.")
    dati = {"aggiornato": oggi, "fonte": "idealo, Geizhals ed eBay", "prezzi": prezzi}
    a.out.write_text(json.dumps(dati, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n✓ {ok} prezzi aggiornati, {ko} non trovati (tengono l'ultimo prezzo trovato)")
    scrivi_html(dati, a.html)


if __name__ == "__main__":
    main()
