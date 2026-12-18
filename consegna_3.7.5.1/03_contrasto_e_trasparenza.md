# Contrasto e trasparenza — misurare non è autorizzare

## 1. Due domande separate

Fino alla 3.7.5 il controllo del contrasto era una cosa sola: «il testo si legge?». Se la
risposta era no, il motore **faceva qualcosa** — velo, gradiente, scrim, ombra più forte,
spostamento — anche quando il file diceva di non toccare nulla. Il risultato visto sul
progetto reale era il riquadro scuro dietro al testo che l'utente non riusciva a spegnere.

Dalla 3.7.5.1 le domande sono due, e hanno risposte diverse:

1. **Misura**: il testo si legge? → sempre misurata, sempre dichiarata (rapporto, soglia,
   PASS/WARNING/NOT TESTED nel QC).
2. **Autorizzazione**: posso cambiare il visual? → dichiarata per iscritto, e rispettata.

`typography.normalizza_contrasto` produce `autorizzazione` con tre valori:

| valore | significato | cosa fa il motore |
| --- | --- | --- |
| `esplicita` | l'utente (o il file) ha acceso `correzioni_automatiche: true` | misura **e** può correggere: velo, gradiente locale, rinforzo dell'ombra |
| `negata` | `correzioni_automatiche: false` dichiarato | misura e dichiara; **non** aggiunge velo né gradiente, **non** sposta il testo, **non** cambia il colore dichiarato |
| `ereditata` | nessuno ha mai scelto (progetti 3.7.5 e precedenti) | comportamento di sempre: nessun progetto esistente cambia aspetto senza una decisione |

Il valore è conservato accanto al blocco (`_correzioni_dichiarate`) perché un «false»
scritto dal normalizzatore non è una scelta. Il pannello non li rispedisce mai al
salvataggio: li legge da `contrasto_limiti` e li mostra.

## 2. Cosa succede davvero nel fotogramma con `negata`

Dal collaudo (`contrasto.*`, fondo chiaro con p98 a 0,95 — il caso in cui prima nasceva il
velo):

| aspetto | risultato |
| --- | --- |
| velo (`sfondo.attivo`) | `false` |
| gradiente (`gradiente.attivo`) | `false` |
| spostamento (`posizione_scelta`) | `null` |
| colore | quello dichiarato (`#F7F3EA`), non scelto dal motore |
| rapporto misurato | presente e dichiarato (1,07 su soglia 6,08: sotto soglia, e lo dice) |
| `correzioni_applicate` | `[]` |
| ombra | quella **dichiarata** dallo stile, senza rinforzo |
| contorno | quello dichiarato (spento di default) |

L'ombra morbida è l'unico punto che merita una riga in più. È parte dell'identità
tipografica KORA dal 3.7.1 e i progetti esistenti la dichiarano esplicitamente
(`ombra: {attiva: true, opacita: 0.45}` nel Teaser 01). Con le correzioni negate il motore
**non la rafforza** (l'opacità resta quella del file) e **non la accende** se il file dice
`attiva: false`; non la toglie a chi l'aveva, perché sarebbe un cambio d'aspetto imposto.
Con `autorizzazione: negata` il report non la conta come correzione: `correzioni_applicate`
resta vuoto.

## 3. Dove la decisione è scritta

| posto | campo |
| --- | --- |
| piano di composizione (per elemento) | `contrasto {modalita, autorizzazione, correzioni_permesse, colore_dichiarato, rapporto_minimo, nota}` |
| piano di composizione (per scena) | `transizione {dichiarata, applicata_dal_montaggio: false, nota}` |
| piano, sezione fonti | `fonti.transizioni` |
| PEC / API tipografia | `contrasto_limiti.autorizzazione`, `contrasto_limiti.correzioni_dichiarate` |
| pannello (per testo) | `autorizzazione_contrasto` e, campo per campo, `livelli` |
| manifest del render | `transition_applied: false` |
| `reel_spec.limiti()` | `testi_schermo {campi, sinonimi, precedenza, conflitti, contrasto}` e `transizioni {registrate, applicate_dal_montaggio: [], nota}` |

## 4. Transizioni: registrate, non applicate

`transizione` di scena accetta `none`, `cross_dissolve`, `warm_fade`, `cut_on_motion`,
`fade_black`. Il valore viene conservato, mostrato e **non** usato: il montaggio
concatena le scene e applica solo la dissolvenza finale del Reel (nessun `xfade` nel
codice di montaggio: verificato con `grep`). Scrivere `cross_dissolve` è lecito, ma non
produce un cross-fade.

Perché non è stato implementato in questa versione: il consumatore vero è il filtro
`xfade` di FFmpeg, che cambia i tempi del montaggio (ogni transizione accorcia la
sequenza) e quindi la mappatura fra secondi del progetto e frame del video; tocca il
montaggio, la cache dell'anteprima, la dissolvenza finale e il QC. È un lavoro a sé, con
il suo collaudo sui fotogrammi: rinviato e **dichiarato**, non nascosto.

## 5. Campi conservati ma non applicati dal montaggio (dichiarati)

| campo | stato |
| --- | --- |
| `transizione` | registrata, mostrata, non applicata |
| `movimento` di scena | conservato come indicazione editoriale; nessun Ken Burns nel montaggio |
| `inquadratura` | conservata, usata come metadato del piano |
| `scale_in` | reso come dissolvenza con micro-slide (come nella 3.7.0) |
| `correzioni_automatiche: false` | applicato: nessuna correzione, misura dichiarata |
