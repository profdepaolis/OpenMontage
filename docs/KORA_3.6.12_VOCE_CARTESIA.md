# KORA STUDIO LIGHT 3.6.12 — voce Cartesia e controllo reale della voce

## Il problema che ha aperto questa versione

1. La voce generata da **Edge** suona sintetica.
2. Scegliendo una voce **maschile** l'audio prodotto risultava **femminile**.
3. Serve più controllo sul risultato della voce fuori campo.

La causa del punto 2 è nel codice, non nell'orecchio: dalla 3.6.10 **Kokoro è il
motore predefinito** e usa una sola voce italiana, `im_nicola` (maschile) per
qualunque profilo scelto — quindi una richiesta femminile riceveva una voce
maschile. Ora non può più succedere: vedi «Controllo del genere».

## Cosa cambia

### 1. Cartesia (Sonic) come sorgente vocale
- provider nuovo nel catalogo: **Cartesia Voice API**, endpoint `https://api.cartesia.ai`,
  modelli `sonic-3` (predefinito) e `sonic-2`, costo dichiarato 0,05 €/1000 caratteri;
- chiave: **Provider AI → Cartesia Voice API** (viene salvata cifrata come le altre)
  oppure variabile d'ambiente `CARTESIA_API_KEY`;
- voce italiana predefinita, quella che hai indicato:
  `c8403b5c-6465-4396-9065-a440d376528a`;
- nel turnaround di produzione Cartesia sta **dopo** ElevenLabs e **prima** di Piper ed
  Edge: se la chiave c'è, Edge non viene più usato;
- costo controllato dal Cost Guard come le altre sorgenti a pagamento;
- il manifest dei segmenti dichiara `cartesia_voice`, quindi un cambio di voce
  invalida la cache e non riusa audio vecchio.

### 2. Controllo del genere (mai più voce sbagliata)
- Kokoro dichiara il genere della sua voce: `im_nicola` maschile, `if_sara` femminile.
- Se il profilo scelto è **femminile** (Tiziana) e Kokoro è configurato con voce
  maschile, Kokoro **viene saltato**, con il motivo scritto nei log e nel messaggio:
  si passa a ElevenLabs o Cartesia. Nessuna sostituzione silenziosa.
- Vale anche per Cartesia: se la voce configurata è di genere diverso da quello del
  profilo (`KORA_CARTESIA_VOICE_GENERE`), non viene usata.
- Anche l'**anteprima** («Ascolta») segue le stesse regole e non pesca più un campione
  d'archivio di genere diverso.

### 3. Motore vocale scelto da te, non dalla catena
```bash
export KORA_TTS_ENGINE=cartesia     # oppure: kokoro | elevenlabs
```
Con `KORA_TTS_ENGINE` impostato, gli altri motori vengono saltati: è il modo per
togliere Edge di mezzo in modo definitivo.

### 4. Variabili utili (tutte opzionali)
| Variabile | Effetto |
|---|---|
| `CARTESIA_API_KEY` | chiave senza passare dall'interfaccia |
| `KORA_CARTESIA_MODEL` | `sonic-3` (default) o `sonic-2` |
| `KORA_CARTESIA_VOICE_ID` | voce per tutti i profili |
| `KORA_CARTESIA_VOICE_TIZIANA` | voce femminile solo per Tiziana (idem `_BRANDO`, `_FELICE`) |
| `KORA_CARTESIA_VOICE_GENERE` | genere dichiarato della voce (es. `feminine`) |
| `KORA_CARTESIA_VOICE_GENERE_TIZIANA` | genere per un singolo profilo |
| `KORA_TTS_ENGINE` | `kokoro` / `elevenlabs` / `cartesia` |
| `KORA_TTS_VOICE=if_sara` | Kokoro femminile italiano, se lo si vuole |

## Come si prova

```bash
cd "$HOME/Documents/Kora Studio Light 3.6.9"
python3 -m pytest tests/kora_studio/test_cartesia_tts.py tests/kora_studio/test_kokoro_engine.py -q
./verifica.sh | grep -i cartesia
```

Nell'app: **Provider AI → Cartesia Voice API**, incolla la chiave, salva; poi
**Ascolta** sul profilo scelto e genera un reel.

## 3.6.12 — la voce predefinita è maschile, e la chiave si prova dall'app

- La voce `c8403b5c…` è **maschile**: è dichiarata tale nel codice, quindi un profilo
  femminile (Tiziana) **non la usa**. Per una voce femminile serve
  `KORA_CARTESIA_VOICE_TIZIANA` (id di una voce femminile) e
  `KORA_CARTESIA_VOICE_GENERE_TIZIANA=feminine`.
- In **Provider AI → Cartesia Voice API** il pulsante di verifica ora fa una **chiamata
  vera**: sintetizza 30 caratteri e conferma che torni audio. Se la chiave è sbagliata
  dice 401/403, non un generico errore.
- 13 test automatici su Cartesia (più 7 su Kokoro) coprono payload, voci per profilo,
  genere, errori HTTP.

## Cosa è verificato e cosa no (da leggere)

Verificato in questo ambiente, senza rete:
- 11 test su payload, intestazioni, voci per profilo, errori HTTP, costo (tutti passati);
- 7 test Kokoro (tutti passati);
- inventario motori: 13 voci separate, Cartesia presente e dichiarata «chiave non
  configurata» quando la chiave manca.

**Non verificato**: nessuna chiamata reale a `api.cartesia.ai` è stata eseguita da qui
(la rete di questo ambiente non la raggiunge) e nessun audio Cartesia è stato ascoltato.
Endpoint, intestazioni (`X-API-Key`, `Cartesia-Version`) e corpo della richiesta seguono
la documentazione pubblica; la prima chiamata vera va fatta sul tuo Mac con la chiave.
Se la risposta fosse un errore, il messaggio arriva in chiaro nella produzione e la
catena prosegue: non resta senza voce.

## Nota sui costi

Cartesia si paga a caratteri. Un reel da ~450 caratteri costa pochi centesimi, ma il
Cost Guard blocca comunque la chiamata se il budget autorizzato non copre la stima.
