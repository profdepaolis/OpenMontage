# 00 — RAPPORTO UNICO CONCLUSIVO v2.1

**KORA STUDIO — Mandato di riconciliazione progettuale v2.1**
**Fase**: sola analisi, ricerca documentale, progettazione preventiva · **Data**: 20 dicembre 2026
**Baseline**: `v3.7.5.2-mac-intel-baseline` → `c84ee02` · **Ambiente collaudato**: macOS **15.8.1**, Intel x86_64
**Nessuna modifica a codice, dati, tag, firma. Nessuna installazione. Nessuna sintesi.**

---

## 1. Le otto consegne richieste

| # | Consegna richiesta dal mandato | Documento |
|---|---|---|
| 1 | Progetto tecnico riconciliato v2.1 | `01_PROGETTO_TECNICO_RICONCILIATO_v2.1.md` |
| 2 | Matrice completa di tracciabilità | `02_MATRICE_TRACCIABILITA_v2.1.md` |
| 3 | Registro Q1–Q8 con decisioni approvate | `03_REGISTRO_DECISIONI_Q1_Q8_v2.1.md` |
| 4 | Verifica documentale HyperFrames e stato dei gate G1–G6 (+G7, G8) | `04_HYPERFRAMES_VERIFICA_E_GATES_v2.1.md` |
| 5 | Piano definitivo delle dipendenze e delle fasi | `05_PIANO_DIPENDENZE_E_FASI_v2.1.md` |
| 6 | Matrice dei collaudi e criteri di accettazione | `06_MATRICE_COLLAUDI_E_ACCETTAZIONE_v2.1.md` |
| 7 | Manifest SHA-256 aggiornato | `MANIFEST_SHA256_v2.1.md` |
| 8 | Rapporto unico conclusivo per ChatGPT | questo documento |

I documenti v2.0 restano **conservati e validi** per le parti non riconciliate (architettura
dettagliata, wireframe, contratti, anomalie): la v2.1 li integra e ne corregge sette punti.

## 2. Riconciliazione documentale: eseguita integralmente

Il documento master è stato **scaricato in byte grezzi** (`text/markdown`, 48 641 byte) e letto
per **intero**: 349 righe, §1–§13, **incluse** la matrice B1, le sezioni B3–B4 e la coda D9–D10
che il lettore precedente ometteva. **Nessun requisito è più ignoto.** Q8 è chiusa.

## 3. Sette correzioni alla v2.0 (dichiarate, non silenziose)

| # | Correzione | Fonte |
|---|---|---|
| C1 | **macOS 15.8.1** su Intel x86_64 (non 10.15); Python 3.12.10, FFmpeg 8.0.1-tessus | master §2.1; `COMPATIBILITA_MACOS.md:10`; `ESITO_COLLAUDO_REALE.md:5` |
| C2 | Modulo A: **A1–A5 sono aree**, `A.1–A.8` e `B.1` sono **codici del registro anomalie** | master §3 → mappa in `v2.1/01` §4 |
| C3 | Matrice B1 sui **12 criteri ufficiali** | master §4 B1 → `v2.1/01` §5 |
| C4 | B3, B4, D9, D10 ora **completi** | master §4, §6 → `v2.1/01` §6–§9 |
| C5 | Target audio **−14 LUFS / ≤ −1 dBTP** distinto dall'evidenza del Teaser 02 (−14,5 / −1,4) | master §8 vs §9 |
| C6 | «962/962 file di **codice** identici + 16 file propri del pacchetto» | master §2.1 |
| C7 | HyperFrames: da «non verificabile» a **verificato documentalmente** | `v2.1/04` |

## 4. Le otto decisioni, in una riga ciascuna

Q1 preset nativi con nome proprio, «HyperFrames» solo al motore esterno · Q2 verifica fatta, senza
installare · Q3 vietata la sostituzione dell'istituzionale, nuove firme indipendenti e versionate ·
Q4 transizioni visibili ma **disabilitate** con «Non ancora disponibile» · Q5 time-stretch solo su
conferma · Q6 snapshot **alla creazione** del Reel · Q7 avviso solo in progetti aperti e libreria ·
Q8 riconciliazione integrale, eseguita.

## 5. HyperFrames: che cosa è stato verificato

* Repository **`heygen-com/hyperframes`**, TypeScript, licenza **Apache-2.0**, creato il 10/3/2026,
  110 620 stelle, 287 issue aperte, ultimo push **oggi**.
* Pacchetto CLI **`hyperframes` 0.10.55**, pubblicato oggi 00:54Z; **tre versioni in nove ore**
   (0.10.52 → 0.10.54 → 0.10.55): l'API non è stabile.
* Requisiti: **Node ≥ 22.19.0**, FFmpeg, Chromium headless scaricato da Puppeteer.
* Rendering: seek per frame in Chrome headless, cattura CDP, encode FFmpeg, `-bf 0`, BT.709,
  deterministico per progetto, più worker (~256 MB ciascuno).
* **Telemetria attiva**: il frontend Studio invia analitiche anonime a `us.i.posthog.com` con
  chiave incorporata, disattivabili solo con un flag: **da neutralizzare** in ogni integrazione.
