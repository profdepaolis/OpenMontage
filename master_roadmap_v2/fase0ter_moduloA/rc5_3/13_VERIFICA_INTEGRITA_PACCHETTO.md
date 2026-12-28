# M01 — Verifica di integrità del pacchetto `KORA_Studio_3.7.5.3_macOS_Intel_Stable_Candidate` (2026-12-28)

- **protocollo**: kora-verifica-integrita/1
- **mandato**: M01 (2026-12-28), disposizione conclusiva §7
- **pacchetto**: `KORA_Studio_3.7.5.3_macOS_Intel_Stable_Candidate.zip`
- **commit definitivo dichiarato**: **`0973208`** — ramo `arena/36db4987-openmontage`
  (codice consolidato `efcde74`; i commit successivi sono solo documenti)
- **firma istituzionale**: `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2` — **non toccata**

## 1. Impronte e identità

| Voce | Valore |
|---|---|
| SHA-256 del pacchetto | `9771a4861e133c2bf9de4ab2f2abd039a5c8d34d01446aeb3b26d53e534ec70f` |
| byte | 4 599 726 |
| voci archivio | 1 298 |
| `.sha256` (companion) | verificato con `shasum -a 256 -c` → **OK** |
| `VERSIONE` (pacchetto) | `3.7.5.3` |
| `SHA256SUMS` (interno) | 1 185 righe, **tutti OK** su estratto pulito |
| `MANIFEST_SHA256.md` | 1 186 voci, **`ok:true`** (`verifica_pacchetto.py`, exit 0) |
| commit nel manifest | `0973208` (corrispondenza repository non applicabile fuori dal repo, dichiarata) |
| codice nel pacchetto | 1 086 file (`app/`) |
| documenti di consegna inclusi | `rc53_07`…`rc53_12` (`documenti/`) |

## 2. Procedura di verifica (tutte le prove, nessuna scorciatoia)

1. `shasum -a 256 -c …Stable_Candidate.zip.sha256` → **OK**
2. Estrazione in cartella pulita `/tmp/verifySC` → nessun overwrite
3. `shasum -a 256 -c SHA256SUMS` (interno, 1 185 file) → **tutti OK**
4. `MANIFEST_SHA256.md`: `verifica_pacchetto.py --zip …` → **exit 0**,
   JSON `ok:true` (manifest ok, somme ok, commit «NON_APPLICABILE» fuori dal
   repository come dichiarato)
5. `python3 collaudo/verifica_bash32_3753.py --cartella .` →
   **«Bash 3.2: 25 script, nessuna violazione»**
6. `grep` su `aggiorna_kora_3.7.5.3.sh`: righe 265/267/1149 conformi a Bash 3.2
   (`${arr[@]+…}`) — nessuna variabile non quotata
7. Import dal pacchetto (`PYTHONPATH=…/app python -c 'import kora_studio'`) →
   **3.7.5.3**
8. `KORA_Collaudo_3753.command` e `collaudo/collaudo_definitivo_3753.sh`
   presenti ed eseguibili (`-rwxr-xr-x`); `launcher/` presente
9. `app/docs/` contiene le fixture reali: `KORA_Teaser_01_Il_Vento_v2.json`,
   `KORA_Teaser_01_Il_Vento_v2_FOTO.json`, `esempio_reel_scuola_vela.json`
10. Firma istituzionale: nessuna copia dell'asset nel pacchetto (asset PO non
    distribuito per design); lo SHA-256 istituzionale resta
    `d7d6ebae…52b2` dove verificato dal codice (test `test_la_costante_della_firma_approvata_non_cambia` PASS)

## 3. Cosa NON è verificato in questa sessione (e dove lo sarà)

- macOS Intel reale (Mach-O tessus 8.0.1, `sandbox-exec`, Bash 3.2 reale):
  **compito del protocollo unico di accettazione** (documento 11, Parte A e C);
- rendering reale, firma nel mix, rollback, baseline: **documento 11**
  (verifiche V12–V21, C1–C12);
- accettazione audiovisiva: solo il Product Owner.

## 4. Esito

**Il pacchetto è integro e coerente con il commit dichiarato (`0973208`).**
Non è, e non diventa, una release con questo atto.
