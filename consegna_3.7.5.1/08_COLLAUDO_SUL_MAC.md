# Collaudo sul Mac — da eseguire dopo la tua autorizzazione

**Stato: non eseguito.** Questo documento è la checklist, non un esito. La 3.7.5.1 è
pronta per il collaudo: non è «approvata per l'uso operativo» finché questi passi non sono
stati fatti sulla tua macchina e i risultati non sono stati confrontati con la baseline
`v3.7.5-mac-intel-baseline`.

Condizioni, come da tue regole: nessuna installazione automatica, nessuna chiamata a
Cartesia, nessuna modifica ai progetti esistenti, firma sonora non rigenerata.

## 0. Punto di ripristino (prima di tutto)

```
cd ~/Documents/"Kora Studio Light"
ls -la backups/                     # il backup del ciclo 3.7.5 deve esserci ed essere integro
git -C <cartella-sorgente> tag -l "v3.7.5*"   # il tag della baseline non deve essere stato mosso
```

Se il tag `v3.7.5-mac-intel-baseline` non è dove deve essere, mi fermo e te lo dico: è il
punto di ritorno condiviso.

## 1. Verifica, senza applicare

```
./aggiorna_kora_3.7.5.sh --verifica
```

Atteso: `VERSIONE` letta, firma sonora trovata con SHA-256 `d7d6ebae…52b2`, nessuna
scrittura. Se la firma non corrisponde, **si ferma**: non è un avviso da ignorare.

## 2. Backup verificato

```
./aggiorna_kora_3.7.5.sh --backup
```

Atteso: archivio creato e verificato (conteggio file e hash), percorso stampato.

## 3. Progetto nuovo, non i tuoi

Il collaudo va fatto su un progetto **nuovo** (o su una copia), non su Teaser 01 o
Teaser 02 reali. Il file di prova è quello usato qui: cinque scene, scena 2 `bottom`/73,
scena 4 `top`/80, oro `#B59A62` sulla scena 2, `correzioni_automatiche: false` sulla 4.
Si importa da `Progetti → Importa da JSON` (o dall'API `POST /api/reel/importa`).

## 4. Che cosa guardare, e con quali valori

| punto | atteso | come si vede |
| --- | --- | --- |
| scena 2 | `bottom`, 73 px, oro `#B59A62`, Space Grotesk, spaziatura 2, opacità 1,0 | pannello Tipografia → provenienza: `dimensione ← dal JSON, testo` |
| scena 4 | `top`, 80 px, avorio, Playfair, spaziatura 3, opacità 0,9 | idem |
| provenienza | ogni campo dichiarato dal file mostra **«dal JSON»**; una modifica manuale mostra «scelto» | riga «Provenienza dei valori» |
| modifica manuale | cambia un valore nel pannello dopo l'importazione (es. 73 → 58): deve vincere e restare dopo il salvataggio e dopo un riavvio | pannello, poi riapri il progetto |
| contrasto negato | scena 4: nessun rettangolo, nessun gradiente, nessuno spostamento; il pannello dice «correzioni automatiche SPENTE» | anteprima cinematic |
| transizioni | il piano le elenca ma dichiara `applicata_dal_montaggio: false`; il video **non** ha cross-fade fra le scene | piano / relazione |
| doppie scritte | ogni scritta una volta sola | anteprima e MP4 |
| Teaser 01 | nessun cambiamento d'aspetto: stesse dimensioni, posizioni, colori di prima | confronto con la baseline |
| firma sonora | invariata, 2,586 s, SHA-256 `d7d6ebae…52b2` | `aggiorna_kora_3.7.5.sh --collaudo` |

## 5. Confronto anteprima ↔ MP4 (qui impossibile, sul Mac è obbligatorio)

`ffmpeg` non è disponibile nell'ambiente in cui è stata sviluppata questa versione, quindi
il confronto sui fotogrammi **non è stato fatto**. Sul Mac:

```
# fotogramma del video alla scena 2 (bottom, 73 px) e alla scena 4 (top, 80 px)
ffmpeg -ss 7.0  -i export.mp4 -frames:v 1 /tmp/scena2.png
ffmpeg -ss 19.0 -i export.mp4 -frames:v 1 /tmp/scena4.png
```

Atteso: le due scritte stanno dove il pannello dice, alla dimensione dichiarata, nel
colore dichiarato; sulla scena 4 nessun velo e nessun gradiente. Se il video mostra
`center`/60, il difetto non è chiuso: fermarsi e riportare.

## 6. Suite completa, con confronto alla baseline

```
python -m pytest tests/kora_studio -q
```

Il confronto da fare è **per nome di test**, non per numero: alcune prove dipendono da
`ffmpeg` e da asset che sul Mac ci sono e qui no. I risultati di questo ambiente sono in
`06_suite_e_limiti.md`; i test nuovi sono
`tests/kora_studio/test_v3751_import_tipografia.py` (18 prove).

## 7. Se qualcosa non torna

Non applicare la migrazione. Il rollback è la baseline:

```
git -C <cartella-sorgente> checkout v3.7.5-mac-intel-baseline
./aggiorna_kora_3.7.5.sh --rollback        # ripristina l'installazione dal backup verificato
```

Mandami: il file JSON usato, l'esito dell'importazione (la risposta con `avvisi` e
`riepilogo`), il pannello Tipografia della scena 2 e della 4, e i due fotogrammi. Con
questi quattro pezzi posso dire dove si è rotto, senza indovinare.
