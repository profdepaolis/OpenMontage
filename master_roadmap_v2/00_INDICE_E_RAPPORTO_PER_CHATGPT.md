# 00 — INDICE E RAPPORTO UNICO PER LA REVISIONE

**Progetto**: KORA STUDIO — Master Roadmap Evolutiva v2.0
**Fase**: sola analisi e progettazione preventiva · **Data**: 20 dicembre 2026
**Baseline di riferimento**: tag `v3.7.5.2-mac-intel-baseline` → commit `c84ee02`
**Nessuna riga di codice modificata. Nessuna installazione. Nessuna sintesi. Nessun tag.**

---

## 1. Documenti del progetto

| File | Contenuto | §12 |
|---|---|---|
| `01_AUDIT_CODICE_E_FUNZIONI.md` | inventario per area con file/funzione/riga e stato (OPERATIVO / PARZIALE / NOMINALE / ASSENTE), mappa dell'architettura reale, registro A.1–A.8 + B.1, conflitti strutturali, limiti dell'audit | 1, 2 |
| `02_ARCHITETTURA_INTEGRATA.md` | stato canonico unico, precedenze, modello dati, contratto versionato, API, timeline unica, impronte/revisioni/export manifest, regole anti-duplicazione, dipendenze fra moduli | 3, 4 |
| `03_HYPERFRAMES_STRATEGIA_E_WIREFRAME.md` | che cosa è oggi «HyperFrames» (verificato), strategie S1/S2/S3, matrice su 12 criteri, raccomandazione ibrida, gate G1–G6, catalogo template, wireframe di editor e libreria | 5, 6 |
| `04_MODULO_A_MANUTENZIONE.md` | A.1–A.8 con stato, proposta, prova, impegno; criteri di accettazione; perché A precede tutto | 2, 9 |
| `05_MODULO_B_TYPOGRAPHY_STUDIO.md` | B0–B13, contratto adattatore, matrice prove, tolleranze di equivalenza anteprima/master, vocabolario di animazione, rischi | 5, 8, 9 |
| `06_MODULO_C_CINEMATIC_EDITOR.md` | C1–C9, modello temporale, come portare le transizioni dalla dichiarazione all'effetto, wireframe timeline e scheda clip, prove | 7, 8 |
| `07_MODULO_D_SONIC_SIGNATURE.md` | cinque decisioni come vincoli, D1–D10, risolutore unico della firma, compatibilità, prove | 7, 8 |
| `08_COMPATIBILITA_RISCHI_ORDINE_E_ACCETTAZIONE.md` | matrice di compatibilità, rischi R1–R10, ordine di sviluppo in 5 fasi, criteri di accettazione | 6, 9, 10 |
| `09_PIANO_COLLAUDI_E_CONSEGNA.md` | criteri di collaudo, stato di riferimento della suite, fixture sintetiche, requisiti di consegna, formato del rapporto | 8, 9 |
| `10_DECISIONI_RESIDUE.md` | otto domande aperte per il PO, con nota di trasparenza sulle sezioni non lette | 10 |

## 2. Sintesi per la revisione (le sei conclusioni che contano)

**1. «Hyperframes» nella GUI è un preset nativo, non un motore (verificato).**
`hyperframes_captions.py` disegna con **PIL** (`render_styled_caption_png` r.295), dichiara
`engine: "kora_native"` per tutti gli stili, e produce filtri FFmpeg
(`build_hyperframes_vf_filters` r.655). L'unico ponte verso il motore esterno è
`export_hyperframes_workspace` (r.75), chiamato da `cinematic_editor.py:639`: scrive un
workspace HTML/CSS/GSAP che **nessuno ha mai verificato renderizzabile** contro una CLI reale.
Conclusione: della roadmap si può parlare di HyperFrames come **direzione**, non come capacità.

**2. Esistono due percorsi di disegno del testo nello stesso modulo (verificato).**
`composizione.py:70` usa `hyperframes_captions.build_caption_segments_for_scene`;
`composizione.py:115` e `:193` usano `text_overlay.segmenti_testo` e `filtri_overlay`.
A questo si aggiunge `caption_designer` come terza sorgente di stile. È esattamente il
«doppio rendering» che il documento vieta. Proposta: `engine` per elemento, `engine_effettivo`
calcolato, test che conta i layer nel comando FFmpeg.

**3. Il difetto dell'editor è confermato e localizzato.**
`TypographyStudio.tsx` ha controlli numerici, colore, preset e `override_testo`, ma **nessun
campo di contenuto libero** collegato all'elemento: «+ testo» non apre un editor con il
testo modificabile. Il test «Nuovo testo» richiesto dal documento **fallisce** oggi sulla
versione `c84ee02`: è la prova che il modulo B serve.

