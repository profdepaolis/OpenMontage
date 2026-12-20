# 01 — PROGETTO TECNICO RICONCILIATO v2.1

**Fase**: sola analisi, ricerca documentale e progettazione preventiva · **Data**: 20 dicembre 2026
**Baseline**: tag `v3.7.5.2-mac-intel-baseline` → commit `c84ee02` (non toccata)
**Sostituisce**: `01_AUDIT…`–`10_DECISIONI_RESIDUE…` v2.0 **per le parti qui riconciliate**;
per tutto il resto la v2.0 resta valida e conservata (v. `LINK_DRIVE.md`).

---

## 1. Documento ufficiale: lettura integrale eseguita

Lo strumento che restituiva solo inizio e fine è stato **abbandonato**. Il documento master
(`KORA_STUDIO_MASTER_ROADMAP_EVOLUTIVA_v2.0.md`, 48 641 byte, `text/markdown`) è stato
**scaricato in byte grezzi** e letto integralmente: **349 righe, tutte le sezioni §1–§13**,
compresa la matrice B1, le sezioni B3–B4 e la coda D9–D10. Nessun requisito è più ignoto.

## 2. Correzioni alla v2.0 (dichiarate, non silenziose)

| # | v2.0 diceva | Il documento ufficiale dice | Fonte verificata | Correzione |
|---|---|---|---|---|
| C1 | «Mac Intel **10.15**» | «macOS **15.8.1** x86_64, Python 3.12.10 nella .venv, FFmpeg/ffprobe 8.0.1-tessus» | master §2.1; `08_INSTALLAZIONE_MACOS/COMPATIBILITA_MACOS.md:10` («macOS 15.8.1, bash 3.2.57»); `10_COLLAUDO_REALE_MACOS/ESITO_COLLAUDO_REALE.md:5` | **macOS 15.8.1 su Intel x86_64**. Ogni futuro requisito di compatibilità si misura su 15.8.1, non su 10.15 |
| C2 | Modulo A descritto come A.1–A.8 | Le **aree** sono A1–A5; **A.1–A.8 e B.1 sono i codici del registro anomalie** citati dentro le aree | master §3 | mappa corretta (§4) |
| C3 | Matrice B1 su 12 criteri «desunti» | 12 criteri ufficiali: qualità visiva, espressività, precisione frame, equivalenza preview/finale, tempi di render/risorse su Intel, dipendenze e licenze, funzionamento locale, manutenibilità, costo, compatibilità con JSON e progetti legacy, cache, regressioni | master §4 B1 | matrice rifatta sui 12 criteri ufficiali (§5) |
| C4 | B3/B4/D9/D10 «sezioni non lette» | contenuto completo acquisito | master §4 B3–B4, §6 D9–D10 | specifiche in §6, §7 |
| C5 | Target audio «−14,5 LUFS» | §9 pone il **target** −14 LUFS e true peak ≤ −1 dBTP; §8 riporta il **misurato** del Teaser 02: −14,5 LUFS, −1,4 dBTP | master §8, §9 | target ≠ evidenza: si collauda sul target, si confronta con l'evidenza |
| C6 | «962/979 file identici» | «962/962 file di **codice** identici; 16 file propri del pacchetto» | master §2.1 | formulazione corretta |
| C7 | «HyperFrames non verificabile» | verificabile: repo, licenza, versione, requisiti, telemetria | `04` | gate aggiornati |

## 3. Invarianti architetturali (confermati, non cambiati)

Valgono le regole della v2.0 `02_ARCHITETTURA_INTEGRATA.md` §1–§9, con tre rinforzi derivati
dalla lettura integrale:

1. **Un solo Piano Effettivo di Composizione**: Creative Studio, Storyboard, Typography Studio,
   Timeline, Mixer, Preview, produzione ed Export leggono lo stesso stato (master §1).
2. **Un elemento testuale = un solo percorso di disegno** (master §1, §4 B8); oggi violato da
   `composizione.py:70` vs `:115/:193` (v. v2.0 `01` §2.1).
3. **Un solo responsabile del rendering per layer**, con adattatori dello stesso piano
   (confermato dal mandato v2.1 §3).

## 4. Mappa corretta del Modulo A

**Aree** (master §3) e **codici del registro** che vi ricadono:

