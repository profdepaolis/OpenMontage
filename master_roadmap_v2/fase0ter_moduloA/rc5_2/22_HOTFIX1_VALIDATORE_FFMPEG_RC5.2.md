# RC5.2 · HOTFIX1 — Correzione definitiva del validatore FFmpeg/FFprobe

**Data:** 2026-12-26 · **Stato:** applicato al repository · **Ambito:** strumenti di
collaudo e distribuzione · **Motore applicativo P1–P8:** invariato (nessun file sotto
`kora_studio/` è stato modificato per questo hotfix)

## 1. Causa del blocco (dimostrata)

Rapporto del Product Owner `RAPPORTO_FASE0.txt` (copia del terminale del Mac Intel):

- macOS Intel x86_64 conforme · Python 3.12.10 conforme (`/usr/local/bin/python3.12`) ·
- FFmpeg e FFprobe `.venv` dell'installazione operativa
  (`~/Documents/Kora Studio Light/.venv/bin/{ffmpeg,ffprobe}`) → collegamenti simbolici
  verso `~/Library/Python/3.9/bin/{ffmpeg,ffprobe}` ·
- entrambi `Mach-O 64-bit executable x86_64` · entrambi riportano `8.0.1-tessus` ·
- SHA-256 dello ZIP verificato prima dell'estrazione · baseline operativa non toccata.

La riga 193 di `collaudo/collaudo_mac_intel_rc52.sh` (pacchetto RC5.2) confrontava la
versione **per stringa secca**:

```bash
if [ "$FFV" = "8.0.1" ] && [ "$FPV" = "8.0.1" ]; then
```

`8.0.1-tessus` ≠ `8.0.1` → falso FAIL in Fase 0. Nessun difetto dell'ambiente, nessun
problema di architettura: un difetto del validatore.

## 2. Correzioni applicate (solo strumenti di collaudo e distribuzione)

**Nuovo `tools/collaudo_3753/risolvi_binari_3753.sh`** (funzioni, Bash 3.2):

- `risolvi_collegamento` — risoluzione ricorsiva dei collegamenti simbolici
  (relativi e assoluti, annidati; oltre 40 livelli o destinazione mancante → errore);
- `e_macho_x86_64` — verifica **effettiva** dell'architettura con `file -b`
  (oppure `lipo -archs` su macOS se `file` manca);
- `verifica_binario` — un candidato supera il controllo solo se: esiste dopo la
  risoluzione, è eseguibile, è Mach-O x86_64, versione **base** `8.0.1`
  (`8.0.1` e `8.0.1-tessus` ammesse; `7.1-tessus`, `8.0.0`, `8.0.2`, `9.x` rifiutate);
- `seleziona_binario` — selezione prioritaria: prima
  `<installazione>/.venv/bin/{ffmpeg,ffprobe}`, poi il `PATH`, poi
  `~/.local/bin`, `/usr/local/bin`, `/opt/homebrew/bin`, infine **scansione completa
  del `PATH`** (deduplicata). Una build non conforme non prevale per posizione:
  la 7.1-tessus in `~/.local/bin` non può prevalere sull'8.0.1-tessus;
- `coppia_conforme` — la coppia passa solo con entrambe le versioni base identiche.

