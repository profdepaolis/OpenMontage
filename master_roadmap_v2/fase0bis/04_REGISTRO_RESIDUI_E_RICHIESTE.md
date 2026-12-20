# FASE 0-bis — Registro dei residui e richieste al PO

**Documento**: 04 di 07 · **Data**: 20 dicembre 2026
**Regola**: ciò che non è chiuso si dichiara, con la prova e con la richiesta. Nessun residuo
viene etichettato come «fatto».

---

## R1 — I consumatori backend non sono ancora ricablabi sul contratto unico (aperto)

**Fatto misurato.** `firma_resolver` è l'unico contratto di risoluzione, ma nel percorso di
produzione i consumatori leggono ancora la via storica:

```
kora_studio/agents/director.py:1625   decisione = _firma.decisione(proj or {})
kora_studio/agents/director.py:1640   risoluzione = sonic_signature.risolvi_per_reel(config, client=None)
kora_studio/agents/mixer.py:276       risoluzione = sonic_signature.risolvi_per_reel(firma_cfg, client=None)
kora_studio/agents/mixer.py:397       decisione_firma = _firma.decisione(progetto)
```

Prova: `grep -rln "firma_resolver" --include=*.py kora_studio tools` restituisce **un solo**
file fuori da `kora_studio/core/`: `kora_studio/agents/sonic_signature.py` (l'adattatore
introdotto qui). Nessuno fra mixer, director, piano di composizione, anteprima, render e QC
importa il resolver.

**Perché non è chiuso in Fase 0-bis.** Ricablare quei sei punti cambia il comportamento di
Reel già prodotti e richiede una revisione dei loro output (mixer, anteprima, render e QC
dipendono dai nomi dei campi di `risolvi_per_reel`). Sarebbe un modulo, non una correzione
chirurgica, e il mandato vieta di allargare il perimetro senza autorizzazione.

**Cosa serve.** Autorizzazione esplicita del PO a un modulo successivo («Fase 0-ter —
ricablaggio consumatori») con: (a) mappa campo-per-campo fra `risolvi_per_reel` e `risolvi`,
(b) collaudo differenziale sui tre Reel in copia isolata, (c) rollback documentato.

**Cosa è garantito oggi.** Nessun consumatore può più **promuovere** o **sostituire** la
firma: l'unico percorso che lo faceva (`approva_variante` + endpoint) è neutralizzato, e
`carica_esterno` rifiuta sull'istituzionale.

---

## R2 — Il bundle frontend compilato contiene il testo vecchio (aperto, di sola build)

`kora_studio/frontend/out/_next/static/chunks/203vpwe29_j-u.js` contiene ancora
«ufficiale_precedente_». Il sorgente (`VoiceDirectorPanel.tsx`) è corretto; il bundle è un
artefatto compilato e ricompilarlo richiede `npm` e un giro di build, vietati in questa fase.

**Cosa serve.** Ricompilazione al prossimo aggiornamento autorizzato dell'installazione.
Nel frattempo il messaggio sbagliato **non** produce effetti: l'endpoint non promuove più,
quindi l'avviso «Firma ufficiale sostituita» non può più essere emesso dal backend nuovo.

---

## R3 — `tools/collaudo_teaser_originale.py` verrà bloccato sulla copia isolata (aperto)

Lo strumento importa una firma sopra l'asset ufficiale:

```
tools/collaudo_teaser_originale.py:210   sonic_signature.carica_esterno(percorso_firma, base=base)
```

Con la nuova guardia, se l'asset ufficiale della copia è l'istituzionale, la chiamata
risponde `ok: False` / `bloccato_da: "fase0bis/Q3"`.

**Perché è corretto che sia così.** Sulla copia isolata l'asset è l'istituzionale: uno
strumento di collaudo non deve poterlo sostituire in silenzio. Se il collaudo richiede
davvero una firma diversa, la strada è aggiungere la firma alla libreria e sceglierla nel
progetto — non sovrascrivere l'ufficiale.

**Cosa serve.** Decisione del PO: (a) lasciare lo strumento come è e usarlo con una firma di
libreria, oppure (b) autorizzare una modifica allo strumento che passi
`consenti_sostituzione_ufficiale=True` in modo esplicito e tracciato. Nessuna delle due è
stata fatta qui.

---

## R4 — `posizione` testuale non è proiettata in geometria (chiuso come scelta, annotato)

`posizione` (`bottom`, `center`, …) resta `stile.posizione`, come nella SPEC; `geometria.x/y`
restano valori propri. Nessun consumatore legge oggi il contratto canonico; `verso_legacy`
riporta `posizione` in forma piatta, quindi chi legge `testo["posizione"]` continua a
funzionare tramite l'adattatore.

**Azione futura.** Quando i consumatori adotteranno il contratto (R1), dovranno leggere
`stile.posizione` o passare da `verso_legacy`. Non è un difetto: è un punto da non
dimenticare.

---

## R5 — Anomalie d'ambiente della suite completa (preesistenti, non introdotte qui)

La suite completa in questo ambiente riporta **165 FAIL** e **20 ERROR** identici nella
Fase 0 e nella Fase 0-bis. Cause note e misurate: `node` assente (≈95 collaudi), FFmpeg
assente o incompleto (≈30), fixture `mare policoro.mp4` non disponibile (≈24), `fc-list`
assente (7), più 7 errori di raccolta preesistenti (`tests/contracts/*`, `tests/qa/test_0{4,5,6,8}*`,
`tests/tools/test_explicit_route_open_model.py`).

Nessuno di questi collaudi è conteggiato come PASS, e nessuno è peggiorato: il confronto è
per identità di collaudo nel documento 03.

---

## Domande al PO (una sola decisione richiesta)

1. **R1**: autorizzi un modulo successivo per ricablare i consumatori sul contratto unico,
   con collaudo differenziale sui tre Reel in copia isolata?
2. **R3**: lo strumento di collaudo teaser va lasciato com'è o va modificato per dichiarare
   esplicitamente la sostituzione?
3. Confermi che le correzioni documentali della Fase 0 (data 20 dicembre 2026, macOS 15.8.1,
   piano senza switch Git) si applicano anche ai documenti già depositati, o preferisci un
   addendum separato nel Drive?