| Area | Contenuto dell'area | Codici registro | File/evidenza |
|---|---|---|---|
| **A1** Installer, preflight, diagnostica, backup | diagnosi preventiva con il codice nuovo in ambiente temporaneo di sola lettura, schema prima/dopo comparabile, interprete verificato, generatore manifest con regex `^[0-9a-f]{64}  ` e rifiuto di manifest vuoto, classificazione FAIL/WARN/PASS, continuità del modello conservativo | **A.1, A.2, A.3, A.5, A.8** | `aggiorna_kora_3.7.5.2.sh`; `tools/collaudo_3752/aggiorna_manifest.py`; `api/app.py:698` |
| **A2** Revisioni, cache, anteprima, audio, export | revisione corrente ≠ di generazione ≠ dell'export; niente revisioni per salvataggi identici; invalidazione per nodo; messaggi di stato onesti | **A.4** (+ impronte) | `render_state.py`, `revision_engine.py`, `export_manager.py` |
| **A3** Motore creativo e provider | incongruenza fra indicatore «motore intelligente — da collegare» e OpenCode mostrato attivo; distinguere locale/remoto/costi, senza chiamate | — (osservazione) | `ai_engine/adapters_cli.py:1,64`; `ai_engine/base.py:436` (`~/.opencode/bin`); `theme_ideation.py:908` (`provider: opencode`) → **il provider esiste come adattatore CLI**: l'indicatore «da collegare» è un'etichetta da correggere, non un motore assente |
| **A4** Controlli firma e provenienza | materializzazione esplicita di una firma attiva per eredità senza due clic e due revisioni; dichiarato 0,95 vs effettivo 0,88; visibilità dell'eredità B.1 senza correzioni retroattive; distinguere attiva/spenta/non specificata e asset montabile | **A.7, A.6, B.1** | `MixerPanel.tsx:191`; `firma.py`; `sonic_signature.py` |
| **A5** Usabilità trasversale | conferme su modifiche salvate, undo/redo, blocco dei comandi in conflitto con job in corso, evidenza delle funzioni non implementate, nessun Terminale/SQLite per un controllo creativo | — (trasversale) | GUI |

**Implicazione progettuale**: le correzioni restano quelle della v2.0 `04`, ma la priorità non
è per numero di anomalia: è **per area**. A1 va per prima (blocca la fiducia nella consegna),
A2 subito dopo (blocca le impronte di B/C/D), A4 insieme a D6 (stessa materia: eredità).

## 5. B1 — matrice sui 12 criteri ufficiali

Legenda: **++** favorevole · **+** accettabile con lavoro · **0** neutro · **−** sfavorevole · **−−** bloccante.
S1 = nativo (PIL+FFmpeg) · S2 = HyperFrames principale · S3 = ibrido con adattatori.

