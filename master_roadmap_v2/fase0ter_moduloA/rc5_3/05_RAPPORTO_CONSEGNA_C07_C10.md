# RAPPORTO delle correzioni e delle consegne — mandato C07–C10 (2026-12-27)

- **protocollo**: kora-rapporto-consegna/1
- **commit di build**: `6aa711c` (C01–C06) · deposito Drive `105d2ff` · pacchetto
  Consolidato ricostruito SHA-256 `9dada5ed…` (vedi `LINK_DRIVE_CONSOLIDATO.md`)

## Cosa è stato consegnato e cosa è provato

| Voce | Stato | Prova |
|---|---|---|
| C01 duplicazione nativa (creativi reali, byte per byte, `preview/` creativo) | implementato + test 6/6 Linux | `tests/kora_studio/test_c01_mandato_correttivo.py` |
| C02 rollback exit 2 solo se avvisi attesi/informativi | implementato (macrofase 5) | strumenti in `tools/collaudo_3753/` |
| C03 sonde di rete `sandbox-exec` (macOS) | implementato, NOT_TESTED fuori macOS | `rete_chiusa_3753.py` |
| C04 ogni macrofase mai raggiunta = NOT_TESTED + `processo.json` | implementato | `collaudo_mac_intel_rc52.sh` |
| C05 nomi variabili ZIP coerenti | implementato + docs | script/documenti del collaudo |
| C06 `media_tools.py` env-aware (`KORA_FFMPEG`/`KORA_FFPROBE`) | implementato | `kora_studio/media_tools.py` |
| **C07** collaudo end-to-end con duplicato di `prj_0614530f2c` | **NON eseguito su Mac Intel in questa sessione** — è ciò che esegue il collaudo definitivo; qui esiste solo la fixture Linux e la suite | vedi limitazioni |
| C08 launcher deterministico | **consegnato**: `KORA_Collaudo_3753.command` + `tools/collaudo_3753/collaudo_definitivo_3753.sh` (BACKUP-INTERNO, 11 macrofasi, PID/log/exit code reali, nessuna cancellazione) | sintassi bash OK; su Linux rifiuta fail-closed (exit 3 senza volume, exit 1 su non-macOS) |
| C09 regressioni | **dimostrato zero regressioni** con ambiente omogeneo; 99 FAIL/8 ERR della consegna precedente = artefatto di ambiente | `04_CONFRONTO_REGRESSIONI_C09_3.7.5.3.md` |
| C10 pacchetto completo | **questa consegna**: app completa, installer, launcher, collaudo deterministico, rollback isolato, manifest+SHA256SUMS, fixture+test, `reel_spec.py` (specifica JSON Reel), documenti rc53_01..06, questo rapporto | pacchetto Consolidato ricostruito e depositato |

## Contenuto del pacchetto (C10)

- `app/` — codice completo 3.7.5.3 (motore a `6aa711c`), frontend compilato, `tests/kora_studio`, strumenti.
- `aggiorna_kora_3.7.5.3.sh` — installer/verificatore (verifica · applica · migra · rollback · collaudo).
- `KORA_Collaudo_3753.command` — double click per il PO: unico comando, BACKUP-INTERNO.
- `collaudo/` — `collaudo_definitivo_3753.sh` (C08) + `collaudo_mac_intel_rc52.sh` (flusso 7 macrofasi) + strumenti di evidenza.
- `launcher/KORA Studio.command` — avvio/arresto/stato/backup.
- `documenti/rc53_01..06_*.md` — consolidamento, matrice, unico comando, confronto C09, consegna, comando definitivo.
- `SHA256SUMS`, `MANIFEST_SHA256.md` — impronte complete; companion `.sha256` esterno sul Drive.
- Specifica JSON Reel: `app/kora_studio/reel_spec.py` + documento rc53-like di specifica (`rc52_25` / `rc53_*`).

## Come eseguire il collaudo (sintesi)

1. Mac Intel, montare BACKUP-INTERNO, scaricare ZIP + companion `.sha256`.
2. `shasum -a 256 -c …zip.sha256` → se fallisce non estrarre.
3. Doppio click su `KORA_Collaudo_3753.command` (o un unico comando shell, vedi
   `documenti/rc53_06_COMANDO_UNICO_DEFINITIVO_C08_3.7.5.3.md`).
4. A fine corsa il Reel del duplicato si **apre**: lo guarda/ascolta il PO e dichiara
   l'accettazione audiovisiva. Nessun PASS audiovisivo è dichiarato dal pacchetto.

## Limitazioni residue (dichiarate, non nascoste)

1. **C07 reale NON eseguito**: nessun render end-to-end di `prj_0614530f2c` è stato
   prodotto in questa sessione (Linux, niente progetto reale, niente Mac Intel). La suite
   Linux dimostra la duplicazione solo con fixture; il collaudo reale resta obbligatorio
   ed è integralmente delegato al comando definitivo sul Mac Intel.
2. **BACKUP-INTERNO non è un backup fisicamente indipendente** dalla baseline.
3. I **7 FAIL** della suite Linux sono identici nelle due build (5 ambiente: ffprobe/ffmpeg/provider
   locale assente; 2 difetti pre-esistenti tipografia scrim 3.7.4.1). Nessuna asserzione
   modificata.
4. Gli **8 ERROR** del report precedente erano artefatti dell'ambiente (Media Vault seed
   fallito per ffmpeg finto): con ffmpeg/PyAV reali sono 0.
5. **Exit code 0 ≠ accettazione**: accettazione = collaudo Mac Intel superato + dichiarazione
   audiovisiva del PO su questo Reel.
6. La validità degli esportati `.sha256` esterni va riverificata ad ogni download dal Drive.
7. Il pacchetto **non è promovibile in produzione** senza collaudo superato e ordine
   scritto del PO. La firma istituzionale resta `d7d6ebae…52b2`, mai toccata.
