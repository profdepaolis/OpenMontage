# COLLAUDO REALE SU macOS — esito

Questo documento registra i tre comandi eseguiti **sul Mac dell'utente** (non simulati),
con le loro uscite, le impronte degli strumenti usati e i file prodotti.
Data: 14/12/2026. Macchina: macOS 15.8.1 · x86_64 · bash 3.2.57 · Python 3.12.10 ·
ffmpeg/ffprobe 8.0.1-tessus.

## 1. Installazione (comando 2)

```
1/12 Installazione          PASS  ~/Documents/Kora Studio Light
1b/12 Ambiente              PASS macOS 15.8.1 · WARN bash 3.2.57 (previsto)
                            PASS distacco: setsid assente → nohup + disown
                            PASS Python 3.12.10 · PASS ffprobe 8.0.1 · PASS ffmpeg 8.0.1
2/12 Versione installata    PASS 3.7.1
5/12 Backup verificato      PASS KORA_backup_3.7.2_20261214-203252
6/12 Pacchetto              · uso il pacchetto già presente: ~/Downloads/…installer.zip
7/12 Integrità              PASS SHA-256 969af76a… · PASS commit 11e7cfa8…
8/12 Sostituzione           PASS
9/12 Dipendenze             PASS
10/12 Conservazione         PASS Vault 55 · PASS Progetti 3 · PASS Firma 2 file
                            PASS Voice ID e parametri della firma intatti · PASS identità sonora
11/12 Avvio staccato        PASS (pid 6378) · risposta in 4 s
12/12 Verifiche finali      PASS backend 200 · PASS pannello 200 · PASS endpoint · PASS ffprobe

RIEPILOGO  PASS 27 · FAIL 0 · WARN 4      (exit 2)
```

I 4 avvisi: bash 3.2 (previsto), `/api/health` senza campo `version`, `.env` assente e
chiave Cartesia assente (su questa installazione la firma si riusa, non si rigenera:
nessuna spesa possibile).

Installer usato: **`KORA_Studio_Light_3.7.2_installer.zip`**
SHA-256 `969af76ae36a5b51610d15c0b39e92e6c46e1e9db6f2bdec6b9c11026de4628b` — **non modificato**.

## 2. Diagnosi della firma sonora (comando 3)

```
Firma: /Users/rapace/Documents/Kora Studio Light/kora_data/brand/sonic_signature/kora_sonic_signature.mp3
SHA-256: 34c628fa2023dd4b6a3c5057d781b7fbe26a64963bb44c4094faa0fd4ed3ff65
Approvato: sì · durata 2.717 s
```

Dal report (`DIAGNOSI_FIRMA_SONORA.md`):

| Voce | Valore |
|---|---|
| Testo dell'asset | `KORA. <break time="0.6s"/> The Art of Being.` |
| Voice ID dell'asset | `c8403b5c-6465-4396-9065-a440d376528a` |
| Voice ID risolto oggi | `c8403b5c-6465-4396-9065-a440d376528a` — **lo stesso** |
| Profilo · modello · velocità | brando · sonic-3 · 0.95 |
| Configurazione attuale | abilitata, profilo brando, posizione outro, volume 0.9, ducking sì |
| Coerenza parametri ↔ asset | non determinabile **dallo strumento** (impronta non ricalcolabile in quel contesto) |
| Sovrapposizione con voiceover | **rischio basso** — l'ultima scena non ha voce |
| Chiamate API · modifiche a `kora_data` | 0 · 0 |

## 3. Collaudo del Teaser originale (comando 4)

```
PASS  JSON di riferimento · KORA_Teaser_01_Il_Vento_v2_FINAL_25s.json
PASS  7 scene · 25 secondi · outro 5 secondi
PASS  Firma sonora attiva nel JSON · voiceover disabilitato
PASS  Materiali originali · master_01_vela.mp4, master_02_mare.mp4, VELA 6.jpeg, VELA 10.jpeg, logo_kora.png
PASS  Firma sonora · ripresa dall'installazione: kora_sonic_signature.mp3 (2.717 s) · originali non toccati
PASS  Versione applicazione 3.7.2 · Import 7 scene · Preflight 9 controlli, 0 bloccanti
PASS  Render · 264.0 s · prj_412d1272d9_reel.mp4
PASS  QC di piano · 13 controlli
PASS  Firma sonora nel video · montata=True · a 20.2 s · durata 2.717 s · riuso=True
                                · chiamate API=0 · motivo: asset approvato riusato
PASS  QA sul video esportato · 11/13 · pronto=True
WARN  Leggibilità testi · peggiore 4.34:1 (soglia 4.5:1) su «Qualcosa sta cambiando.» (4% delle lettere)
WARN  Firma sonora · nessuna impronta registrata dal QA: non può dire *quale* file è stato montato

PASS: 15 PASS · 0 FAIL      (exit 0)
```

