# RIFERIMENTI AL PACCHETTO UFFICIALE GIÀ COLLAUDATO

**Baseline 3.7.5.2 · Mac Intel · 19 dicembre 2026**

---

## 1. Il pacchetto non cambia

Il pacchetto collaudato sul Mac reale è **lo stesso** depositato nel Drive e
conservato nel repository. Non è stato ricostruito, ricompilato né ripacchettato
dopo il collaudo: la correzione di allineamento descritta in
`01_COMMIT_STABILE.md` ha modificato il **repository**, non il pacchetto.

| Campo | Valore |
|---|---|
| Nome | `KORA_3.7.5.2_aggiornamento_macOS_Intel.zip` |
| Dimensione | 3 642 444 byte |
| File contenuti | 978 + il file `SHA256SUMS` |
| **SHA-256** | **`a7be0ea8f0fcb0175850fa0cd6026ad5d273692e9ecf3f29d572b5f719218d20`** |
| Elenco interno | `SHA256SUMS`, 978 voci, verificate 978/978 |
| Installer incluso | `aggiorna_kora_3.7.5.2.sh` — 65 377 byte |
| Installer, SHA-256 | `de78badc63d8c9363e9cf5f5b4f9ff3cfd9ec4b75d226603ee0c46204fb75e0d` |
| Verifica di integrità | `unzip -t` pulito |

Sul Drive condiviso:

| Documento | ID Drive |
|---|---|
| Pacchetto zip | `1REEMX-2tXQ9UDND4_nLBtz3PH16vvkg2` |
| Impronta `.zip.sha256` | `1LkbfaMrUHD05edVRzuUgT1WInSaf9svo` |
| Installer da solo | `1ZoAZ2oHPGOhCE4PzacUaB176JNJvrnXm` |

Link diretti nella forma `https://drive.google.com/file/d/<ID>/view`.

## 2. Documenti della consegna 3.7.5.2 (già depositati)

| Documento | ID Drive | A cosa serve |
|---|---|---|
| `00_LEGGIMI.md` | `1TkWA4lanRtD5aDPmWC_r76isd7LNrLQY` | sintesi della correzione |
| `01_RELAZIONE_TECNICA.md` | `12v3YU5SZY7ioEQQypDRDmC-VZxO4lhil` | come è stata ricondotta la decisione |
| `02_MATRICE_COLLAUDI.md` | `10K9M13-f4ncYDZBffzsycedNLT8WegpM` | 13 prove funzionali + 5 di protezione |
| `04_GUIDA_MAC_TEASER02.md` | `1_PLg7nl0vRKkl7IqUwAD8XGTmuxnofeD` | la sequenza seguita sul Mac |
| `05_INSTALLER_E_ROLLBACK.md` | `10cZ76GLe9K-4g34vFbpFzovltHQ34yk1` | installazione e ritorno indietro |
| `SPEC_JSON_3.7.5.2.md` | `14W-uQto76_JEiDqzXokGSPTCAnFUILTm` | formato della dichiarazione di firma |
| `MANIFEST_SHA256.md` | `1gBaWnc2o3CusGac49zqQa9aP0H7vh4OD` | impronte dei 18 file di consegna |
| `LINK_DRIVE.md` | `1UqkxUbNWPQ-7JcX9fP4Jw3lQkzyGX3JA` | indice dei depositi |
| Evidenza: collaudo firma (19 prove) | `1US49d5IcamKqd1JyFhn05h0bnZZ8fdX8` | JSON delle 19 prove |
| Evidenza: suite `tests/kora_studio` | `1YLbj2N5QeXTMcSQv4TvxnVkGdg38zQ14` | 628 passati · 92 falliti come prima · 0 nuovi |

Nota sul documento `MANIFEST_SHA256.md` già depositato: il comando di verifica
stampato al suo interno contiene un errore di battitura nella classe di
caratteri (`^[0-9a-f]64  ` invece di `^[0-9a-f]{64}  `), quindi **non trova
alcuna riga**. L'impronta dei file resta valida; il comando corretto è:

```bash
grep -E '^[0-9a-f]{64}  ' MANIFEST_SHA256.md | shasum -a 256 -c
```

L'errore è di sola documentazione ed è registrato in
`05_REGISTRO_ANOMALIE_RESIDUE.md` (A.8): corretto non nel pacchetto congelato,
ma qui.

## 3. Che cosa è stato verificato sul pacchetto

Già in fase di consegna, e non ripetuto ora:

| Prova | Esito |
|---|---|
| `unzip -t` sull'archivio | integro |
| `SHA256SUMS` interno | 978/978 conformi |
| `.zip.sha256` esterno | coincide |
| Collaudo firma eseguito **dall'interno dello zip scompattato** | 19 PASS · 0 FAIL |
| Suite `tests/kora_studio` | 628 P · 92 F · 33 S · 8 E — gli 8 errori identici alla baseline `788ce08` (mancanza di `ffprobe` nell'ambiente di collaudo), nessuna regressione |

Aggiunto in questa fase, come richiesto per il consolidamento:

| Prova | Esito |
|---|---|
| Confronto byte per byte pacchetto ↔ commit del tag | 962/962 identici · 1 esclusione dichiarata (`tsconfig.tsbuildinfo`) |

## 4. Protezione permanente della firma istituzionale

```
file   : la firma sonora approvata (asset ufficiale)
sha-256: d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2
```

Regole, valide oltre questa baseline:

1. **Non si rigenera.** Nessuna richiesta di sintesi può sovrascriverla.
2. **Non si sovrascrive.** Un'eventuale nuova firma è un **id nuovo**; l'asset
   approvato resta al suo posto.
3. **Non si modifica.** Nessun ritocco, ricampionamento o normalizzazione: il
   file è quello, con quell'impronta.
4. **Si può solo copiare.** Le librerie e i progetti la **citano**; non ne
   duplicano il contenuto.
5. **Si verifica sempre.** Installer e strumenti di collaudo ne confrontano
   l'impronta prima e dopo ogni operazione; se cambia, l'operazione si ferma.

Verifica in qualunque momento (dalla cartella dell'app):

```bash
shasum -a 256 kora_data/brand/sonic_signature/*.wav kora_data/brand/sonic_signature/*.mp3 assets/kora/audio/*.wav 2>/dev/null | grep d7d6ebae
```

Se il comando non stampa nulla, la firma approvata non è più dove dovrebbe
essere: fermarsi e ripristinare dal backup, senza rigenerarla.

## 5. Che cosa NON è in questa consegna

* nessun nuovo installer;
* nessuna modifica al pacchetto;
* nessuna migrazione dei progetti;
* nessuna chiamata alla sintesi vocale;
* nessuna correzione delle anomalie residue (registrate e basta);
* nessuna implementazione della 3.8.0 (solo proposta).
