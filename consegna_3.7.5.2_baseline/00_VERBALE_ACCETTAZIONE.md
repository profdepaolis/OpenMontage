# VERBALE DI ACCETTAZIONE — KORA Studio 3.7.5.2

**Baseline stabile Mac Intel** · data: 19 dicembre 2026
**Versione accettata**: 3.7.5.2 — correzione della firma sonora istituzionale
**Tag di codice**: `v3.7.5.2-mac-intel-baseline` → commit `c84ee02`
**Pacchetto collaudato**: `KORA_3.7.5.2_aggiornamento_macOS_Intel.zip`

---

## 1. Oggetto

Il Product Owner dichiara superato il collaudo funzionale della versione 3.7.5.2
sul Mac Intel reale e accetta la versione come **nuova baseline stabile**, in
sostituzione — non in cancellazione — della baseline 3.7.5.

Oggetto del collaudo era un solo difetto: la firma sonora istituzionale non
arrivava nel video finale. La correzione doveva ricondurre la decisione a una
sola fonte, senza rigenerare l'asset approvato e senza consumare sintesi.

## 2. Evidenze di accettazione

| # | Evidenza | Esito dichiarato dal Product Owner |
|---|---|---|
| 1 | Installazione sul Mac reale | **69 PASS · 0 FAIL · 7 WARN** |
| 2 | Collaudo dell'installazione | **35 PASS · 0 FAIL** |
| 3 | Firma sonora istituzionale originale | **preservata**, nessuna alterazione |
| 4 | Database durante l'aggiornamento | **identico byte per byte** |
| 5 | Media Vault e progetti | **conservati** |
| 6 | Sintesi Cartesia durante l'aggiornamento | **nessuna**, dichiarata |
| 7 | Attivazione della firma | eseguita **direttamente dal Mixer** |
| 8 | Ascolto separato della firma originale | **confermato dal Product Owner** |
| 9 | Firma nel video finale | **udibile**, indipendente dal voiceover |

L'evidenza 9 è quella che chiude il difetto oggetto della consegna: nelle
versioni precedenti la firma era presente come file ma non entrava nel mix.
L'evidenza 7 conferma che la correzione è raggiungibile dall'interfaccia, senza
modifiche manuali al database; l'evidenza 8 esclude che l'udibilità dipendesse
dal voiceover narrativo sovrapposto.

Le 7 segnalazioni di tipo WARN restano registrate, senza correzione, in
`05_REGISTRO_ANOMALIE_RESIDUE.md`.

## 3. Progetto di riferimento

| Campo | Valore |
|---|---|
| Titolo | KORA — Teaser 02 — Il mare si impara |
| ID | `prj_4775e0f274` |
| Revisione iniziale | 4 |
| Revisione 5 | Mixer, firma attiva |
| Revisione 6 | produzione completata e verificata in QC |
| Stato finale | video aggiornato |
| Esportazione precedente | conservata, non sovrascritta |

Progetto di riferimento distinto, **non toccato** da questo collaudo:
`prj_5a32d5e07a` — KORA — Teaser 01, revisione 100.

## 4. Verifica tecnica indipendente dell'MP4 prodotto

| Parametro | Valore |
|---|---|
| Risoluzione | 1080 × 1920 |
| Durata | 25,000 s |
| Fotogrammi | 625 |
| Frame rate | 25 fps |
| Codec | H.264 / AAC |
| Dimensione | 6 677 926 byte |
| Loudness integrata | −14,5 LUFS |
| True peak | −1,4 dBTP |
| SHA-256 | `f566f9c9d166e809ebbe79ed94dc67c0b4b99d8e36214954236974cfa6fd0597` |

Il valore di loudness è coerente con il target di consegna (−14 LUFS) e il true
peak resta sotto −1 dBTP: nessuna saturazione introdotta dal nuovo mix della
firma. La durata di 25,000 s coincide con quella dichiarata nella baseline 3.7.5,
quindi il montaggio non è cambiato — è cambiato solo ciò che si sente.

## 5. Decisione

1. La versione **3.7.5.2 è accettata** come baseline stabile Mac Intel.
2. Il codice accettato è fissato dal tag **`v3.7.5.2-mac-intel-baseline`**
   (commit `c84ee02`), verificato identico al pacchetto collaudato:
   vedi `01_COMMIT_STABILE.md`.
3. La baseline **3.7.5** e i relativi backup **restano conservati**: il tag
   `v3.7.5-mac-intel-baseline` (commit `32b5aa3`) non è stato spostato né
   cancellato.
4. Nessun nuovo installer viene prodotto: quello collaudato è sufficiente e
   resta l'unico riferimento.
5. Le anomalie residue sono **registrate e non corrette** in questa fase
   (`05_REGISTRO_ANOMALIE_RESIDUE.md`).
6. La firma istituzionale
   `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2`
   è protetta in modo permanente: non si rigenera, non si sovrascrive, non si
   modifica (`03_RIFERIMENTI_PACCHETTO.md`, §4).
7. La proposta per la versione 3.8.0 (KORA Sonic Signature Studio) è predisposta
   come progetto, **senza implementazione** (`07_PROPOSTA_3.8.0_SONIC_SIGNATURE_STUDIO.md`).

## 6. Deposito

Il presente verbale, l'identificazione del commit, il manifest della baseline,
i riferimenti al pacchetto, la procedura di ripristino, il registro delle
anomalie residue e il comando di consolidamento del backup sono depositati nel
Drive condiviso: vedi `LINK_DRIVE.md`.

---

*Verbale redatto il 19 dicembre 2026 sulla base delle evidenze fornite dal
Product Owner. Nessun dato di collaudo è stato ricostruito o stimato: dove un
valore non era disponibile, è indicato come tale.*
