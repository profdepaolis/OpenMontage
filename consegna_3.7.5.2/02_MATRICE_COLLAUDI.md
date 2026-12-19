# 02 — Matrice dei collaudi (punto D del mandato)

Tredici prove richieste. Ogni riga dice **come** è stata eseguita qui, **dove**
sta l'evidenza e **cosa** deve essere ripetuto sul Mac.

Comando unico per rifarle tutte, in un ambiente isolato (brand finto, database
temporaneo, zero chiamate a Cartesia):

```bash
cd "$HOME/Documents/Kora Studio Light"
.venv/bin/python collaudo_firma_3752.py --cartella . --out ~/KORA_collaudo_firma.json
```

Il collaudo esce con codice 1 se una prova fallisce. Nel pacchetto sta in
`collaudo/`; nell'installazione finisce in `tools/collaudo_3752/`.

| # | Collaudo (mandato) | Esito qui | Evidenza | Da ripetere sul Mac |
|---|---|---|---|---|
| 1 | firma attiva + voce spenta | PASS | `evidenze/collaudo_firma.json` (prova 1) | resa del Reel: la firma si sente, la voce no |
| 2 | firma spenta + voce attiva | PASS | prova 2 | la voce si sente, la firma no |
| 3 | firma e voce entrambe attive | PASS | prova 3 | si sentono entrambe, la musica scende (ducking) |
| 4 | firma e voce entrambe disattivate | PASS | prova 4 | Reel senza voce né firma, dichiarato |
| 5 | import JSON senza dichiarazione di firma | PASS | prova 5 | dopo un import nuovo, il Mixer mostra `non_specificata` → firma montata |
| 6 | import JSON con firma esplicitamente disattivata | PASS | prova 6 | il Mixer mostra `disattivata` e non monta niente |
| 6-bis | dichiarazione del `reel_spec` non materializzata (Teaser 02) | PASS | prova 6-bis | diagnosi sul progetto reale |
| 7 | recupero di un progetto esistente dal Mixer | PASS | prova 7 | `GET /api/projects/<id>/firma` e pulsanti del Mixer |
| 8 | persistenza dopo salvataggio e riavvio | PASS | prova 8 | chiudi e riapri l'app: lo stato resta |
| 9 | ascolto isolato della firma | PASS | prova 9 | pulsante «ascolta da sola» sulla traccia firma (richiede ffmpeg) |
| 10 | invalidazione della cache audio/video | PASS | prova 10 | dopo il cambio, il mix e il video risultano «da rifare» |
| 11 | durata della firma disponibile nell'outro | PASS | prova 11 | il manifest del render dichiara `durata_sec` 2,586 e la posizione |
| 12 | integrità SHA-256 dell'asset | PASS | prova 12 + `attiva_firma_progetto.py` | SHA-256 dell'asset **invariato** prima/dopo ogni comando |
| 13 | nessuna regressione tipografica (3.7.5.1) | PASS | prova 13 + `evidenze/suite_completa_3752.txt` (628 passati · 92 falliti come prima · 0 nuovi) | i testi del Teaser 02 sono gli stessi di prima |

## Prove aggiuntive (oltre al mandato)

| Prova | Esito | Perché |
|---|---|---|
| P1 la libreria cita l'asset approvato senza copiarlo | PASS | la protezione della firma originale (punto B) |
| P2 la sintesi del Sonic Signature Studio è spenta | PASS | nessuna chiamata, nessun credito consumato |
| P3 importazione di un audio esterno | PASS | id riservato `istituzionale` non sovrascrivibile |
| P4 predefinita per i nuovi Reel (A.4) | PASS | accesa di default, modificabile solo a mano |
| P5 incoerenza brand ↔ asset approvato | PASS | dichiarata, **non** corretta a sorpresa |

## Test automatici introdotti

`tests/kora_studio/test_v3752_firma.py` — 27 test, tutti verdi
(`evidenze/suite_v3752_firma.txt`):

* i tredici collaudi, ciascuno con il proprio nome;
* «una disattivazione dichiarata vince sulla predefinita» e «la dichiarazione
  del `reel_spec` non si butta»;
* `senza_audio` azzera il master ma **non riscrive** la decisione;
* le quattro posizioni della firma (`intro`, `outro`, `fine`, `secondi`), con il
  punto che esce dal Reel riportato dentro;
* SHA-256 dell'asset letto e mai riscritto; le costanti approvate
  (`Kora. The Art of Being.`, 0,88, 2,586 s, impronta `e55e5589…`,
  SHA-256 `d7d6ebae…`) verificate come protezione contro le rigenerazioni;
* API: `GET`/`PATCH /api/projects/{id}/firma` (incluso il rifiuto di uno stato
  inventato), libreria e impostazioni;
* non-regressione tipografica: stesso JSON con e senza blocco firma produce
  testi, stili e contrasto **identici**.

## Un test esistente è stato cambiato, e va detto

`test_v371_contrast_signature.py::test_json_senza_firma_resta_senza_firma`
asseriva `firma_vocale["abilitata"] is False` per un JSON che **non** dichiarava
la firma. Era la fotografia del difetto: l'assenza diventava un rifiuto. Il
mandato (A.3/A.4) chiede l'opposto, quindi il test ora asserisce `{}` e nessuna
chiave `abilitata`, con il perché scritto nel docstring. È l'unica asserzione
preesistente modificata.