**`collaudo_mac_intel_rc52.sh`** — Fase 0 usa la selezione automatica; i FAIL
elencano ogni candidato esaminato con il motivo del rifiuto (`percorso → motivo`
per i binari trovati e respinti, `percorso (assente)` per i mancanti);
`KORA_COLLAUDO_PYTHON` (l'interprete risolto) viene esportato per le macrofasi.

**`collaudo_isolamento_3753.sh`** — i 20 `python3` nudi del file sono stati sostituiti
da `"$PY3"` (`KORA_COLLAUDO_PYTHON` se impostato dal comando unico, altrimenti
`python3` del `PATH` — nessuna invenzione di percorsi). Stesso difetto di classe
(interprete nudo non verificato) corretto nello stesso ambito.

**Distribuzione** — `costruisci_pacchetto_3753.sh` impacchetta e rende eseguibile
`risolvi_binari_3753.sh` accanto al comando unico e documenta l'hotfix nel
`LEGGIMI.txt`; `verifica_bash32_3753.py` (DISTRIBUITI) ora copre il nuovo strumento.

Nessun flag permissivo è stato introdotto; `--consenti-ffmpeg` resta una scelta
esplicita del Product Owner (WARN, non PASS implicito).

## 3. Test del validatore (fixture · NON Mac Intel)

`collaudo_tests/test_rc52_hotfix1_validatore.py` — 17 scenari, esecuzione **su
Linux con fixture** (binari finti + stub di `file`). **Nessun test su Mac Intel è
stato eseguito in questa sede.**

| # | scenario | atteso | esito |
|---|---|---|---|
| 1 | coppia 8.0.1-tessus x86_64 in `.venv` KORA, 7.1 nel PATH | PASS (seleziona `.venv`) | PASS |
| 2 | solo 7.1-tessus disponibile | FAIL | PASS |
| 3 | versioni base differenti (ffmpeg 8.0.1 vs ffprobe 8.0.2) | FAIL | PASS |
| 3b | stesso base, suffissi diversi (8.0.1 ↔ 8.0.1-tessus) | coppia conforme | PASS |
| 3c | manca un binario della coppia | FAIL | PASS |
| 4 | binario assente ovunque | FAIL | PASS |
| 5 | architettura Mach-O **arm64** | FAIL | PASS |
| 5b | binario ELF (non Mach-O) | FAIL | PASS |
| 5c | architettura non verificabile (niente `file`/`lipo`, Linux) | FAIL (fail-closed) | PASS |
| 6 | collegamento simbolico valido (2 livelli, rel+ass) | PASS | PASS |
| 7 | collegamento simbolico interrotto | FAIL | PASS |
| 8 | percorso con spazi («Kora Studio Light — …») | PASS | PASS |
| 9 | PATH con 7.1 prima di 8.0.1 | seleziona 8.0.1 | PASS |
| 10 | 7.1 in `~/.local/bin`, 8.0.1 altrove | seleziona 8.0.1 | PASS |
| 11 | `base_versione` (8.0.1-tessus→8.0.1, 7.1-tessus→7.1, 8.0.1→8.0.1) | unità | PASS |
| 12 | `coppia_conforme` (mismatch → 2; mancante → 1; conforme → 0) | unità | PASS |

**Esito: 17/17 scenari fixture superati.** Bash 3.2: 58 script, nessuna violazione.
`bash -n` pulito su tutti gli script modificati.

Non eseguiti (per definizione): qualunque test su Mac Intel, inclusa la Fase 0 reale
con i binari 8.0.1-tessus del PO — sarà il collaudo completo a provarli.

## 4. Cosa NON cambia

- Il motore applicativo (P1–P8) e `app/` del pacchetto sono byte-identici al pacchetto
  RC5.2 precedente (confronto SHA-256, vedi nota di consegna).
- Nessuna modifica a rendering, QC, firma, export, manifest: il blocco era solo nel
  validatore. Non si riapre la diagnosi del renderer; moduli B/C/D non avviati.
- Nessuna installazione sulla baseline operativa; l'operativo resta 3.7.5.2 porta 8020.
- Firma istituzionale `d7d6ebae…52b2` non toccata.
- La promozione in produzione resta esclusa finché non esisteranno: collaudo Mac Intel
  superato + approvazione audiovisiva scritta del PO sul Reel duplicato.

## 5. Pacchetto

`KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2_HOTFIX1.zip` — nome che distingue
l'hotfix della **procedura di collaudo**; la release resta **3.7.5.3** (nessuna nuova
evoluzione del motore). Gli SHA/dimensione/link sono nella nota di consegna
(`consegna_3.7.5.3/LINK_DRIVE_RC5_2.md`) e nel messaggio di consegna.
