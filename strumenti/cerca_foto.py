"""Scarica le foto ufficiali dei prodotti dalle pagine dei produttori.

Legge solo i metadati pubblici della pagina (og:image, twitter:image, JSON-LD
"image"). Se un sito rifiuta la richiesta, il prodotto viene saltato.
Le foto candidate finiscono in foto_candidati/ per essere scelte a mano.
"""
import io, json, re, sys, time
from pathlib import Path
from urllib.parse import urljoin

import requests
from PIL import Image

PAGINE = json.loads(Path(__file__).with_name("pagine_foto.json").read_text())
OUT = Path("foto_candidati")
OUT.mkdir(exist_ok=True)
PAUSA = 25
UA = {"User-Agent": "Mozilla/5.0 (compatible; pc-builder-foto/1.0; +https://github.com/Corbezz/pc-builder)",
      "Accept-Language": "it,en;q=0.8"}


def slug(t):
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


def immagini(html, base):
    trovate = []
    for pat in (r'<meta[^>]+(?:property|name)=["\'](?:og:image|og:image:url|twitter:image)["\'][^>]*content=["\']([^"\']+)',
                r'<meta[^>]+content=["\']([^"\']+)["\'][^>]*(?:property|name)=["\'](?:og:image|twitter:image)["\']'):
        trovate += re.findall(pat, html, re.I)
    for blocco in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', html, re.S | re.I):
        trovate += re.findall(r'"image"\s*:\s*\[?\s*"([^"]+)"', blocco)
    viste, ris = set(), []
    for u in trovate:
        u = urljoin(base, u.replace("&amp;", "&"))
        if u.startswith("https://") and "Glass.Mapper" not in u and u not in viste:
            viste.add(u)
            ris.append(u)
    return ris[:4]


riepilogo = {}
for nome, pagine in PAGINE.items():
    s, n = slug(nome), 0
    riepilogo[nome] = []
    for pagina in pagine:
        r = None
        try:
            parola = None
            if pagina.startswith("cerca:"):
                # cerca il modello sul comparatore e apre il primo prodotto trovato
                rs = requests.get("https://geizhals.de/", params={"fs": pagina[6:], "hloc": "de"}, headers=UA, timeout=60)
                link = re.search(r'href="((?:https://geizhals\.de/)?[a-z0-9-]+-a\d+\.html)', rs.text)
                print(f"{rs.status_code} cerca {pagina[6:]} -> {link.group(1) if link else 'niente'}")
                if not link:
                    continue
                pagina = urljoin("https://geizhals.de/", link.group(1))
            if pagina.startswith("img:"):
                lista = [pagina[4:]]
            else:
                if "|" in pagina:
                    pagina, parola = pagina.split("|", 1)
                time.sleep(PAUSA)  # una richiesta ogni tanto, per non pesare sul sito
                r = requests.get(pagina, headers=UA, timeout=60)
                if r.status_code == 429:  # il sito chiede di rallentare: aspetto quanto dice e riprovo una volta
                    attesa = int(r.headers.get("Retry-After", "90") or 90)
                    print(f"429, aspetto {attesa}s")
                    time.sleep(min(attesa, 300))
                    r = requests.get(pagina, headers=UA, timeout=60)
                print(f"{r.status_code} {pagina}")
                if r.status_code == 200:  # copia della pagina per leggere il prezzo con calma
                    (OUT / "pagine").mkdir(exist_ok=True)
                    import gzip
                    (OUT / "pagine" / (slug(nome) + "_" + str(len(list((OUT / "pagine").glob(slug(nome) + "_*")))) + ".html.gz")).write_bytes(gzip.compress(r.content))
                if r.status_code != 200:
                    continue
                lista = immagini(r.text, r.url)
                if parola:
                    lista = [urljoin(r.url, u.replace("&amp;", "&")) for u in
                             re.findall(r'(?:src|href|data-src|srcset)=["\']([^"\']+)', r.text, re.I) if parola in u.lower() and "Glass.Mapper" not in u][:3] + [u for u in lista if parola in u.lower()]
            if not pagina.startswith("img:") and r.status_code == 200:
                m = re.search(r'"lowPrice"\s*:\s*"?([0-9]+(?:[.,][0-9]+)?)', r.text) or re.search(r'ab &euro;\s*([0-9.]+,[0-9]{2})|ab €\s*([0-9.]+,[0-9]{2})', r.text)
                if m:
                    v = next(g for g in m.groups() if g)
                    v = float(v.replace(".", "").replace(",", ".")) if "," in v else float(v)
                    riepilogo.setdefault("_prezzi", {}).setdefault(nome, []).append({"p": v, "pagina": pagina, "titolo": (re.search(r"<title>(.*?)</title>", r.text, re.S).group(1).strip() if "<title>" in r.text else "")})
                    print("   prezzo", v)
            for u in lista:
                try:
                    ri = requests.get(u, headers=UA, timeout=25)
                    im = Image.open(io.BytesIO(ri.content))
                    if im.mode in ("RGBA", "LA", "P"):
                        im = im.convert("RGBA")
                        sfondo = Image.new("RGB", im.size, "white")
                        sfondo.paste(im, mask=im.split()[-1])
                        im = sfondo
                    im = im.convert("RGB")
                except Exception as e:
                    print("   ! immagine illeggibile", u, e)
                    continue
                n += 1
                im.thumbnail((800, 800))
                f = OUT / f"{s}_{n}.jpg"
                im.save(f, quality=85)
                riepilogo[nome].append({"file": f.name, "url": u, "pagina": pagina, "dim": im.size, "titolo": (re.search(r"<title>(.*?)</title>", r.text, re.S).group(1).strip() if r is not None and "<title>" in r.text else "")})
                print("   ok", f.name, im.size, u)
        except Exception as e:
            print("!", pagina, e)

(OUT / "riepilogo.json").write_text(json.dumps(riepilogo, indent=1, ensure_ascii=False))
print("senza foto:", [k for k, v in riepilogo.items() if not v and k != "_prezzi"])