| # | Criterio (testo del master) | S1 | S2 | S3 |
|---|---|---|---|---|
| 1 | Qualità visiva | + PIL: buona resa tipografica, hinting limitato | ++ resa browser/antialias reale | ++ nativo per l'ordinario, browser dove serve |
| 2 | Espressività | − ritardi e trasformate, non keyframe reali | ++ GSAP/CSS/Lottie/Three.js | ++ delegata per eccezione |
| 3 | Precisione frame | ++ stesso codice, 25 fps esatti | + seek deterministico, ma **25 fps da verificare** (CLI documenta 24/30/60; razionale accettato nell'API) | + con verifica per elemento |
| 4 | Equivalenza preview/finale | ++ | + due mondi (browser ↔ FFmpeg) da certificare | + misurabile con tolleranze v2.0 `05` §4 |
| 5 | Tempi/risorse su Intel | ++ secondi per 625 frame | − Chrome headless, ~256 MB per worker, più processi | + solo gli elementi delegati |
| 6 | Dipendenze e licenze | ++ nessuna nuova | − Node ≥ 22.19, Chromium, FFmpeg; licenza Apache-2.0 ok, **ma stack nuovo** | + facoltative, spente per default |
| 7 | Funzionamento locale | ++ | + locale sì, **ma prima esecuzione richiede download Chromium e font CDN** | + offline garantito dal nativo |
| 8 | Manutenibilità | ++ test esistenti | − dominio nuovo, API in movimento (0.10.52→0.10.55 in 9 ore) | + confini netti, interruttore |
| 9 | Costo | basso | alto (installazione, prove, aggiornamenti) | medio |
| 10 | Compatibilità JSON e progetti legacy | ++ | − richiede conversione del piano in HTML | ++ piano intatto, adattatore opzionale |
| 11 | Cache | ++ per elemento | + per composizione, non per elemento | + cache per elemento delegato |
| 12 | Regressioni | ++ | −− i tre Reel non riproducibili senza riscrittura | ++ nessuna reimportazione |

**Esito**: S3 resta la raccomandazione, **ma il criterio 10 è decisivo**: S2 non è compatibile
con i progetti legacy senza conversione, e il master vieta esplicitamente di sostituire ora il
motore stabile (B1, B13) e di introdurre Node/browser (B13). S2 non è «rimandata»: è
**subordinata ai gate** di `04`.

## 6. B3 — stili, geometria, precedenze, contrasto (riconciliato)

Proprietà da preservare e controllare (§B3, elenco integrale):
famiglia/font/peso · dimensione in unità coerenti con 1080×1920 · colore HEX · opacità ·
interlinea · tracking · allineamento · larghezza massima · a capo · X/Y · ancoraggio ·
rotazione · ordine dei livelli · ombra · contorno · sfondo/riquadro · gradiente/velo ·
contrasto · safe area.

Regole vincolanti:
1. **Font e colori realmente applicati ai pixel**, non soltanto dichiarati → prova di lettura
   del pixel sul render, non sul JSON.
2. Precedenza **manuale > esplicito JSON > preset/ruolo > default**, *per campo e per presenza*:
   `0`, `false`, `""` sono valori, non assenze.
3. Ambiti distinti: progetto / scena / elemento; origine distinta: preset / manuale.
4. **Contrasto misurabile senza correzione**: se la correzione automatica è negata, nessun velo,
   gradiente, spostamento o cambio colore imposto. Il valore insufficiente si **segnala**.
5. **Non reinterpretare layout approvati**: nessuna normalizzazione silenziosa.

Aggiunta v2.1: la `provenienza` per campo (v2.0 `02` §3.1) diventa il modo con cui la GUI
risponde «perché questo valore?», senza ricalcolare le precedenze in tre punti diversi.

## 7. B4 — Motion Typography (riconciliato)

Vocabolario **comune** (nativo e HyperFrames usano gli stessi nomi, v2.0 `05` §5, da estendere):

| Famiglia | Voci richieste dal master | Realizzabile nativo | Richiede motore esterno |
|---|---|---|---|
| Ingresso/uscita | fade, reveal, maschera, scrittura progressiva | sì (alpha per frame) | — |
| Granularità | per elemento, riga, parola, carattere | parola/carattere: costoso ma possibile | più naturale su motore browser |
| Trasformazioni | zoom controllato, scorrimento orizzontale/verticale, tracking animato | sì entro limiti | — |
| Multilayer | animazioni multilayer coordinate | parziale | sì per composizioni complesse |
| Tempo | easing, keyframe | keyframe lineari/curve dichiarate | ++ curve arbitrarie |
| Voce | sincronizzazione con voce **quando presente** | cue esistenti | — |

Vincoli: nessun preset che «immagazzina un nome senza eseguire un effetto»; animazioni sobrie
coerenti con l'identità; nessuna trascrizione pretesa o generata.

## 8. D9 — selezione per Reel e Mixer (riconciliato)

Il Mixer deve permettere: scelta della firma **approvata** · lettura di **ID/versione/hash** ·
stato `attiva | spenta | non specificata` · **origine** (progetto o eredità) · posizione
`intro | outro | secondo N` · volume · fade · ducking · **ascolto isolato** del file effettivo
e della composizione · indipendenza dalla voce narrativa (muta o assente).

Controlli obbligatori prima del render:
* compatibilità **durata e coda**;
* nessun taglio della firma per effetto di un fade finale o di outro insufficiente;
* in caso di conflitto: **segnalazione + proposta di intervento esplicito**, mai modifica
  silenziosa della durata;
* collegamento con la timeline; ogni modifica effettiva crea **una** revisione coerente,
  invalida mix/render pertinenti e **conserva i master precedenti**.

## 9. D10 — risoluzione reale per ID (riconciliato e decisivo)

Il master corregge la proposta storica: per un **ID esplicitamente scelto ma assente o
corrotto** non si ricade sull'istituzionale, si **blocca**. Specifica:

```
risolvi(decisione):
  spenta            → nessun asset
  attiva            → (id, versione) → libreria → sha256 verificato → file
                      assente/archiviato  → BLOCCO «firma scelta non disponibile» + 3 rimedi
                      hash diverso        → BLOCCO «asset alterato»
  non specificata   → snapshot del progetto; se assente, default valido alla creazione (D6)
```

Il **resolver unico** serve: preflight, director, mixer/ascolto, piano, preview, produzione,
manifest, QC. Moduli da verificare: `agents/firma.py` (r.231 decisione, r.272 trasporto `firma_id`,
r.348 posizione), `signature_library.py`, `sonic_signature.py` (r.204 `approva_variante`),
provider TTS, API, UI.

Protezione: `istituzionale` non eliminabile/sovrascrivibile/rigenerabile/duplicabile/promuovibile
nel flusso ordinario; hash `d7d6ebae…52b2` verificato prima e dopo ogni operazione; il rendering
non genera mai una firma.

## 10. Cosa cambia, in sintesi, per i quattro moduli

| Modulo | Cosa si aggiunge rispetto alla v2.0 |
|---|---|
| A | mappa aree/codici corretta; A3 = provider/etichetta (non reimport); compatibilità su 15.8.1 |
| B | matrice B1 ufficiale; B3 e B4 completi; B5 Catalogo Outro coordinato con la firma; B13 = nessun Node/browser |
| C | nessuna correzione di sostanza; §C5 e C8 confermati; target audio §9 distinto dall'evidenza §8 |
| D | D9 e D10 completi: blocco esplicito su ID assente (non ricaduta), resolver unico, nessuna promozione |
