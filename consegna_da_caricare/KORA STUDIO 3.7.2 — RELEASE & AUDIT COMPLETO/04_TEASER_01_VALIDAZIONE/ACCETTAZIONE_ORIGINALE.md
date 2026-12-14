# IL TEST DI ACCETTAZIONE SI FA CON QUESTO JSON, NON CON IL VIDEO DIMOSTRATIVO

## I due file, e perché non sono intercambiabili

| File | Cosa è | A cosa serve |
|---|---|---|
| `KORA_Teaser_01_Il_Vento_v2_FINAL_25s_ACCETTAZIONE.json` | **copia byte-identica** del JSON di riferimento dell'accettazione | è **il** progetto da collaudare |
| `KORA_Teaser_372_Il_Vento.json` | progetto del video prodotto il 19/11/2026 | collaudo **del motore tipografico**, non accettazione |
| `prj_a9b30ccbb4_reel.mp4` | video dimostrativo | collaudo del motore, non accettazione |

Prova che è una copia esatta e non una riscrittura:

```
sha256 98e583ba6ccd6cc540b4d105029774554676257ffc9b4dad37df30b5c7a3e01a
   KORA_Teaser_01_Il_Vento_v2_FINAL_25s.json                  (originale)
   KORA_Teaser_01_Il_Vento_v2_FINAL_25s_ACCETTAZIONE.json     (questa consegna)
```

## Cosa chiede, e cosa il video dimostrativo non rispetta

| Requisito | JSON di accettazione | Video dimostrativo | Esito |
|---|---|---|---|
| 7 scene | 7 | 7 | uguale |
| 25 secondi | 25,0 s | 25,0 s | uguale |
| Outro 5 s | 5 s | 3 s + nota | **diverso** |
| Materiali originali | `master_01_vela.mp4`, `master_02_mare.mp4`, `VELA 6.jpeg`, `VELA 10.jpeg`, `logo_kora.png` | `mare policoro.mp4`, foto del Vault, `LOGO KORA.PNG` | **diverso** |
| Testi originali | 2 testi (`Qualcosa sta cambiando.`, `Il vento ha una nuova direzione.`) + CTA | 7 testi riscritti | **diverso** |
| Musica originale | «Minimal Cinematic Ambient», 0,22, ambienti vento/mare | stessa configurazione | uguale |
| Voiceover narrativo | disabilitato | disabilitato | uguale |
| Firma vocale | **attiva**, `usa_asset_approvato: true` | **disattivata** | **diverso** |

## Cosa manca perché il test si possa eseguire

**I cinque materiali.** Nella sandbox di audit non esistono: il test è **BLOCKED**
(codice 2 nello script). Non sono stati sostituiti con altri materiali, perché
un'accettazione fatta su materiali diversi non è un'accettazione.

## Come si esegue (sul Mac dove i materiali ci sono)

```bash
# 1. metti i 5 file in una cartella, con questi nomi esatti
#    master_01_vela.mp4  master_02_mare.mp4  VELA 6.jpeg  VELA 10.jpeg  logo_kora.png

# 2. se la firma approvata è nel Vault di KORA, basta così:
python3 tools/collaudo_teaser_originale.py --materiali "/percorso/della/cartella"

# 3. se la firma è un file a parte:
python3 tools/collaudo_teaser_originale.py --materiali "/percorso/della/cartella" \
        --firma "/percorso/firma_approvata.wav"

# 4. per un video DICHIARATO provvisorio (senza firma), non accettabile come definitivo:
python3 tools/collaudo_teaser_originale.py --materiali "/percorso/della/cartella" --provvisorio
```

Lo script verifica prima il JSON (7 scene, 25 s, outro 5 s, firma attiva, voiceover
spento), poi i materiali, poi la firma: **si ferma prima di rendere** se qualcosa
manca, con un messaggio che dice cosa. Il report finale è
`esito_collaudo_teaser_originale.json`.

## Cosa è già stato verificato qui

Eseguendo lo script con una cartella vuota e con materiali sostitutivi:

- riconosce i 5 file mancanti → **BLOCKED, exit 2**;
- riconosce la firma assente → **BLOCKED, exit 3**;
- con materiali finti dichiara **WARN** e produce un video **provvisorio**;
- con materiali finti il QA segnala due controlli `NOT_TESTED` (testi e logo):
  è l'anomalia **A2** di `03_TEST_E_QA/ANOMALIE_APERTE.md`, da discriminare con i
  materiali veri.
