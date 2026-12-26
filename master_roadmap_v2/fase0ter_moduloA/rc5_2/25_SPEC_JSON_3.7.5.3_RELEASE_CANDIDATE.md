# Specifica JSON — KORA Studio 3.7.5.3 (Protocollo `kora-reel/2`) — aggiornata per la Release Candidate

**Stato:** edizione Release Candidate (2026-12-26). **Supersede** per la RC
`20_SPEC_JSON_3.7.5.3.md` solo nell'indice di consegna; **il protocollo resta
`kora-reel/2`**: nessun campo nuovo, nessun campo rimosso, nessuna semantica
cambiata rispetto a SPEC 3.7.5.2 e a RC5.2. Le regole del Reel (1080×1920,
9:16, 25 fps, 625 fotogrammi, 25 s, 7 scene, 5 testi, musica, firma approvata,
logo, payoff) restano quelle della §elenco accettazione; questa scheda dichiara
che la Release Candidate **non** cambia il contratto JSON e che i verificatori
del pacchetto sono stati corretti (fuori repository → NON_APPLICABILE, mai un
falso FAIL).

## Cosa cambia per la RC (solo strumenti e consegna)

| area | RC5.2 / HOTFIX1 | Release Candidate |
|---|---|---|
| `verifica_pacchetto.py` fuori da un repository | falso FAIL (`git archive` su cwd non-repo) | `NON_APPLICABILE` dichiarato; manifest+SHA256SUMS restano vincolanti; eccezioni → JSON + exit 1 |
| `verifica_pacchetto.py` dentro un repository | confronto col commit | invariato, più dettagli in caso di fallimento |
| launcher PO (doppio clic) | assente | `launcher/KORA Studio.command`: Avvio/Arresto/Stato/Apri/Log/Backup DB |
| Bash 3.2 | 58 script puliti | invariato + nuovo `collaudo_tests/` |
| test fixture del verificatore | assente | `collaudo_tests/test_verifica_pacchetto.py`, 8/8 scenari |

## Cosa NON cambia (vincoli mantenuti)

- `app/kora_studio/`, `lib/`, `pipeline_defs/`, `schemas/`, `skills/`, `styles/`,
  `tests/`: **byte-identici** a RC5.2 HOTFIX1 (motore P1–P8 invariato).
- Il blocco `audio.firma_vocale` della 3.7.5.3 resta invariato nelle chiavi e
  nella risoluzione (`core/firma_resolver.py`); nessuna rigenerazione della firma
  (SHA-256 `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2`).
- Il salvataggio/esportazione resta guidato dal progetto; revisioni e manifest
  (`manifest_core.json`, `project_versions`) invariati.
- Nessun campo è requisito di collaudo aggiuntivo: un Reel dichiarato con le
  stesse attese (625f · 25fps · 1080×1920 · 25.00s · 7 scene · 5 testi) passa
  solo se il render reale lo soddisfa — nessun allentamento di QC.
- La RC non promuove la baseline 3.7.5.2 e non esegue migrazioni sul database
  originale (la copia isolata lavora su HOME dedicata, porta 8021).

## Come si usa (validazione del JSON del Reel)

1. Il collaudo sul Mac Intel esegue il duplicato di `prj_0614530f2c` attraverso
   la pipeline normale dell'app; l'analisi per stadi (PyAV) e l'export del
   pacchetto Reel (`export_bundle.json`, `manifest_core.json`, `revisions.json`)
   sono gli strumenti di verifica indipendenti.
2. Qualsiasi campo fuori vocabolario, fuori durata, o testo fuori scena è
   errore bloccante — invariato dalla 3.7.5.2.
3. La firma vocale richiesta usa `stato: "attiva"`, `usa_asset_approvato: true`,
   firma istituzionale; il progetto di riferimento mantiene l'identità sonora
   approvata in tutte le versioni della copia duplicata.

## Riferimenti

`20_SPEC_JSON_3.7.5.3.md` (corpo invariato) · `22_HOTFIX1_...` · `23_RAPPORTO_VERIFICHE_RELEASE_CANDIDATE.md`
