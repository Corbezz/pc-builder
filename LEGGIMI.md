# PC Builder

Configuratore di PC con prezzi reali. Il cliente sceglie i pezzi (o li fa scegliere dal budget), poi ti manda la build.

## Come si apre
- **Sito:** https://corbezz.github.io/pc-builder/ (serve GitHub Pages attivo: Settings → Pages → branch `main`, cartella `/ (root)`).
- **Telefono (Android/iPhone):** apri il sito in Chrome/Safari → menu → **Installa app** / **Aggiungi a schermata Home**. Si apre a schermo intero come un'app e funziona anche offline.
- **Windows:** `download/PCBuilder.exe`. Doppio clic: si apre in una finestra sua (usa Edge o Chrome). Windows potrebbe dire "PC protetto": premi *Ulteriori informazioni* → *Esegui comunque* (l'exe non è firmato).
- **File singolo:** `index.html` si apre anche da solo, nel browser, senza internet (con i prezzi dell'ultimo aggiornamento che contiene).

In tutti i casi, se c'è internet, la pagina scarica da sola i prezzi più recenti da questo repository (`prezzi.json`).

## Prezzi automatici (API ufficiale eBay)
Ogni mattina alle 6 GitHub lancia `prezzi_ebay.py`. Per ogni pezzo cerca annunci nuovi a prezzo fisso, solo da venditori con almeno 50 feedback e 97% positivi,
e prende il prezzo più basso spedizione inclusa. Il prezzo eBay si affianca a quello di idealo o Geizhals: il sito mostra il più basso e indica anche l'altro. Ordine dei negozi eBay: **eBay.it → eBay.de → eBay.fr → eBay.es** (solo offerte che spediscono in Italia).
Se non lo trova da nessuna parte tiene l'ultimo prezzo trovato, con negozio e data. Sulla pagina ogni prodotto mostra venditore, sito e link all'offerta.
Poi salva `prezzi.json` e aggiorna `index.html`.
(idealo.it blocca i programmi automatici, quindi non si usa più: i prezzi di partenza del 20/12/2026 vengono da lì.)

Da fare una volta sola:
1. Account gratis su https://developer.ebay.com → crea una "Application" → keyset **Production** → copia **App ID** e **Cert ID**.
2. Repository → Settings → Secrets and variables → Actions → New repository secret: `EBAY_CLIENT_ID` e `EBAY_CLIENT_SECRET`.
3. Actions → **"Aggiorna prezzi (eBay)"** → Run workflow.
Senza chiavi il workflow non fa niente (avviso giallo, non errore) e il sito tiene i prezzi di prima.

Attenzione: nella lista Actions ci sono anche giri vecchi falliti (i tentativi con idealo). Il tasto **Re-run** su quelli rifà la versione vecchia: non usarlo.

## File
- `index.html` la pagina · `manifest.webmanifest`, `sw.js`, `icone/` per installarla come app
- `prodotti.json` cosa cercare per ogni pezzo (`cerca`), parole che il titolo deve contenere (`parole`), prezzo di riferimento (`rif`)
- `prezzi.json` ultimi prezzi trovati · `prezzi_ebay.py` aggiornamento · `comune.py` regole di riconoscimento
- `app-windows/` sorgente dell'exe (Go). Ricompilare: `go-winres make` e `GOOS=windows go build -ldflags "-H windowsgui" -o PCBuilder.exe`

## Da sistemare a mano
In `index.html` c'è `OWNER_EMAIL="tuaemail@esempio.it"`: se Supabase non risponde, le richieste partono come email verso quell'indirizzo. Mettici la tua email.
