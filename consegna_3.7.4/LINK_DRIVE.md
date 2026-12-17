# KORA STUDIO 3.7.4 — materiali su Drive e comando per il Mac

Cartella unica (nessun altro posto): `1UGouN_MqZrrIvlEj_SBnqnUu9PHjHe76`

## Materiali di questa release

| Materiale | Link diretto | ID |
|---|---|---|
| **Pacchetto 3.7.4** (zip, 1,2 MB) | https://drive.google.com/file/d/1wkAyHw-QWEWw63CFpCkdpdPbhDb9FZ2c/view | `1wkAyHw-QWEWw63CFpCkdpdPbhDb9FZ2c` |
| Relazione 3.7.4 | https://drive.google.com/file/d/1sVGlN8qJj9y8VrxoLTDtxPdToOX5AG8c/view | `1sVGlN8qJj9y8VrxoLTDtxPdToOX5AG8c` |
| Matrice di accettazione 3.7.4 | https://drive.google.com/file/d/1tYCrkeBOqJX4O9Nzn3Wxy-SL_cIiGlTV/view | `1tYCrkeBOqJX4O9Nzn3Wxy-SL_cIiGlTV` |
| Simulazione installer 3.7.4 | https://drive.google.com/file/d/10e4-S-ByRjWKdHmGUEzGrXrsLO-w-lmU/view | `10e4-S-ByRjWKdHmGUEzGrXrsLO-w-lmU` |
| Collaudo interfacce (33/33) | https://drive.google.com/file/d/14QgK24YIvLUo_ju16QmRA6Xx5oaDrX9h/view | `14QgK24YIvLUo_ju16QmRA6Xx5oaDrX9h` |
| Collaudo A/B (17/17) | https://drive.google.com/file/d/1itTTZXfkKChwieVZnJ9gnK1s8ekkYz1p/view | `1itTTZXfkKChwieVZnJ9gnK1s8ekkYz1p` |
| Installer da solo (`aggiorna_kora_3.7.4.sh`) | https://drive.google.com/file/d/12OckHGBqdOn9AOuW4BxQGdzC7h6zaQNe/view | `12OckHGBqdOn9AOuW4BxQGdzC7h6zaQNe` |
| Render A (collaudo A/B, 25,000 s) | https://drive.google.com/file/d/1n-xKO6N3QLLPGiPsbWvyXJTstENYL-9e/view | `1n-xKO6N3QLLPGiPsbWvyXJTstENYL-9e` |
| Render B (collaudo A/B, 26,000 s) | https://drive.google.com/file/d/13rIwZhhSqBg2B9mJ4x2LNcVSpfkMcKt6/view | `13rIwZhhSqBg2B9mJ4x2LNcVSpfkMcKt6` |

### Consegna precedente (3.7.3) — verificata presente

| Materiale | Link | ID |
|---|---|---|
| `KORA_Studio_3.7.3.zip` | https://drive.google.com/file/d/1aYoJFncizSGuHN_NkdyVQvb_ouDH6Vf6/view | `1aYoJFncizSGuHN_NkdyVQvb_ouDH6Vf6` |
| Relazione 3.7.3 | https://drive.google.com/file/d/1fhFTuFxANb0nf3ZdMiPGN2q6Bc-yOUuT/view | `1fhFTuFxANb0nf3ZdMiPGN2q6Bc-yOUuT` |
| Matrice 3.7.3 | https://drive.google.com/file/d/1XUFlSZ-SukH0Oc7VPQ1-NDFJBASIwDPr/view | `1XUFlSZ-SukH0Oc7VPQ1-NDFJBASIwDPr` |
| Riepilogo collaudo 3.7.3 | https://drive.google.com/file/d/1NhFUMWVse23QWMq9kgtUERxAYgTpPZuL/view | `1NhFUMWVse23QWMq9kgtUERxAYgTpPZuL` |
| Render A 3.7.3 | https://drive.google.com/file/d/17qklSwdfo3YdqNlrt6YHqspbcqZuWUHF/view | `17qklSwdfo3YdqNlrt6YHqspbcqZuWUHF` |
| Render B 3.7.3 | https://drive.google.com/file/d/1BgVP_j4MfJaHadLRlSXz-2W2EuZjml_Y/view | `1BgVP_j4MfJaHadLRlSXz-2W2EuZjml_Y` |
| hotfix.2 (3.7.2) | https://drive.google.com/file/d/16VpysMZG706ArWz9DpqkZGOXBwRKFbsE/view | `16VpysMZG706ArWz9DpqkZGOXBwRKFbsE` |

## Comando completo per il Mac Intel (Terminale, copia e incolla)

```bash
set -e
mkdir -p "$HOME/Downloads/KORA_3.7.4" && cd "$HOME/Downloads/KORA_3.7.4"
curl -L -o KORA_Studio_3.7.4.zip "https://drive.google.com/uc?id=1wkAyHw-QWEWw63CFpCkdpdPbhDb9FZ2c&export=download"
echo "19159ebba8c51c481f1e8bb4ea1346a673bfce5954ec67a6240ee5fc224b79b3  KORA_Studio_3.7.4.zip" | shasum -a 256 -c -
unzip -q -o KORA_Studio_3.7.4.zip && cd KORA_Studio_3.7.4
bash aggiorna_kora_3.7.4.sh --verifica
bash aggiorna_kora_3.7.4.sh --applica
```

Cosa fa: scarica lo zip, **verifica il SHA-256** (se non corrisponde si ferma: `set -e`),
estrae, controlla il `MANIFEST.sha256` interno e l'installazione, poi ferma il backend,
salva il codice attuale in `~/KORA_backup_3.7.4_<data>`, installa il codice 3.7.4,
riavvia e verifica che il processo usi davvero i file nuovi.

Se qualcosa non convince:

```bash
bash aggiorna_kora_3.7.4.sh --rollback "$HOME/KORA_backup_3.7.4_<data>"
```

Nota: Google Drive può chiedere conferma sui file grandi; se `curl` scarica una pagina
HTML invece dello zip, il controllo SHA-256 fallisce e niente viene installato.
