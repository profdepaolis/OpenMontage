# LEGGIMI PRIMA — KORA Studio 3.7.2 (revisione post-audit)

**Data:** 19 novembre 2026 · **branch:** `arena/36db4987-openmontage`
**Commit di release:** `11e7cfa8d7c1ccead8bf0d21f28c1798c5104fe3` (SHA completo in `ALLINEAMENTO_RELEASE.md` e `RELEASE.json`)
**Pacchetto installer:** `KORA_Studio_Light_3.7.2_installer.zip` · SHA-256 `969af76ae36a5b51610d15c0b39e92e6c46e1e9db6f2bdec6b9c11026de4628b`

## In una riga

Questa consegna **non autorizza ancora l'installazione**: due requisiti del mandato
dipendono da materiali che sono solo sul tuo Mac (i cinque materiali del Teaser
originale e la firma sonora approvata). Tutto il resto è stato corretto, misurato e
collaudato.

## Cosa è cambiato rispetto alla consegna precedente

| Prima | Ora |
|---|---|
| matrice con 14 capitoli inventati | **matrice sui 14 capitoli del mandato** → `01_REPORT_TECNICI/MATRICE_CONFORMITA_14_CAPITOLI_ORIGINALI.md` |
| colore scelto solo fra due valori di marca | **modalità manuale HEX**, persistente, usata nel render, 10 test |
| JSON del teaser con materiali diversi | JSON di riferimento ripristinato come **test di accettazione** + script `collaudo_teaser_originale.py` |
| firma sonora spenta e QA che dava PASS | requisito riportato a **FAIL/BLOCKED**, video **provvisorio** |
| suite con fallimento non spiegato e log perso | **causa accertata** (corsa con un thread), corretta, e **log della suite con ffprobe reale** allegato: 606 passed, 0 failed |
| script macOS con git/`exec`, backup non bloccante | **riscritto**: nessun git, backup verificato bloccante, SHA-256, rollback automatico, avvio staccato — **collaudato** positivo/negativo/rollback |
| tre commit e un hash inesistente | **un solo commit di release**, verificato sul remoto |

## Da dove iniziare

1. `00_README/RIEPILOGO_ESECUTIVO.md` — cinque minuti, dice cosa è pronto e cosa manca.
2. `01_REPORT_TECNICI/MATRICE_CONFORMITA_14_CAPITOLI_ORIGINALI.md` — il giudizio capitolo per capitolo.
3. `01_REPORT_TECNICI/REPORT_FINALE_AUDIT_3.7.2.md` — cosa è stato fatto, con i numeri.
4. `03_TEST_E_QA/ANOMALIE_APERTE.md` — le tre cose non chiuse, e perché.
5. `08_INSTALLAZIONE_MACOS/` — script nuovo e collaudo su installazione simulata.

## Le tre cose che ti servono per sbloccare tutto

```bash
# 1. test di accettazione del Teaser originale (materiali tuoi)
python3 tools/collaudo_teaser_originale.py --materiali "/percorso/con/i/5/materiali"

# 2. se la firma è un file e non è nel Vault
python3 tools/collaudo_teaser_originale.py --materiali "…" --firma "/percorso/firma.wav"

# 3. dopo lo sblocco: aggiornamento macOS (NON eseguirlo prima di leggere
#    08_INSTALLAZIONE_MACOS/INSTALLAZIONE_MACOS.md)
bash aggiorna_kora_3.7.2.sh --solo-verifica
```

## Stato sintetico

**5 PASS · 6 PARTIAL · 1 FAIL · 1 NOT TESTED · 1 BLOCKED** sui 14 capitoli.
Il capitolo 13 (collaudo con il Teaser reale) è **BLOCKED**: senza i materiali
originali non esiste accettazione, e non l'ho simulata con materiali sostitutivi
spacciandola per tale.