* **Tre scoperte che contano per KORA**:
  1. il motore produce **composizioni video**, non layer con canale alpha → il contratto
     dell'adattatore va emendato (§4.1 di `v2.1/04`): `disegna()` può restituire una **sequenza
     di frame**, non solo PNG;
  2. **25 fps non è documentato** (CLI: 24/30/60; i percorsi distribuiti validano su un elenco
     fisso) → gate G2 aperto;
  3. **nessuna attestazione su macOS Intel x64**, e il primo avvio richiede rete → gate G1/G7.

### Stato dei gate

| G1 installabilità offline Intel | G2 25 fps + determinismo | G3 equivalenza anteprima | G4 compositing nel master | G5 progetto senza HyperFrames | G6 prestazioni | G7 nessun traffico | G8 licenze blocchi/font |
|---|---|---|---|---|---|---|---|
| NON SUPERATO | NON SUPERATO | NON VERIFICABILE ORA | **NON SUPERATO (rischio alpha)** | SUPERATO PER PROGETTO | NON MISURABILE | NON SUPERATO | DA VERIFICARE |

**Conclusione**: S3 (ibrido, **nativo per default**) confermato come orientamento; HyperFrames
**non adottabile ora**; nessun gate decisivo superato; B13 vieta comunque Node/browser in questa
fase; l'editor tipografico nativo **non è subordinato** al motore esterno.

## 6. Ciò che resta valido dall'audit (non ripetuto)

Non ho ripetuto l'audit: le risultanze di `01_AUDIT_CODICE_E_FUNZIONI.md` restano, con tre
puntualizzazioni:

1. **Due percorsi di disegno del testo** nello stesso modulo (`composizione.py:70` vs `:115/:193`)
   — confermato e ora tracciato in B8 con il test B-T6.
2. **`firma.py:272` trasporta `firma_id` ma monta l'istituzionale** — confermato; il master D10
   impone **blocco esplicito**, non ricaduta.
3. **`approva_variante` (r.204) promuove la variante ad asset ufficiale** — confermato; con Q3
   diventa incompatibile col flusso ordinario e va affiancato, non modificato ora.

Aggiunta dall'audit v2.1: l'indicatore «motore intelligente — da collegare» **non corrisponde**
al codice — `ai_engine/adapters_cli.py` implementa gli adattatori OpenCode/Codex e cerca
`~/.opencode/bin`: è un'**etichetta da correggere** (area A3), non un motore assente.

## 7. Progetto in sintesi

* **Fase 0** (fondamenta, bloccante): impronta per nodo + manifest di export · resolver unico
  della firma · timeline unica come modello · schema `kora-composizione/2`.
* **Fase 1** Modulo A (aree A1–A5): diagnostica col codice nuovo, manifest corretto, health con
  interprete, pulsante firma in eredità, «non ancora disponibile» sulle transizioni.
* **Fase 2** Modulo B: editor (B2) → stili (B3) → motion nativo (B4) → template (B5) → timing
  (B7) → contratto (B8) → equivalenza (B9); Template Director opzionale (B6).
* **Fase 3** Modulo C: adattamento, inquadratura, trim, velocità, **transizioni reali**,
  scheda qualità, provenienza, timeline.
* **Fase 4** Modulo D: percorso, voci, bozze/costi, libreria, snapshot, archivio, duplicazione,
  Mixer, protezione.
* **Gate HyperFrames**: solo su autorizzazione separata, dopo G1–G8.

Nessun impegno temporale: complessità relative **M/A** per fase, dipendenze esplicite, milestone
verificabili (`v2.1/05`).

## 8. Dichiarazioni

1. **Nessun requisito omesso**: 53 voci tracciate (5 aree A + 9 codici registro + 14 B + 8 C +
   10 D + 7 trasversali), ognuna con specifica e criterio (`v2.1/02`).
2. **Nessun test eseguito**: le matrici sono progetti; lo stato 628/92/8/33 è il riferimento
   della baseline, non un esito di oggi.
3. **Nessuna misura ripetuta** delle sei clip e della loudness: servono `ffprobe` e i file, non
   disponibili in questa fase senza autorizzazione.
4. **HyperFrames**: nessuna installazione, nessun `npm install`, nessun import; consultazione in
   sola lettura di repository, registro e pacchetto pubblicato.
5. **Integrità**: firma `d7d6ebae…52b2`, baseline 3.7.5.2, tag, tre Reel, DB, revisioni, Vault e
   backup **non toccati**; nessuna credenziale cercata, letta o divulgata.
6. **Documenti precedenti conservati** nella cartella Drive, in una sottocartella separata.

## 9. Richiesta

1. Validazione tecnica di questo progetto da parte di ChatGPT, in particolare: emendamento del
   contratto dell'adattatore (§4.1 di `v2.1/04`), ordine Fase 0 → A → B → C → D, criteri di
   accettazione `v2.1/06` §3.
2. Decisione del PO sulle **tre verifiche tecniche residue** R1–R3 (`v2.1/03` §4), che richiedono
   il Mac e un'autorizzazione separata.
3. **Autorizzazione esplicita** prima di qualunque sviluppo, a partire dalla Fase 0.

**Mi fermo qui.** Nessun codice, nessuna installazione, nessun tag, nessuna sintesi, nessuna
modifica ai dati.
