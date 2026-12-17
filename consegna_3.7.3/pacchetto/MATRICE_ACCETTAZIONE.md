# KORA Studio 3.7.3 — Matrice dei criteri di accettazione

Ogni riga del mandato, con lo stato reale e la prova. «Superato» significa che c'è
una misura, non un'intenzione.

| # | Criterio del mandato | Stato | Prova |
|---|---|---|---|
| 1 | Consolidamento dei sorgenti con hotfix.1, .2, .3 | **parziale** | hotfix.1 e hotfix.3 presenti; hotfix.2 non era nel repository (perso con il reset della sandbox) ed è stato **reimplementato** in modo più solido. Il collaudo di avvio verifica che il processo usi i file nuovi (`moduli` in `/api/versione`) |
| 2 | Commit immutabile e tag | **da fare sul remoto** | commit della release sul branch `arena/36db4987-openmontage`; il tag va creato sul remoto dopo la tua accettazione |
| 3 | Inventario SHA-256 | **fatto** | `MANIFEST.sha256` nel pacchetto, verificato dallo script prima di applicare |
| 4 | JSON sorgente iniziale, non vincolo | **superato** | C3: intro/outro non ricostruite se già in timeline; copie invece di mutazioni; manifest dichiara `json_ignorato` |
| 5 | Persistenza delle modifiche tipografiche | **superato** | C1 + C7: geometria e colore del pannello arrivano al fotogramma (misurato) |
| 6 | Precedenza delle modifiche manuali | **superato** | C7: precedenza invertita (elemento → scena → progetto → JSON) |
| 7 | Identificazione stabile delle scene | **superato** | C4: chiavi `uid:…` con ripiego sul numero, senza migrazioni distruttive |
| 8 | Coerenza anteprima / MP4 | **superato** | anteprime 100/100 stabili; confronto fotogrammi A/B in `collaudo_riepilogo.json` |
| 9 | Durata delle scene modificabile | **superato** | C5: outro 5 s resta 5 s; in MANUALE/GUIDATA nessuna riscrittura |
| 10 | Payoff/logo: nessun livello aggiunto | **superato** | C6: 0 px nella fascia del payoff (prima 2190); logo non modificato |
| 11 | Dissolvenza finale corretta | **superato** | fade applicato dopo i testi: ultimi 0,15 s a 0 px chiari |
| 12 | Colore manuale rispettato nel video | **superato** | 1166 px del colore scelto nel MP4 B |
| 13 | Firma sonora: riuso, zero chiamate | **superato** | `riuso=True`, `chiamate_api=0`, durata 2,586 s, anche con `velocita: 0.98` nel JSON |
| 14 | Firma sonora: tracciabilità | **superato** | SHA-256 effettivo + impronta parametri `e55e5589…` + trasformazioni nel manifest |
| 15 | Firma sonora: nessun sostituto silenzioso | **superato** | `verifica_integrita`: se l'asset non corrisponde, lo dichiara e non sintetizza |
| 16 | Invalidazione del render | **superato** | `render-state` → `obsoleto` dopo la modifica, `aggiornato` dopo il render, con revisione |
| 17 | Video obsoleto conservato in archivio | **superato** | il file non viene mai cancellato da un render: solo sostituito al termine di uno riuscito |
| 18 | Cestino con eliminazione logica | **superato** | migrazione v5, cartelle spostate, ripristino verificato |
| 19 | Conferma per l'eliminazione definitiva | **superato** | richiede il titolo esatto; rifiutata senza |
| 20 | Materiali del Vault non cancellati | **superato** | il cestino tocca solo `projects/` ed `exports/` del progetto |
| 21 | Duplicazione e confronto revisioni | **superato** | `duplica` e `confronto` collaudati |
| 22 | Export con revisione identificabile | **superato** | `manifest.revisione` + `manifest.render` a ogni render |
| 23 | Editor post-produzione (testi, durata, materiali) | **superato** | modifiche persistite e renderizzate in B |
| 24 | Editor post-produzione (mixaggio, tracce separate) | **incompleto** | motore pronto, pannello no |
| 25 | Voice Director dopo la produzione | **incompleto** | dati esposti, manca l'interfaccia |
| 26 | QA coerente (needs_human_review) | **superato** | un controllo non verificato rende necessaria la revisione umana, con motivo |
| 27 | QA verifica la conformità creativa | **parziale** | verifica testi, safe area, payoff unico, firma; non ancora confronto sistematico con ogni parametro salvato |
| 28 | Due MP4 reali A/B | **superato** | `mp4/render_A_teaser01.mp4`, `mp4/render_B_teaser01.mp4` |
| 29 | Confronto impostazioni/pixel | **superato** | misure nel riepilogo JSON, non solo anteprime |
| 30 | Anteprime: 100 richieste stabili | **superato** | 100/100, 0 errori, 1 impronta |
| 31 | Persistenza dopo riavvio | **parziale** | verificata sul database e sulle revisioni; il riavvio del backend si prova con lo script sul Mac |
| 32 | Installer macOS Intel | **scripts + pacchetto** | `aggiorna_kora_3.7.3.sh` (bash, gira su Intel e Apple Silicon); nessun `.pkg` firmato: si aggiorna la cartella esistente |
| 33 | Comando unico di aggiornamento | **superato** | `bash aggiorna_kora_3.7.3.sh --applica` |
| 34 | Backup e rollback | **superato** | backup automatico del codice + `--rollback` |
| 35 | Verifica del backend realmente in esecuzione | **superato** | confronto SHA-256 fra file su disco e moduli caricati nel processo |
| 36 | Nessuna installazione automatica sul Mac | **rispettato** | nessuna azione remota: il pacchetto è tuo |
| 37 | La cache del montaggio conosce i testi e la scena finale | **superato** | `_scene_cache_key` include i `screen_texts` e le opzioni di chiusura (payoff, footer, dissolvenza): cambiare il testo non riconsegna la clip vecchia (test dedicato) |
| 38 | L'anteprima di testo non si sovrascrive da sola | **superato** | nome file = impronta del contenuto, scrittura atomica, `Cache-Control: no-store`; 100 richieste su 100 corrette |
| 39 | Ogni esportazione dichiara la revisione | **superato** | accanto al video nasce `<progetto>_reel_final.revisione.json` con revisione, impronta, SHA-256 e data; presente anche nel report tecnico |
| 40 | Firma: parametri del progetto diversi da quelli approvati non fanno sintetizzare | **superato** | con asset approvato presente il riuso è incondizionato: `chiamate_api=0` e `parametri_diversi_dall_approvato` nel manifest. Prima (0.98 contro 0.88) sarebbe partita una chiamata a Cartesia |

## Cosa fare adesso

1. `bash aggiorna_kora_3.7.3.sh --verifica` → non modifica nulla, dice se il pacchetto è integro e dove sta l'installazione.
2. `bash aggiorna_kora_3.7.3.sh --applica` → backup, sostituzione del codice, riavvio, collaudo di avvio.
3. Se qualcosa non torna: `bash aggiorna_kora_3.7.3.sh --rollback "$HOME/KORA_backup_3.7.3_<data>"`.
