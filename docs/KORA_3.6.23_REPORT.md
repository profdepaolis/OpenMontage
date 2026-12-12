# KORA STUDIO 3.6.23 — Report: chiusura con il logo originale e il payoff

Data: 12 dicembre 2026.
Caso che ha aperto il lavoro: il Reel «KORA — Teaser 01 — Il vento» arrivava a fine produzione e il Controllo Qualità bloccava l'export con:

> Esportazione bloccata dal Controllo Qualità: Logo originale e payoff esatto 'The Art of Being': Outro privo di logo originale o payoff esatto

Il montaggio era già riuscito (575 frame, 25 fps, `prj_55a2bbaa4f_preview.mp4`): si era fermato solo il controllo.

---

## 1. Perché si bloccava (due cause, entrambe reali)

**a) Il payoff non era più nel sottotitolo.** Il controllo leggeva solo `subtitle_text`. Nel protocollo v2 il payoff di un teaser muto vive in `testi_schermo` (testo a schermo), che il controllo non guardava. Il file era corretto; sbagliato era il controllo.

**b) «Logo originale» poteva diventare una copia.** `get_logo_asset()` prendeva l'**ultimo** asset con categoria `Logo`. Importando `logo_kora.png` dentro un Reel, quel file diventava il «logo» del Vault e copriva `LOGO KORA.PNG`. Il logo invece è sempre quello: non va scelto per data di arrivo.

**c) La chiusura poteva non essere riconosciuta.** `is_outro` scattava solo con `"outro": true`; un file che chiudeva con `"inquadratura": "outro_logo"` veniva trattato come una scena qualsiasi e il controllo non trovava alcun outro.

---

## 2. Cosa è cambiato

| File | Modifica |
|---|---|
| `kora_studio/vault/media_vault.py` | `get_logo_asset()` restituisce il logo **originale del brand** (origine `kora_brand_originale`), poi il più vecchio logo disponibile. Una copia importata non può più prendere il posto dell'originale. |
| `kora_studio/agents/quality_controller.py` | Il controllo «Logo originale e payoff esatto» cerca `The Art of Being` in sottotitolo, voce, obiettivo narrativo e **tutti** i `testi_schermo`. La chiusura passa anche se la scena indica una copia del logo, perché il montaggio usa comunque quello del Vault. Ogni fallimento dice **cosa manca e dove aggiungerlo**. |
| `kora_studio/reel_spec.py` | `is_outro` vale con `"outro": true` **oppure** con `inquadratura: "outro_logo"`. |

Nessuna regola di brand è stata ammorbidita: senza logo nel Vault l'export resta bloccato (con l'indicazione di caricare `LOGO KORA.PNG`), e senza payoff resta bloccato (con l'indicazione di scriverlo come testo a schermo o sottotitolo).

---

## 3. Test — PASS / FAIL

| Verifica | Esito |
|---|---|
| Suite nuova `tests/kora_studio/test_qc_logo_payoff.py` (10 test) | **PASS** |
| Suite d'insieme: brand/vault, import v1, protocollo v2, materiali, QC logo (89 test) | **PASS** |
| Il teaser v2 (payoff solo nei testi a schermo) supera il controllo | **PASS** |
| Payoff nel sottotitolo: comportamento di prima intatto | **PASS** |
| Payoff nella voce (voiceover) | **PASS** |
| Senza payoff: controllo fallisce e indica «testo a schermo» | **PASS** |
| Senza logo nel Vault: controllo fallisce e indica il file da caricare | **PASS** |
| Nessuna scena di chiusura: controllo fallisce e lo dice | **PASS** |
| Copia del logo importata dopo l'originale | **PASS** — il canonico resta `LOGO KORA.PNG` |
| `inquadratura: outro_logo` vale come chiusura | **PASS** |
| Export finale reale (MP4 + ffprobe) | **FAIL (non eseguito)** — questa sandbox non ha FFmpeg: il controllo è stato provato sul suo punto esatto, non sull'intero export |

---

## 4. Cosa deve succedere sul tuo Mac

1. Installa la 3.6.23, Cmd+Shift+R, badge **Arena 3.6.23**.
2. Apri il progetto «KORA — Teaser 01 — Il vento»: il Controllo Qualità non deve più fermarsi sulla chiusura.
3. Premi **Riprova** sulla Production Pipeline. Se compare ancora un errore, mandamelo: adesso il messaggio dice se manca il logo, il payoff o la scena di chiusura.

Il progetto già creato non va rifatto: il controllo rilegge la stessa scena e lo stesso Vault.
