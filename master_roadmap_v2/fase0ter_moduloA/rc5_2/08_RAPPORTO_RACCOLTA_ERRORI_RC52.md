# RC5.2 · Rapporto sulla raccolta dei test e sugli errori

## 1. Due conteggi da non confondere

La precedente segnalazione parlava di **131 errori durante la raccolta**. Il log di quel run non è presente nel workspace corrente: non è quindi possibile associarlo uno-a-uno ai nodi dei run seguenti.

I run eseguiti per questa consegna producono invece **166 errori durante la raccolta**. Non li presento come una regressione e non li chiamo “i 131 errori”: sono due evidenze distinte.

| run | ambiente | esito | errori di raccolta | warning | tempo |
|---|---|---:|---:|---:|---:|
| working tree attuale | senza `PYTHONPATH` | exit 2 | 166 | 1 | 3,17 s |
| working tree attuale | con `PYTHONPATH=/home/user/OpenMontage` | exit 2 | 166 | 1 | 3,07 s |
| archivio pulito di `450f482874f50b3c19d3237998d80f17b89f0154` | senza `PYTHONPATH` | exit 2 | 166 | 1 | 9,75 s |
| stesso archivio pulito | con `PYTHONPATH=/tmp/kora-base-450f482` | exit 2 | 166 | 1 | 3,16 s |

La baseline è stata estratta con `git archive 450f482` in una directory temporanea e usa lo stesso virtualenv della working tree. Non è stato usato un reset del working tree.

## 2. Confronto dimostrativo

Per tutti e quattro i run l'elenco ordinato dei 166 nodi di errore è identico. L'hash SHA-256 del join dei nodi è:

```text
6acce461bb4518cf2b32e0f58c1a38b6435240c1e16eda73f21b963be9a2f798
```

Confronti espliciti:

- working tree attuale, senza `PYTHONPATH`, contro baseline `450f482`, senza `PYTHONPATH`: **166 nodi uguali, 0 solo nel working tree, 0 solo nella baseline**;
- working tree attuale con `PYTHONPATH` contro baseline pulita con il proprio `PYTHONPATH`: **166 nodi uguali**;
- i due run della working tree, con e senza `PYTHONPATH`: **166 nodi uguali**;
- i due run della baseline, con e senza `PYTHONPATH`: **166 nodi uguali**.

Pertanto, **nei run correnti tutti i 166 errori sono dimostrati preesistenti al commit base `450f482` in questo ambiente**. Non è una dichiarazione che la suite completa sia verde: la raccolta si interrompe prima dell'esecuzione completa. Non ci sono nuovi nodi di errore attribuibili al diff RC5.2 in questo confronto.

La distribuzione è 47 nodi sotto `consegna_3.7.4/pacchetto` e 119 sotto `tests/`.

## 3. Cause lette nei log correnti

La classificazione seguente deriva dalle ultime righe `E ...` di ciascun blocco di errore; non include tracebacks o messaggi grezzi nel pacchetto.

| causa letta | nodi |
|---|---:|
| modulo `kora_studio.agents` non trovato | 84 |
| `jsonschema` non installato | 39 |
| import di un nome da `kora_studio` non riuscito | 19 |
| modulo `kora_studio.core` non trovato | 13 |
| modulo `kora_studio.ai_engine` non trovato | 4 |
| modulo `kora_studio.api` non trovato | 2 |
| modulo `kora_studio.concept_text` non trovato | 2 |
| eseguibile `ffmpeg` non trovato | 3 |
| **totale** | **166** |

La presenza di copie in `consegna_3.7.4/pacchetto` spiega una parte degli import: il rapporto non trasforma questa osservazione in una correzione non autorizzata né in una nuova release.

## 4. Attribuzione richiesta

| evidenza | dimostrati preesistenti | ancora da attribuire / non determinabile |
|---|---:|---:|
| 166 errori dei run correnti | **166**, per uguaglianza nodo per nodo con la baseline `450f482` | 0 nuovi nodi rispetto alla baseline |
| 131 errori del precedente run | non determinabile: log originale assente | **131 per mappatura storica**; non si dichiara che siano regressioni né che siano già risolti |

Il file strutturato `evidenze/08_RACCOLTA_ERRORI_RC52.json` contiene i nodi, le categorie e gli hash dei quattro run, senza tracebacks. Se il log storico dei 131 errori sarà fornito, la mappatura verrà fatta per identità di test, non per somiglianza del conto.
