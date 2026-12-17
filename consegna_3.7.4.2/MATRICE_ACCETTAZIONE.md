# Matrice di accettazione — KORA Studio 3.7.4.2

Legenda: **✔ verificato** (con evidenza nel pacchetto) · **✖ non verificato** ·
**◐ parziale** (detto sotto) · **⏭ saltato** (ambiente, dichiarato).

## A. I controlli avanzati del Typography Studio

| # | Richiesta dell'utente | Esito | Prova |
|---|---|---|---|
| A1 | Coordinate **X/Y** personalizzate | ✔ | `pannello_elementi.json`: `aria-label="X"`, `"Y"`; salvataggio `{"scene":{"3":{"testi":{"0":{"y":-25}}}}}` (collaudo pannello) |
| A2 | **Ombra**: colore, intensità, distanza, sfocatura | ✔ | `[aria-label="ombra colore HEX" | "ombra Intensità" | "ombra Distanza (px)" | "ombra Sfocatura (px)"]`; payload `{"ombra":{"offset":9,"colore":"#8B1E3F",…}}`; pixel: `test_lo_scrim_ha_il_colore_…`, `test_i_rinforzi_accettano_solo_campi_noti_e_nei_limiti` |
| A3 | **Contorno**: colore, spessore | ✔ | `contorno colore HEX`, `contorno Spessore (px)`; `typography.RINFORZI["contorno"]` con limiti |
| A4 | **Gradiente**: attivazione, intensità | ✔ | `[aria-label="Gradiente: attivo"]`, `gradiente Intensità`, `gradiente colore HEX` |
| A5 | **Sfondo e scrim**: attivazione, colore, opacità, margini | ✔ | `sfondo colore HEX`, `sfondo Opacità`, `sfondo Raggio (px)`, `sfondo Margine orizz. (px)`, `sfondo Margine vert. (px)`; `_velo_sfondo` usa colore e margini; prova con margine `0` (prima tornava 26) |
| A6 | **Animazioni** di ingresso/uscita e **durata** | ✔ | `[aria-label="durata_animazione"]`, selettori Ingresso/Uscita; payload `{"durata_animazione":1.2}`; `LIMITI["durata_animazione"] = [0,3]` |
| A7 | Contrasto **automatico o completamente manuale** | ✔ | pulsanti «Automatico (brand)» / «Completamente manuale»; `anteprime.json`: manuale → `colore #FFC400`, `sfondo.attivo false` |
| A8 | **Disattivazione delle correzioni automatiche** | ✔ | `[aria-label="Consenti correzioni automatiche anche in manuale"]`; payload `correzioni_automatiche: true/false`; `decide()` non accende nulla con `false` |

## B. Criteri di accettazione

| # | Criterio | Esito | Evidenza |
|---|---|---|---|
| B1 | La modalità manuale rispetta le scelte dell'utente | ✔ | fondo chiaro misurabile: `manuale → sfondo.attivo false · gradiente.attivo false · posizione_scelta null · colore_hex #FFC400` (`confronto_anteprima_mp4.json`) |
| B2 | Il QA segnala il contrasto insufficiente ma **non impone** sfondi né cambia il colore | ✔ | `decide()`: `sotto_soglia true`, `garantito false`, `nota "…correzioni automatiche spente"`, colore invariato; `test_manuale_non_accende_scrim_ne_gradiente` |
| B3 | Modificare un parametro **non** ripristina gli altri | ✔ | pannello: colore → payload `{contrasto}`; dimensione → payload `{dimensione}` (mai tutto lo stile). API: `test_il_colore_manuale_non_riscrive_gli_altri_parametri` |
| B4 | Persistenza a livello **progetto, scena e singolo testo** | ✔ | `test_i_tre_livelli_si_sommano_e_le_provenienze_lo_dicono`: `dimensione 64` (progetto) + `posizione top` (scena) + `colore #FFC400` (testo), provenienza `progetto/scena/elemento`; `override_scena` ora visibile |
| B5 | Controlli **usabili dalla GUI**, non solo endpoint | ✔ | `collaudo_pannello.mjs`: 32/32, 46 controlli trovati e toccati nel DOM, payload verificati uno per uno |
| B6 | Evidenza dell'interfaccia funzionante | ◐ | HTML del componente vero in `evidenze/pannello.html` + inventario `pannello_elementi.json` + anteprima disegnata dal motore `anteprima_manuale.jpg`. **Non** è uno screenshot: nella sandbox non esiste un browser headless utilizzabile (Chromium richiede `libnspr4`, assente) |
| B7 | Corrispondenza **anteprima ↔ MP4** | ✔ | `confronto_anteprima_mp4.json`: colore, `manuale`, `correzioni_automatiche` uguali; oro 16,1 % (anteprima) vs 17,2 % (fotogramma MP4); **0** pixel scuri nella fascia sotto il testo in entrambi. Tavola: `confronto_visuale.png` |

## C. Funzioni che non dovevano rompersi

| # | Funzione | Esito | Evidenza |
|---|---|---|---|
| C1 | Font e misure (3.7.4.1) | ✔ | `test_v3741_font_e_collaudo.py` 7 passed; collaudo A/B 20/22 |
| C2 | Voice Director | ✔ | `collaudo_pannelli.json` |
| C3 | Mixer | ✔ | `collaudo_pannelli.json` (valori dopo riavvio) |
| C4 | Revisioni e archivio | ✔ | `collaudo_pannelli.json` |
| C5 | Cestino e ripristino | ✔ | `collaudo_pannelli.json` · `collaudo_ab.json` (C9, SHA-256 identico) |
| C6 | Firme sonore: nessuna chiamata Cartesia | ✔ | `collaudo_ab.json`: «firma riusata, zero chiamate Cartesia» |
| C7 | Stabilità delle anteprime | ✔ | `collaudo_pannelli.json`: 30 richieste, 30 impronte distinte; `collaudo_ab.json`: 100 richieste, 0 errori |
| C8 | Render reali | ⏭ | due MP4 prodotti; i due controlli che chiedono `ffprobe` sono **saltati** (sandbox senza `ffprobe`), come nella 3.7.4.1 |
| C9 | Suite completa | ◐ | 653 passed · 6 falliti d'ambiente (ffprobe assente, engine locale non disponibile) · 5 saltati |

## D. Cosa resta aperto

1. **Screenshot del pannello**: nella sandbox non c'è un browser headless
   installabile (manca `libnspr4`), quindi l'evidenza dell'interfaccia è l'HTML del
   componente vero + l'inventario dei controlli + i payload registrati. Sul Mac lo
   screenshot si fa in un secondo, con il pannello aperto.
2. **`ffprobe`**: due controlli del collaudo A/B restano saltati qui; sul Mac
   girano.
3. **Prova a schermo intero del pannello sul Mac**: consigliata, per chiudere B6
   con un'immagine.