QA completo sul file (13 controlli): integrità h264 16,26 MB · 1080×1920 · 25 fps ·
durata 25,0 s (+0,00 s) · audio aac · safe area testi · testi non duplicati · payoff una volta ·
logo originale con impronta `50053c1d5019…` come approvata · firma montata · collocazione 20,2 s ·
−14,29 LUFS con true peak −1,41 dBTP.

## 4. File prodotti

| Cosa | Percorso |
|---|---|
| Video del collaudo | `~/Desktop/KORA_COLLAUDO_TEASER/kora_data/exports/prj_412d1272d9/prj_412d1272d9_reel.mp4` |
| Manifest completo del render (QA, firma, QC, testi) | `~/Desktop/KORA_COLLAUDO_TEASER/kora_data/exports/prj_412d1272d9/manifest.json` |
| Esito del collaudo | `~/Desktop/KORA_COLLAUDO_TEASER/esito_collaudo_teaser_originale.json` |
| QA del file | `~/Desktop/KORA_COLLAUDO_TEASER/qa_finale_file.json` |
| Diagnosi firma + copia ascoltabile | `~/Desktop/KORA_DIAGNOSI_FIRMA_20261214-2045/` |
| Log dell'installazione | `~/Documents/Kora Studio Light/kora_data/logs/aggiornamento_20261214-203252.log` |
| Backup per il rollback | `~/KORA_backup_3.7.2_20261214-203252/MANIFEST.txt` |

## 5. Aggiornamento della matrice

| Capitolo | Prima | Ora | Prova |
|---|---|---|---|
| 5 · Firma sonora | FAIL | **PASS** | asset approvato, Voice ID identico, montata a 20,2 s, riuso, 0 chiamate API |
| 13 · Teaser originale | BLOCKED | **PASS** | 15 PASS · 0 FAIL con JSON originale e materiali originali |
| 14 · Installazione macOS | PARTIAL | **PASS** (con 4 avvisi dichiarati) | 27 PASS · 0 FAIL su macOS 15.8.1 |

Il passaggio a PASS è **solo** per questi tre capitoli; gli altri restano come dichiarato
nei documenti originali.

## 6. Cosa resta aperto — dichiarato, non nascosto

1. **Pronuncia**: la firma è un MP3 esterno già approvato; la sua pronuncia («KORA. The Art
   of Being.») non è verificabile in modo automatico. Va ascoltata: è nel video a 20,2 s e
   nella copia esportata dalla diagnosi. Se la pronuncia non convince, si rigenera la firma
   (una chiamata Cartesia, richiede la chiave) oppure si carica un file nuovo.
2. **Contrasto del testo** «Qualcosa sta cambiando.» — 4,34:1 contro la soglia 4,5:1, con il
   4% delle lettere sotto soglia: è un avviso, non un blocco, e si corregge nello stile del
   testo su quella scena.
3. **Il QA non registra l'impronta del file della firma montata**: può dire che la firma è
   montata e a che secondo, non *quale* file. La prova a livello di dati è nel manifest
   (`riuso: true`, percorso dell'asset approvato).
4. **Il video è prodotto dal motore 3.7.2**: non è un confronto con il 3.7.1.

## 7. Strumenti usati (impronte)

| File | SHA-256 |
|---|---|
| `aggiorna_kora_3.7.2.sh` | `7e501c8a91e41e646224f57410dbbdfc2e9e47275cf85ee8d18736a40d3f9f0e` |
| `diagnosi_firma_sonora.py` | `3425ead49ddbd7494510b97c775d92af450b00a3959f3ed4407531d03a4a7856` |
| `tools/collaudo_teaser_originale.py` | `064c98885120c3a8ac86ba3ca0ff27675b321da5943a82f75dc06373b504c7c7` |
| JSON di riferimento `KORA_Teaser_01_Il_Vento_v2_FINAL_25s.json` | `98e583ba6ccd6cc540b4d105029774554676257ffc9b4dad37df30b5c7a3e01a` |
| Installer (non modificato) | `969af76ae36a5b51610d15c0b39e92e6c46e1e9db6f2bdec6b9c11026de4628b` |

## 8. Come sono stati resi possibili questi esiti

Tre difetti degli strumenti, trovati **eseguendoli** e non leggendoli:

1. `setsid` assente su macOS → `avvia_staccato()` con `nohup` + `disown` + verifica;
2. `$ZIP_NOME…` — bash 3.2 inghiottiva il carattere UTF-8 nel nome della variabile
   («unbound variable» su una variabile esistente) → `${ZIP_NOME} ...`, scansione automatica
   su tutti i file consegnati;
3. la firma approvata veniva caricata in `brand/` invece di `brand/sonic_signature/`: il
   motore non la trovava e tentava Cartesia → corretta la cartella, verificato che ora
   riusa l'asset con 0 chiamate.
