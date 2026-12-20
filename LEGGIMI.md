# PC Builder con prezzi reali

## Cosa c'è
- `index.html`: la pagina. I prezzi reali sono già dentro (presi da idealo.it il 20/12/2026).
- `scraper_prezzi.py`: aggiorna i prezzi e li riscrive dentro `index.html`.
- `prodotti.json`: per ogni pezzo del catalogo, cosa cercare su idealo (`cerca`), le parole che il titolo deve contenere (`parole`) e un prezzo di riferimento (`rif`) per scartare risultati assurdi.
- `prezzi.json`: l'ultimo risultato dello scraper.
- `scraper_browser.js`: stessa cosa ma da incollare nella console del browser, se idealo blocca lo script Python.

## Aggiornare i prezzi
```
pip install requests beautifulsoup4
python scraper_prezzi.py
```
Tieni tutti i file nella stessa cartella. Ci mette 3-4 minuti (aspetta un po' tra una richiesta e l'altra per non stressare il sito).
I pezzi non trovati tengono il prezzo di prima e sulla pagina compaiono come "Prezzo indicativo".

Per provarne uno solo: `python scraper_prezzi.py --solo "AIO 240 mm"`

## Se idealo blocca lo script
1. Apri https://www.idealo.it nel browser, F12 → Console
2. Incolla `scraper_browser.js` e premi Invio, aspetta che scarichi `prezzi.json`
3. Metti `prezzi.json` accanto a `index.html` e lancia `python scraper_prezzi.py --solo-html`

## Aggiungere o cambiare un prodotto
Aggiungi una riga in `prodotti.json` con lo stesso nome usato nella pagina (`n:` nel catalogo).
Le parole con `~` davanti possono stare anche dentro un'altra parola (es. `~6000` trova "DDR5-6000"),
quelle con `-` davanti escludono il risultato (es. `-b760m`).

## Nota
Se nel progetto Supabase hai già dei prezzi, quelli reali dello scraper hanno la precedenza.

## Aggiornamento automatico
Il sito è su GitHub Pages e legge `prezzi.json` ogni volta che si apre.
idealo blocca i server di GitHub, quindi l'aggiornamento gira dal tuo PC:
ogni giorno alle 9:00 l'Utilità di pianificazione lancia `aggiorna_prezzi.bat`, che prende i prezzi
con un browser (Playwright), li salva e li carica su GitHub. Il PC deve essere acceso.
Il risultato di ogni giro è in `aggiornamento.log`.

Per installarlo su un altro PC: clona il repository, poi doppio clic su `installa_aggiornamento.bat`.
Per toglierlo: `schtasks /Delete /TN "PC Builder - aggiorna prezzi" /F`
