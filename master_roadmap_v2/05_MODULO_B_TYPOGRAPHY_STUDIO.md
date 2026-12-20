# 05 — MODULO B · TYPOGRAPHY & HYPERFRAMES STUDIO (ipotesi 3.7.6)

**Fase**: progettazione · **Baseline**: `c84ee02` · **Nessuna installazione, nessun import**
**Etichetta di versione**: indicativa.

---

## 1. Requisito per requisito

| ID | Requisito (sintesi dal documento ufficiale) | Stato verificato | Proposta progettuale | Prova |
|---|---|---|---|---|
| B0 | Il problema: «+ testo» non apre un editor; accertare se «Hyperframes» è preset o motore | **PARZIALE**: `TypographyStudio.tsx` ha numeri/colori/preset e `override_testo`, **non** un campo di contenuto; «Hyperframes» sono preset nativi (`hyperframes_captions`, `engine:"kora_native"`) | editor del contenuto + vocabolario corretto nell'interfaccia; `engine` esplicito | il test «Nuovo testo» deve **fallire** sulla versione vecchia (campo non editabile) e passare sulla nuova |
| B1 | Tre strategie; preferenza per l'ibrida, da validare con matrice | analisi in `03` | S3 ibrido con adattatori, nativo per default, gate G1–G6 | matrice compilata + esito dei gate |
| B2 | Editor unificato: crea e **apre subito** l'editor; segnaposto solo dentro l'editor; ruoli; preset/reset all'eredità; un solo elemento fra le viste | **ASSENTE** l'apertura automatica; l'elenco in `TypographyStudio` mostra voci anche quando i testi non ci sono (`:156` commenta il caso) | flusso `POST /testi` → risposta con `id` → apertura editor con cursore nel contenuto; elenco vuoto = nessun elemento; «Ripristina eredità» | 5 test di accettazione (§3) |
| B3 | *(sezione non restituita integralmente dal lettore)* | da riconciliare | — | — |
| B4 | *(sezione non restituita integralmente dal lettore)* | da riconciliare | — | — |
| B5 | Catalogo template (8 voci, solo logo originale) | **ASSENTE** | catalogo in `03` §6, parametrizzato e versionato | applicare ogni template e verificare l'impronta |
| B6 | Template Director opzionale, locale | da verificare | opzione **spenta** per default; solo suggerimento, mai applicazione automatica | con opzione spenta: nessuna chiamata esterna |
| B7 | Timing in/out **relativi alla scena** + posizione assoluta; 25 fps | **PARZIALE**: il timing esiste come campi, il riferimento non è esplicito; fps fisso 25 | `timing.riferimento: scena|assoluto`; conversione interna in frame a 25 fps; la GUI mostra secondi e frame | cambiare la durata della scena: il testo resta relativo; con `assoluto` non si sposta |
| B8 | Contratto dati versionato, **un solo percorso di disegno**; import piatto/annidato con conflitti dichiarati | **CONFLITTO REALE**: `composizione.py:70` (hyperframes_captions) e `:115/:193` (text_overlay) disegnano nello stesso modulo | `kora-composizione/2` + `engine` per elemento (v. `02` §3.1, §8) | test: un elemento → un solo PNG/filtro; conteggio dei layer nel comando FFmpeg |
| B9 | Adattatori di rendering; preview 540×960 **equivalente** a 1080×1920; tolleranze misurabili | **ASSENTE** come contratto; l'anteprima esiste ma senza equivalenza dichiarata | contratto adattatore (§2) + misure di equivalenza (§4) | confronto automatico su fixture |
| B10 | Tre Reel intatti | da preservare | nessuna scrittura sui progetti esistenti; prova a impronta | impronte dei tre Reel invariate |
| B11 | Nessuna reimportazione forzata | da preservare | migrazione solo `dry-run` e solo su richiesta | Reel esistente si apre senza avvisi bloccanti |
| B12 | Matrice di prove, incluso il test «Nuovo testo» non editabile | **ASSENTE** | matrice §3 | esecuzione in sandbox |
| B13 | Consegna progettuale, non implementativa | questo documento | — | — |

