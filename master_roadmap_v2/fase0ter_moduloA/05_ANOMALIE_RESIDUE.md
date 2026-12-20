# 05 — ANOMALIE RESIDUE E LIMITI DICHIARATI

Registro onesto di ciò che **non** è chiuso in questa release candidata. Nessuna voce è
presentata come risolta.

---

## 1. Anomalie chiuse in questa consegna

| # | Anomalia (3.7.5.2) | Stato | Prova |
|---|---|---|---|
| R1 | consumatori che risolvevano la firma per conto proprio | **chiusa** | `test_fase0ter_v11` |
| R1b | `try/except` muto nel Mixer | **chiusa** | `test_il_mixer_dichiara_un_resolver_rotto_invece_di_tacere` |
| R1c | doppia verifica dell'hash (Director + render) | **chiusa** | `test_i_consumatori_non_chiamano_la_verifica_di_integrita_per_conto_proprio` |
| R2 | bundle `frontend/out` non ricompilato | **chiusa** | `test_moduloA_v22::test_il_bundle_e_ricompilato_con_le_correzioni` |
| R3 | strumento Teaser usava `carica_esterno` sull'ufficiale | **chiusa** | `test_fase0ter_v13` |
| A.1–A.8 | vedi `02_RAPPORTO_MODULO_A.md` | **chiuse** | `test_moduloA_v21`, `test_moduloA_v22` |
| M1–M2 | revisioni da salvataggi senza modifiche, feedback assente | **chiuse** | `test_moduloA_v20` |

---

## 2. Anomalie aperte (dichiarate)

### R4 — `stile.posizione` non proiettata in `geometria.x/y`

**Che cosa**: `core/elemento_testo.normalizza()` legge `posizione` come blocco dichiarato e
lo conserva, ma non lo proietta nei campi `geometria.x` / `geometria.y` usati dal disegnatore
legacy. Un elemento canonico con `posizione: {x, y}` e senza `geometria` non ha, oggi, una
proiezione automatica.

**Perché non è chiusa qui**: richiede una decisione di prodotto sul significato di
`posizione` (ancoraggio? centro? coordinate normalizzate?) che appartiene al Modulo B
(Typography Studio), non alla manutenzione. La Fase 0-ter si limita a **non inventare** una
proiezione.

**Mitigazione attuale**: il contratto dichiara `geometria` e `posizione` come campi distinti
e `provenienza` dice da dove viene ciascuno; il disegnatore legacy continua a leggere la
forma piatta che ha sempre letto. Nessun testo cambia posizione per effetto di questa release.

**Chi la chiude**: Modulo B, con una specifica di ancoraggio approvata.

### R6 — Collaudi dipendenti da `ffmpeg` non eseguibili nella sandbox

**Che cosa**: la sandbox di questa consegna non ha `ffmpeg`. I test che montano davvero un
video (anteprime, render, QC sul file) falliscono con
`RuntimeError: FFmpeg non disponibile nel sistema`.

**Perché**: ambiente, non regressione. Nel confronto per identità (`04`) questi test sono
**gli stessi** prima e dopo, con lo stesso messaggio: nessuno è peggiorato.

**Che cosa serve**: eseguire la stessa suite sulla copia isolata sul Mac (dove FFmpeg 8.0.1 è
presente) prima di autorizzare l'installazione.

### R7 — Assemblaggio del pacchetto non firmato con certificato Apple

**Che cosa**: il pacchetto è uno `.zip` con `SHA256SUMS` e `MANIFEST_SHA256.md`, non un
installer firmato/notarizzato.

**Perché**: la procedura del PO è «copia isolata + verifica manuale», e la firma Apple
richiede un certificato che non è in questo ambiente. Il pacchetto resta verificabile per
impronta, non per firma di codice.

### R8 — `preflight` continua a leggere il pianeta materiali, non la timeline canonica

**Che cosa**: il preflight verifica la presenza dei materiali sul progetto (asset, voiceover,
musica) e non usa `timeline.valida()`. La timeline canonica è calcolata nel render e
registrata nei contratti, ma il preflight non la consulta.

**Perché non è chiusa qui**: cambiare il preflight significa cambiare **che cosa blocca un
render**, cioè il comportamento dei tre Reel esistenti. Il mandato chiede che i contratti
siano **usati** nei percorsi operativi e che nulla cambi per i Reel esistenti: la timeline è
calcolata, validata e registrata in `contratti_core` (con `ok: false` se non valida), ma il
blocco del render resta quello del preflight. La fusione dei due verdetti è una decisione di
prodotto da prendere prima del Modulo C.

---

## 3. Dipendenze e ambiente

* **Nessuna dipendenza di prodotto aggiunta.** Le librerie installate nella sandbox di
  collaudo (`pillow`, `numpy`, `requests`, `python-multipart`) sono già elencate in
  `requirements.txt` / `requirements-dev.txt` e servono solo a far girare la suite.
* `pip install` è stato eseguito **solo** dentro `.venv` della sandbox, mai su un Mac.
* Node 22.22.3 e npm 10.9.8 sono dell'ambiente di collaudo: `npm ci` ha usato il
  `package-lock.json` già presente, senza aggiornare versioni.

## 4. Test esistenti modificati

Cinque test della 3.7.5.2 sono stati adattati (dettaglio in `01` §4). Nessun altro test è
stato toccato, nessun test è stato cancellato o marcato come `skip` per farlo passare.

## 5. Cose che questa release **non** fa

* non installa nulla e non tocca `kora_data`, l'asset della firma, `.env`, le chiavi;
* non migra il database (campi nuovi additivi e opzionali);
* non ripara i collaudi che richiedono servizi esterni o `ffmpeg`;
* non chiude R4, R6, R7, R8 (qui sopra, con il motivo);
* non avvia i Moduli B, C, D e non installa HyperFrames.
