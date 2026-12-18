# Esito — causa per causa

Diagnosi di partenza: `consegna_3.7.5/10_AUDIT_IMPORTAZIONE_TIPOGRAFIA.md` (approvata).
Qui c'è che cosa è stato corretto, dove, e che cosa resta dichiaratamente fuori.

## In una riga

Un file scritto bene nella 3.7.5 produceva un video che non rispettava il file: gli stili
piatti sparivano, il progetto scavalcava il JSON, il contrasto aggiungeva un riquadro non
autorizzato, le transizioni erano decorative. La 3.7.5.1 non aggiunge funzioni: rende
**vere** le dichiarazioni già esistenti, e dice con chiarezza ciò che ancora non lo è.

## D1 — Gli stili piatti sparivano

**Era:** `testi.da_import` leggeva solo `stile` annidato; i campi piatti del protocollo
(`posizione`, `dimensione`, `colore`, `spaziatura`, `opacita`, animazioni) non arrivavano
all'elemento. `bottom`/73 diventava `center`/60 di ruolo.

**Ora:** `testi.stile_da_import` fonde piatti e annidati; se la stessa chiave è in due
forme vince il piatto e il conflitto è registrato in `origine.conflitti`. Equivalenze
`font → famiglia`, `colore → colore_hex`. L'elemento porta `stile_origine: "import"`.
Verifica: `collaudo_3751` → `import.scena2.geometria`, `import.scena4.geometria`,
`import.scena1..4.colore_font`, `evidenza.il_carattere_arriva_ai_pixel`.

## D2 — La precedenza metteva il progetto sopra il file

**Era:** un valore globale (anche solo un preset) scavalcava il JSON; la risoluzione era
per blocco, non per campo, e non si sapeva *chi* avesse deciso.

**Ora:** `typography.risolvi` applica ruolo → preset → import → manuale, **campo per
campo**, e restituisce `livelli[campo] = {livello, ambito}`. `provenienza` resta invariata
per compatibilità. `false`/`0` non vengono sostituiti dai default.
Verifica: `precedenze.*` (solo JSON 73/bottom; preset 40/top → resta 73/bottom; manuale
50 e poi 58 vincono; persistenza dopo scrittura/rilettura).

## D3 — Il contrasto automatico non era autorizzato

**Era:** con un colore scelto dall'utente il motore poteva comunque accendere scrim e
gradiente; `correzioni_automatiche` e `consenti_riposizionamento` erano **scartati dal
protocollo** (`reel_spec.CONTRASTO_CHIAVI` non li conteneva), quindi un file che li
spegneva non otteneva nulla.

**Ora:** i due campi sono nel protocollo e conservati; `autorizzazione`
(`esplicita`/`negata`/`ereditata`) decide se il motore può correggere; `negata` svuota
`correzioni_applicate` e non produce velo, gradiente, spostamento o cambio di colore. La
misura e il rapporto restano sempre presenti.
Verifica: `contrasto.*` (su fondo chiaro p98 0,95: velo off, gradiente off, spostamento
nullo, colore dichiarato, rapporto 1,07 dichiarato; con `esplicita` tornano ombra e scrim).

## D4 — Il blocco `tipografia` di scena non produceva nulla

**Era:** dichiararlo non faceva niente e non lo diceva a nessuno.

**Ora:** il testo accetta `stile` **e** il sinonimo `tipografia` (blocco annidato
conservato, chiavi ignote → avviso). Un `tipografia` a livello di **scena** o di progetto
produce un avviso dedicato che spiega dove va messo, invece di sparire.
Verifica: `import.scena3.sinonimi`, `test_v3751_import_tipografia.py` (avvisi).

## D5 — Le transizioni non avevano consumatore

**Era:** `cross_dissolve` veniva accettato, salvato e mai applicato, senza dirlo.

**Ora:** resta non applicato, ma è **dichiarato** in quattro punti: `reel_spec.limiti()`,
nota di `normalizza`, piano di composizione (`transizione.applicata_dal_montaggio: false`),
manifest del render (`transition_applied: false`). L'implementazione cinematografica è
rinviata (motivo tecnico in `03_contrasto_e_trasparenza.md` §4).
Verifica: `piano.transizioni_non_applicate`, `piano.fonti`,
`test_le_transizioni_sono_dichiarate_registrate_ma_non_applicate`.

## Che cosa ho toccato

| file | modifica |
| --- | --- |
| `kora_studio/agents/testi.py` | `CAMPI_STILE_IMPORT`, `stile_da_import` (piatti ∪ annidati, conflitti), `origine.conflitti` |
| `kora_studio/agents/typography.py` | `risolvi` per campo con `livelli`/`ambiti`; `_campi_testo_piatto`; `autorizzazione` del contrasto; `_contrasto_pubblico` lato pannello |
| `kora_studio/reel_spec.py` | vocabolario dei campi, `_stile_testo`, sinonimi, avvisi sui campi ignoti, `limiti()` con `testi_schermo` e `transizioni` |
| `kora_studio/agents/text_contrast.py` | `autorizzazione`, colore dichiarato rispettato, `correzioni_applicate`, nessun rinforzo imposto se negata |
| `kora_studio/agents/text_overlay.py` | la richiesta di contrasto porta l'autorizzazione |
| `kora_studio/agents/piano_composizione.py` | `livelli`, blocco `contrasto`, blocco `transizione`, `fonti.transizioni` |
| `kora_studio/agents/typography_studio.py` | `globale_origine`, `livelli` e `autorizzazione_contrasto` per il pannello, `contrasto_limiti.autorizzazione` |
| `kora_studio/agents/cinematic_editor.py` | `transition_applied: false` nel manifest |
| `kora_studio/api/app.py` | `riepilogo["tipografia"]` e `riepilogo["transizioni"]` all'importazione |
| `kora_studio/frontend/src/components/TypographyStudio.tsx` | provenienza per campo (livello + ambito), avviso «correzioni automatiche spente», niente campi di dichiarazione nel salvataggio |
| `kora_studio/frontend/src/lib/api.ts` | tipi `livelli`, `autorizzazione_contrasto`, `contrasto_limiti.autorizzazione` |
| `docs/KORA-Studio-ChatGPT-Reel-Spec-v2.md` | §5.2 nuova, §10 e §12 aggiornate |
| `tests/kora_studio/test_v3751_import_tipografia.py` | 16 prove nuove (importazione, precedenze, trasparenza, contrasto) |
| `tools/collaudo_3751/collaudo_3751.py` | il collaudo in un comando: 32 verifiche + fotografie per il confronto |

Versione: 3.7.5.1 in `kora_studio/versione.py`, `installer/VERSIONE`, `frontend/package.json`.

## Che cosa **non** ho fatto

* nessuna installazione sul Mac, nessuna modifica a `~/Documents/Kora Studio Light`;
* nessuna modifica al tag `v3.7.5-mac-intel-baseline` né al progetto reale, al database
  reale o alla firma sonora (`d7d6ebae…52b2`, non rigenerata);
* nessuna chiamata a Cartesia;
* nessun render MP4 qui: `ffmpeg` non è disponibile in questo ambiente, quindi il
  confronto anteprima ↔ video e le misure sui fotogrammi del video restano da fare sul Mac
  (`08_COLLAUDO_SUL_MAC.md`);
* le transizioni cinematografiche: dichiarate, non implementate (D5).