## 2. Contratto dell'adattatore di rendering

```
adattatore.verifica()        -> {disponibile, versione, motivo}
adattatore.disegna(elemento, scena, fps) -> {png|filtri, impronta, motore, tempo_ms}
adattatore.capacita()        -> {motion: [...], per: [elemento, riga, parola], font: [...]}
```

* L'adattatore **non** conosce il progetto: riceve l'elemento e la scena.
* Se `verifica()` restituisce `disponibile: false`, il piano usa il nativo e registra
  `fallback_esplicito: {motivo, gate}`. Nessun silenzio.
* Ogni risultato porta l'**impronta** del rendering: due disegni identici hanno la stessa.

## 3. Matrice di prove del modulo B

| # | Prova | Atteso |
|---|---|---|
| B-T1 | «Nuovo testo» su progetto vuoto | editor aperto, cursore nel contenuto, **zero** segnaposto fuori dall'editor |
| B-T2 | Il campo contenuto è editabile | scrivere modifica anteprima e impronta |
| B-T3 | Salva e chiudi | elemento presente nell'elenco, una sola voce |
| B-T4 | Annulla | stato identico all'apertura (impronta uguale) |
| B-T5 | Ripristina eredità | valori del preset, origine `preset`, non default inventati |
| B-T6 | Un elemento → un disegno | nel comando FFmpeg compare **un** layer per elemento |
| B-T7 | Timing relativo | cambiando la durata della scena il testo resta a 1,2 s dall'inizio |
| B-T8 | Timing assoluto | non si sposta |
| B-T9 | Equivalenza anteprima/master | posizione scalata ≤ 1 px, stesso font, stessa animazione, stesso timing |
| B-T10 | Fallback esplicito | con adattatore spento la GUI dichiara il motivo |
| B-T11 | Tre Reel intatti | impronte e revisioni invariate, nessuna reimportazione |
| B-T12 | Import piatto e annidato | stesso risultato; conflitti elencati; `false/0/""` preservati |

## 4. Equivalenza anteprima ↔ master (tolleranze proposte)

La verifica si fa sullo **stesso piano**, non su due rendering diversi:

| Grandezza | Tolleranza | Misura |
|---|---|---|
| posizione del blocco | ≤ 1 px a 1080 (cioè ≤ 0,5 px a 540) | bounding box del PNG scalato |
| font | identico per nome, peso, stile | metadati del font usato |
| corpo | ≤ 0,5 px a 1080 | misura della capital height |
| interlinea/tracking | ≤ 1% | confronto con la matrice attesa |
| inizio/fine animazione | ≤ 1 frame (40 ms) | numero di frame con opacità > 0 |
| colore | ΔE ≤ 1,5 | campionamento mediano |

Sono tolleranze **misurabili**, non aggettivi. Il test è automatico sulle fixture.

## 5. Vocabolario di animazione (chiuso, condiviso con HyperFrames)

`ingresso`: `fade`, `fade_up`, `fade_down`, `slide_in_l/r`, `scale_in`, `mask_reveal`, `word_by_word`, `none`
`uscita`: `fade`, `fade_up`, `slide_out_l/r`, `scale_out`, `none`
`easing`: `linear`, `easeInOutCubic`, `easeOutCubic`, `easeOutBack`
`per`: `elemento`, `riga`, `parola`

Regola: un nome che non è in questo elenco non può essere salvato; un adattatore che
non sa realizzarlo lo dichiara e il piano scende al nativo con nota.

## 6. Rischi del modulo B

| Rischio | Prob. | Impatto | Mitigazione |
|---|---|---|---|
| Due percorsi di disegno restano attivi | alta se non si impone `engine` | medio | test B-T6 come guardiano in CI |
| L'editor introduce un quarto modello dell'elemento | media | alto | riuso di `typography`/`testi.normalizza_elemento` (`testi.py:100`) |
| Font non disponibili sul Mac | media | medio | catalogo font locali + dichiarazione «non disponibile» (mai sostituzione silenziosa) |
| Il motion avanzato richiede HyperFrames | alta | basso | gate G1–G6, fallback dichiarato |
