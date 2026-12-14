# FILE MODIFICATI — KORA Studio 3.7.2 (revisione audit)

Impronte SHA-256 (prime 16 cifre) calcolate sui file di questa consegna. Il pacchetto completo è
`KORA_Studio_Light_3.7.2_installer.zip`, il cui SHA-256 è in `ALLINEAMENTO_RELEASE.md`.

| File | SHA-256 (16) | Cosa è cambiato |
|---|---|---|
| `kora_studio/agents/typography.py` | `77c519d09be860ab` | aggiunto il contrasto manuale: `normalizza_contrasto`, `normalizza_hex`, `PALETTE_MANUALE`, `MODALITA_COLORE`, limiti WCAG 1–21; `normalizza_stile` valida il ramo `contrasto` |
| `kora_studio/agents/typography_studio.py` | `f9e29724ea168e97` | `stato()` espone `contrasto`, `contrasto_limiti`, `palette_manuale`; `salva()` persiste il contrasto nel progetto; `anteprima()` legge il contrasto dello stile risolto (prima un HEX salvato era invisibile all'anteprima) |
| `kora_studio/api/app.py` | `07afefa3272aee15` | `TipografiaSalvaRequest` accetta `contrasto` (PUT /api/tipografia/<id>) |
| `kora_studio/frontend/src/lib/api.ts` | `16d7c5b352a5f802` | tipi `TipografiaContrasto` + campi nello stato + `contrasto` nel payload di salvataggio |
| `kora_studio/frontend/src/components/TypographyStudio.tsx` | `bc48b2d91e566356` | nuovo riquadro «Colore del testo»: automatico/manuale, campionatore, campo HEX, palette di marca, rapporto minimo |
| `tests/kora_studio/test_v30_essential.py` | `eeeef1015a9b6bb8` | test reso deterministico: attesa del thread `kora-engine-snapshot` e re-iniezione dell'adapter finto (causa del fallimento intermittente) |
| `tests/kora_studio/test_v372_contrasto_manuale.py` | `4780d48900e3c29b` | NUOVO — 10 test sulla modalità manuale HEX (validazione, persistenza, anteprima, render, API, dichiarazione sotto soglia) |
| `tools/collaudo_teaser_originale.py` | `5f41281667d01dfb` | NUOVO — collaudo di accettazione con i 5 materiali originali; si ferma con BLOCKED se mancano materiali o firma |

## File di consegna aggiunti (non sono codice applicativo)

- `aggiorna_kora_3.7.2.sh` · SHA-256 `1ce3f3e8cb5064c1`
- `collaudo_teaser_originale.py` · SHA-256 `5f41281667d01dfb`

## Nota sulle impronte

Le impronte qui sopra sono quelle dei file **prima** dell'ultimo passaggio di formattazione dei
documenti: dopo la creazione di `RELEASE.json` e l'iniezione dello SHA del pacchetto nello script,
l'impronta autorevole è quella di `CHECKSUMS_SHA256.txt`, rigenerato per ultimo.

Generato: 2026-12-14 11:43 UTC
