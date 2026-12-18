# Rapporto per ChatGPT — KORA Studio 3.7.4.3

**Canale «KORA Agent Bridge»**: verificato. Nel repository non esiste alcun
modulo, endpoint o strumento con questo nome (`grep -ri "agent bridge"` su
`kora_studio/`, `tools/`, `docs/` non trova nulla: gli unici «bridge» sono
`hyperframes_style_bridge`, altra cosa). Nella sessione non è disponibile alcuna
integrazione verso ChatGPT: gli unici connettori attivi sono Google Drive e
Google Sheets. **Questo file è quindi il rapporto**, depositato nella cartella
condivisa insieme al resto della consegna. Se esiste un canale reale, va indicato
il suo indirizzo/API: il rapporto è già in formato macchina-leggibile
(`evidenze/collaudo_3743.json`) per essere inoltrato così com'è.

Data: 2026-12-17 (UTC). Motore: 3.7.4.3, base 3.7.4.2 (`861a494`).

---

## 1. Sintesi

La 3.7.4.2 aveva corretto il pannello tipografico. La produzione, però, non
usava ciò che il pannello salvava: sul progetto reale `prj_5a32d5e07a`
(revisione 61) i 70/68/80/50 px del Typography Studio diventavano 60/52/60/60,
la scena 3 non andava in alto, l'oro dell'outro diventava avorio, la firma sonora
non entrava nel mix (`audio_plan.firma: null`) e ogni scheda di esportazione
dichiarava `revisione: null`.

La 3.7.4.3 porta tutti i percorsi di montaggio su un unico punto di verità
(`kora_studio/agents/preferenze.py`), separa la firma dalla narrazione, dà
all'anteprima una propria impronta (e toglie i testi dalla chiave delle clip), e
rende leggibili revisione, impronta, versione e sottotitoli.

## 2. Difetti e correzioni

| Difetto (misurato) | Causa | Correzione | Prova |
|---|---|---|---|
| 70/68/80/50 px → 60/52/60/60 nel video | `director.py:1944`, `export_manager.py:288,311` chiamavano `render_reel()` senza `tipografia` | `preferenze.argc_render` + `director.argomenti_testi` su pipeline, anteprima, varianti | test + collaudo #3, #13 (325 px d'oro nel fotogramma) |
| `colore: "B59A62"` reso avorio | il motore non riconosceva un HEX senza `#` | `typography.normalizza_colore_libero` (aggiunge `#`; scarta ciò che non è un colore) | test dedicato |
| 7/7 scene in cache anche dopo modifiche | chiave clip senza impianto/outro; impronta anteprima senza tipografia | `impronta_anteprima` (testi+tipografia+outro+audio+fps); `screen_texts` fuori da `_scene_cache_key` | collaudo #4, #5 |
| `audio_plan.firma: null`, LUFS −36 | firma montata solo nel ramo del voiceover | `director.firma_per_piano` + `preferenze.firma` + `plan_audio(firma=…)`; riuso asset, `chiamate_api: 0` | collaudo #10, #12 |
| `revisione: null`, `versione_motore: "3.7.3"` | fallback su campi mai scritti e costante fissa | revisione da `current_version`, versione da `__version__`, impronta calcolata, orari locale+UTC, `revisione_nota`, archivio annotato | test + collaudo #9, #11 |
| `*_cues.json: []` senza spiegazione | artefatti scritti senza contesto | blocco `sottotitoli` nella scheda e `nota` nell'export | test dedicato |
| salvataggio override con chiave `uid:…` → HTTP 400 | `int()` su una chiave non numerica | `typography_studio.chiave_di_scena` accetta la chiave stabile | collaudo #2 |

## 3. Numeri

* **Suite completa** (sandbox): 665 passati, 5 falliti, 5 saltati, 18 min 31 s.
  I 5 fallimenti sono d'ambiente: 4 richiedono `ffprobe` (assente), 1 un provider
  locale (Ollama). Sono gli stessi 5 già documentati nella 3.7.4.2.
* **Prove mirate**: 105 passati su 7 file (tipografia 3.7.4.2, cache 3.7.3,
  audio 3.7.0, testi a schermo, contrasto, import Reel, nuova 3.7.4.3).
* **Collaudo end-to-end dagli endpoint**: 13/13, 100 s, progetto ricostruito dal
  vero (7 scene, 4 testi, firma richiesta, voce spenta).
* **Zero** chiamate Cartesia; firma ufficiale attesa
  `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2`.

## 4. Che cosa serve da ChatGPT / dall'utente

1. **Approvare l'installazione sul Mac** (`bash aggiorna_kora_3.7.4.3.sh --applica`
   dopo `--verifica`): nessuna installazione avviene senza quel comando.
2. **Rifare il collaudo reale** sul progetto `prj_5a32d5e07a` con la firma
   ufficiale, seguendo `ROLLBACK.md` §4, e riportare:
   * le misure del pannello (70/68/80/50) e il fotogramma della scena 3;
   * l'esito audio dell'outro (la firma si sente);
   * il contenuto di `render_manifest.json` (`firma.sha256`, `integrita`);
   * il contenuto di `*_reel_final.revisione.json`.
3. **Decidere** se serve il passo di allineamento parola-per-parola
   (`project_timeline.json`): oggi il motore non lo produce, e la scheda lo dice.
   È una funzione nuova, tenuta fuori dal perimetro di questa correzione.
4. **Indicare il canale reale** se «KORA Agent Bridge» esiste: il presente file è
   il rapporto; non esiste, in questo ambiente, un collegamento a ChatGPT.

## 5. Stato dichiarato

* Codice: corretto, testato, pronto per l'installazione.
* Collaudo in sandbox: superato (13/13).
* **Collaudo reale sul Mac: non eseguito.** Per mandato, non è dichiarato concluso.
