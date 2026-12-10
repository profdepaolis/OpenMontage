# KORA STUDIO LIGHT 3.6.10 — voce Kokoro locale

## Cosa cambia per chi usa KORA

La voce delle scene può essere generata **sul Mac**, senza chiamate esterne e senza
costo per reel. Kokoro è il motore **predefinito**; ElevenLabs resta configurato e
raggiungibile dietro la stessa interfaccia. Se Kokoro non è pronto (file o pesi
mancanti) KORA lo dice e passa alla catena di prima: ElevenLabs, la registrazione
caricata o la voce degli altri motori già presenti.

Scelte chiuse, nessun menu:

| Voce | Valore |
|---|---|
| voce italiana | `im_nicola` |
| variante | `fp32` (circa 0,6× il tempo reale) |
| voce unica per le scene | `stessa_voce = True` |
| pausa tra le frasi | 0,45 s |
| pausa finale | 1,1 s |
| ritornello (payoff) | `im_nicola` + `en-us` |

`VoceKora()` senza argomenti produce il suono approvato: non serve passare `lingue`
né altri parametri.

## Come si incastra con il resto

1. **Stessa interfaccia di ElevenLabs.** Il motore è dichiarato accanto agli altri in
   `kora_studio/agents/voice_director.py` come sorgente `kokoro_local` e viene tentato
   per primo. Il resto del flusso (segmenti, mix, timeline, QC) non cambia.
2. **Un solo testo, quello delle scene.** La voce legge il testo della scena: non
   esiste un campo voce separato che possa divergere dal copione.
3. **Una sola cache.** Le chiavi dei segmenti passano dalla cache audio di v3.3
   (`kora_data/cache/voice_segments/<chiave>.wav`): i tre trattamenti di un payoff
   producono tre impronte e quindi tre file, mai un riuso sbagliato.
4. **Durata del reel.** `produci(durata_reel=...)` accelera entro il limite; oltre il
   limite l'errore `ErroreDurataVoce` viene intercettato nel preflight e mostrato in
   italiano, prima di qualsiasi render.
5. **Impronta completa.** La chiave comprende testo, variante e velocità: cambiare
   variante o velocità non riusa audio vecchio.

## Manifest

Il manifest della voce dichiara `stessa_voce`, `engine`, `voice`, `total_duration`,
`adattamento_durata` e, per ogni segmento, `text`, `lang`, `voice`, `duration`,
`start`, `end`, `pause_after`.

## Lavoro in background

La sintesi gira in background con avanzamento visibile: l'interfaccia resta
utilizzabile e non si blocca (fp32 ≈ 0,6× il tempo reale).

## File che restano fuori dal pacchetto

`kora_tts.py` (33 664 byte) e `test_kora_tts.py` v5 (16 439 byte) sono file locali con
impronta nota. L'aggiornamento li cerca in `kora_tts_voce/`, `~/Downloads/kora_tts_voce/`
e `~/Downloads/`, li copia e ne verifica lo sha256; `./verifica.sh` ripete il controllo
nella sezione 3.6.10. I pesi (~337 MB) non vengono mai scaricati né cancellati
dall'aggiornamento.

Impronte attese:

```
63c1dd56ba9f6b57bf12d935661c8f99dbb310a9ede64182e6b0c871a560e0c9  kora_tts.py
ba9cd94df3e195d62a0fe2085de35e4bbaae81644de439ee846ff3e2d593cb62  test_kora_tts.py
```

## Come si verifica

```bash
python3 test_kora_tts.py     # atteso 66 passati, 0 falliti, anche senza pesi
./verifica.sh                # sezione 3.6.10 · voce Kokoro
```

Il conteggio **66** vale con e senza pesi installati. Se leggi 63 o 64 il file di test
non è la v5: non è un difetto del codice.

## Cosa è stato eseguito davvero, e cosa no

Eseguito in questo ambiente:

- `python3 tools/verifica_kokoro_engine.py` — 25 controlli superati sull'adattatore
  (stub di `kora_tts`, nessun modello reale);
- `pytest tests/kora_studio/test_kokoro_engine.py` — **7 passati, 0 falliti**;
- sottogruppo della suite sulla voce (`-k "voce or voice"`) — 9 passati, 12 falliti
  **per assenza di ffmpeg/ffprobe** in questo ambiente, non per il codice: gli errori
  arrivano da `kora_studio/media_tools.py` («FFmpeg non disponibile nel sistema»,
  «Impossibile analizzare il file multimediale»);
- `bash -n` e una corsa reale di `./verifica.sh`: le cinque righe Kokoro compaiono con
  l'esito corretto (file assenti ⇒ avvisi, non KO).

Non eseguito, perché impossibile qui: il motore Kokoro reale con i pesi, i **66 test
reali** di `test_kora_tts.py`, l'audizione della voce, il render completo su Mac.
Queste prove restano da fare sul tuo computer con i comandi qui sopra.

## Nota editoriale

Kokoro non applica watermark al audio. La dichiarazione «contenuto generato con IA»
su Instagram resta comunque necessaria.