**4. La scelta della firma non ha effetto (verificato) e la promozione è pericolosa.**
`firma.py:272` trasporta `firma_id`, ma l'asset che si monta resta `sonic_signature.asset_attuale()`:
la scelta dell'utente è decorativa. Peggio: `approva_variante` (r.204) **promuove la variante
ad asset ufficiale**, salvando il precedente come `ufficiale_precedente_<data>.mp3`. È
incompatibile con la protezione assoluta di D1. Proposta: risolutore unico id+versione→hash,
approvazione **in libreria**, promozione disattivata come atto separato.

**5. Le transizioni sono un'etichetta, non un effetto (verificato).**
Il codice lo dichiara: `cinematic_editor.py:1079` e `piano_composizione.py:392` scrivono
«la transizione è registrata, non applicata»; non esiste alcun `xfade`. La correzione tocca
cinque punti insieme (piano, comando, anteprima, impronta, GUI): se l'anteprima non le
applica, il modulo non è accettabile.

**6. La raccomandazione è l'ibrido con nativo per default, non HyperFrames-principale.**
S2 (HyperFrames principale) violerebbe tre vincoli in un colpo: sostituirebbe il motore
stabile, imporrebbe una catena Node/browser su Mac Intel 10.15 non verificata, e renderebbe
i tre Reel non riproducibili senza riscrittura. S3 mantiene un solo piano, lascia la porta
aperta e subordina l'accensione a sei gate misurabili con fallback **dichiarato**.

## 3. Copertura dei deliverable della §12

| # | Deliverable richiesto | Dove | Stato |
|---|---|---|---|
| 1 | Analisi del codice con distinzione verificato/dichiarato/ipotizzato/da verificare | `01` (tabelle + §5) | completo |
| 2 | Funzionalità operative, parziali, mancanti; anomalie | `01` §2–§3 | completo |
| 3 | Dipendenze fra i moduli e architettura integrata senza duplicazioni | `02` §8–§9, `08` §1 | completo |
| 4 | Confronto nativo / HyperFrames-principale / ibrido con go/no-go e fallback esplicito | `03` §2–§4 | completo, con matrice da riconciliare (v. §5) |
| 5 | Specifiche tecniche per requisito (ID, fonte, stato, confronto, proposta, dipendenze, stima, prova) | `04`, `05`, `06`, `07` | completo |
| 6 | Wireframe | `03` §7 (testi, editor, libreria), `06` §4 (timeline, scheda clip) | completo (testuali, non grafici: la fase non prevede strumenti di disegno) |
| 7 | Modello dati e contratto versionato | `02` §3–§4 | completo |
| 8 | Compatibilità, rischi, ordine di sviluppo | `08` | completo |
| 9 | Matrice di collaudo | `05` §3, `06` §5, `07` §5, `09` | completo |
| 10 | Criteri di accettazione | `08` §4, `09` §4 | completo |

## 4. Stime: solo relative

Nessun impegno temporale è stato inventato. Le stime sono espresse in **bassa / media / alta**
per singolo requisito, e l'ordine di sviluppo è espresso in **dipendenze**, non in date.
Sintesi per modulo: A = bassa-media · B = media-alta (l'editor è medio, il contratto e
l'equivalenza anteprima/master sono alti) · C = media-alta (le transizioni sono il punto
più delicato) · D = media, con il rischio più alto sulla protezione.

## 5. Dichiarazioni di limite (obbligatorie)

1. **Sezioni non lette integralmente**: lo strumento di lettura del documento ufficiale ha
   restituito ripetutamente inizio e fine omettendo il centro. Restano parzialmente ignote
   la matrice di B1 su dodici criteri, le sezioni **B3–B4** e la coda di **D9**. Il progetto
   le copre con proposte motivate ed etichettate «da riconciliare»; **non** finge di averle lette.
   È la domanda Q8 di `10`.
2. **Nessuna esecuzione**: nessun test è stato lanciato in questa fase; lo stato «628 PASS /
   92 FAIL / 8 ERROR / 33 SKIP» è il riferimento della baseline, non un risultato di oggi.
3. **Misure non ripetute**: le risoluzioni delle sei clip e i valori di loudness sono
   **dichiarati** dal documento e dal collaudo accettato, non rimisurati (mancano `ffprobe`
   e i file nella sandbox).
4. **HyperFrames**: nessuna versione, nessun limite, nessuna licenza è stata verificata
   perché la fase vieta installazioni e la consultazione della documentazione ufficiale non
   è stata possibile con gli strumenti disponibili; il gate G1 è quindi **aperto**, non superato.
5. **Progetti e firma**: nessuna scrittura su DB, progetti, asset, backup; hash della firma
   istituzionale non toccato.

## 6. Richiesta

Il progetto è completo nei limiti dichiarati. Si chiede:

1. revisione critica dei punti 2–6 della sintesi (§2), con particolare attenzione alla
   raccomandazione S3 e ai gate G1–G6;
2. risposta alle otto domande di `10`, in particolare Q1 (nome «Hyperframes»), Q3
   (promozione futura) e **Q8** (sezioni non lette);
3. **autorizzazione esplicita** del PO prima di qualunque sviluppo.

Da questo momento il lavoro si ferma: nessun codice, nessuna installazione, nessun tag,
nessuna baseline nuova.
