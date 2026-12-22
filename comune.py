"""Regole comuni per riconoscere il prodotto giusto e per scrivere i prezzi dentro index.html."""
import json
import re
from pathlib import Path

# Parole che indicano una variante diversa (es. "Ti", "XT"): se compaiono nel titolo
# ma non nelle "parole" del prodotto, il risultato viene scartato.
VARIANTI = {"ti", "xt", "xtx", "super", "gre", "plus", "pro", "max", "ii", "evo", "xl", "dx", "fx"}
# Risultati da scartare sempre: PC completi, accessori, usato.
ESCLUDI = {"pc", "notebook", "laptop", "computer", "bundle", "barebone", "workstation",
           "waterblock", "eisblock", "backplate", "riser", "cavo", "cable", "bracket", "staffa",
           "adattatore", "adapter", "mounting", "ricondizionato", "usato", "refurbished",
           "sodimm", "filtro", "compatibile", "phs",
           # annunci della sola scatola o di pezzi guasti
           "scatola", "vuota", "vuoto", "leer", "leerkarton", "empty", "vide", "vacia", "defekt", "difettoso", "guasto", "ricambi"}
CATEGORIE = ["ssd", "hdd", "ryzen", "core", "geforce", "radeon", "ddr4", "ddr5", "windows"]


def norm(s: str) -> str:
    s = s.lower().replace("so-dimm", "sodimm")
    s = re.sub(r"(\d+)\s*(gb|tb|w|mm)\b", r"\1\2", s)
    return re.sub(r"[^a-z0-9+]+", " ", s).strip()


def corrisponde(titolo: str, parole: str) -> bool:
    """Tutte le parole devono esserci nel titolo.
    "~parola" basta che compaia dentro un'altra, "-parola" non deve esserci,
    "+parola" è ammessa anche se di solito viene scartata (es. "mouse per PC")."""
    n = norm(titolo)
    tk = set(n.split())
    pw = parole.split()
    neg = [p[1:] for p in pw if p.startswith("-")]
    pw = [p for p in pw if not p.startswith("-")]
    ammesse = {p[1:] for p in pw if p.startswith("+")}
    pw = [p for p in pw if not p.startswith("+")]
    ps = {p.lstrip("~") for p in pw}
    if any(x in tk for x in neg):
        return False
    for p in pw:
        if p.startswith("~"):
            if p[1:] not in n:
                return False
        elif p not in tk:
            return False
    if any(v in tk and v not in ps | ammesse for v in VARIANTI):
        return False
    if (tk & ESCLUDI) - ps - ammesse:
        return False
    if "ddr4" not in ps and "ddr5" not in ps and ({"ddr4", "ddr5"} & tk):
        return False
    return sum(1 for c in CATEGORIE if c in tk and c not in ps) < 2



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


