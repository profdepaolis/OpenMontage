# Collaudo reale su Mac Intel — esito

**Verdetto: APPROVATO PER L'UTILIZZO OPERATIVO.**
KORA Studio **3.7.5** è la baseline stabile verificata sulla tua installazione
macOS Intel, il 19 novembre 2026.

Installazione collaudata: `~/Documents/Kora Studio Light` — aggiornata sul posto
con `aggiorna_kora_3.7.5.sh`, migrazione del progetto `prj_5a32d5e07a` applicata e
approvata. Sul mio lato la prova era stata fatta su un'installazione finta: questo
è il primo collaudo su dati e macchina reali, ed è il collaudo che vale.

## Che cosa è stato verificato

Elencato come me l'hai riferito, senza aggiunte.

| # | verifica | esito |
| --- | --- | --- |
| 1 | installazione e migrazione | riuscite |
| 2 | salvataggio tipografico persistente | sì |
| 3 | doppie scritte | eliminate |
| 4 | posizionamento dei testi | rispettato |
| 5 | logo e payoff | corretti |
| 6 | dissolvenza finale | presente |
| 7 | MP4 finale | 1080×1920, 25 fps, 25 s |
| 8 | firma vocale ufficiale nell'MP4 | presente e correttamente udibile |
| 9 | firma vocale nell'anteprima cinematografica | **assente** — anomalia residua |

I punti 2–6 sono esattamente i difetti che la 3.7.5 doveva chiudere (salvataggio
della tipografia che non tornava, tre campi di testo per la stessa scena, impianto
tipografico diverso fra anteprima e produzione, dissolvenza finale). Sul motore
erano misurati; qui sono confermati sul progetto vero, che è la prova che conta.

## L'anomalia residua

> Firma vocale assente nell'anteprima cinematografica, presente nell'MP4
> definitivo.

**Stato: aperta, non corretta.** Non ho toccato il motore, come da tua
disposizione. Qui sotto la lettura del codice (sola lettura) e il rimedio
operativo che non richiede modifiche.

### Perché può accadere — due cause, entrambe nel codice attuale

La firma sonora entra **solo** nel mix audio di produzione: il job di produzione la
monta in `director.py` (passo «Sound Design & Mix», `firma_per_piano` →
`sonic_signature` → `sound_designer.plan_audio` → `render_mix` →
`audio_mix.wav`, con la scheda `audio_mix.json` accanto).

L'anteprima cinematografica invece **non costruisce audio**: legge il mix che trova
(`director.render_preview` → `audio_state` → `audio_mix.wav`) e lo usa solo se
`audio_state` lo dichiara valido. Se non lo è, l'anteprima è **muta**: non è che
manca solo la firma, manca tutta la colonna sonora.

Da qui due cause possibili, distinguibili in un minuto:

1. **mix vecchio, dichiarato ancora valido.** `audio_signature` (l'impronta con cui
   `audio_state` decide se il mix è aggiornato) copre numero scena, testo parlato,
   sottotitolo, voce, durata, outro — **non** la decisione sulla firma. Un mix
   costruito prima che la firma fosse attiva, con le scene rimaste identiche da
   allora, resta «aggiornato» agli occhi dell'anteprima: l'anteprima suona quel mix,
   che la firma non ce l'ha. La successiva produzione invece ricostruisce il mix e
   la firma la mette: l'MP4 ce l'ha. È lo scenario che spiega **esattamente** il
   sintomo che hai visto.
2. **mix «assente» o «obsoleto»**: anteprima muta del tutto (in questo caso però
   mancherebbe anche la voce, non solo la firma).

### Come distinguerle, senza modificare niente

```bash
cd "$HOME/Documents/Kora Studio Light"
P=prj_5a32d5e07a
D=kora_data/projects/$P
ls -l "$D/audio_mix.wav" "$D/audio_mix.json" "$D/preview/preview_manifest.json" 2>/dev/null
.venv/bin/python - "$D" <<'PY'
import json, sys, pathlib
d = pathlib.Path(sys.argv[1])
for nome in ("audio_mix.json", "preview/preview_manifest.json"):
    f = d / nome
    if not f.is_file():
        print(nome, "→ assente"); continue
    dati = json.loads(f.read_text(encoding="utf-8"))
    chiavi = ["signature", "note", "built_at", "audio_status", "audio_detail",
              "audio_signature", "storyboard_hash", "preview_mp4"]
    print(nome, {k: dati.get(k) for k in chiavi if k in dati})
PY
```

Lettura del risultato:

- `audio_status: "aggiornato"` con `audio_mix.wav` **più vecchio** dell'ultima
  produzione → causa 1;
- `audio_status: "assente"` / `"obsoleto"` / `"sconosciuto"` → causa 2 (anteprima
  muta);
- `audio_status: "aggiornato"` e mix **più recente** della produzione, ma anteprima
  ancora senza firma → terza possibilità, da guardare insieme: allora è la firma a
  non essere richiesta nel piano (`firma_per_piano`: «non richiesta» / «non
  montabile»), e lo si legge nel giornale del job di produzione.

### Rimedio operativo, senza toccare il motore

Dopo una produzione riuscita (che è quella che riscrive il mix con la firma):

1. rigenera l'anteprima **forzando** il ricalcolo (pulsante dell'anteprima, oppure
   `POST /api/projects/prj_5a32d5e07a/preview?force=true` dalla macchina locale);
2. rileggi `preview/preview_manifest.json`: `audio_status` deve dire `aggiornato`
   e `audio_detail` «mix coerente con lo storyboard» — e ora la firma si sente
   anche in anteprima, perché il mix che l'anteprima legge è quello nuovo.

La chiave di cache dell'anteprima include dimensione e data del mix, quindi il
ricalcolo forzato basta: non serve cancellare nulla.

### Correzione candidata per una versione futura — non applicata

Includere la decisione sulla firma (abilitata, `start_sec`, file e sua impronta)
dentro `audio_signature`, così un mix costruito senza firma viene dichiarato
obsoleto e l'anteprima non lo riusa. È una modifica di poche righe in
`director.py`, ma cambia il comportamento dell'anteprima: per la tua disposizione
non entra nella 3.7.5. Va in una versione successiva, con il suo collaudo e il suo
aggiornamento.

## Che cosa non è stato toccato

- motore 3.7.5: **identico** al pacchetto che hai installato (nessuna riga
  modificata dopo il collaudo; il codice `kora_studio/` di questo ramo coincide
  con il commit `96ab6d5`, quello del pacchetto);
- firma sonora ufficiale: non rigenerata, SHA-256
  `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2` invariato;
- nessuna chiamata a Cartesia;
- nessun progetto cancellato, `.env` e credenziali non toccati;
- database: resta alla revisione raggiunta con la tua migrazione approvata.

Il punto di ripristino e le regole per lo sviluppo successivo stanno in
`09_BASELINE_3.7.5_MAC_INTEL.md`.
