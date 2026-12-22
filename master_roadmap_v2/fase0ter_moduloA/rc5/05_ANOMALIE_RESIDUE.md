# RC5 (3.7.5.3) — anomalie residue, limiti e scelte dichiarate

Nessuna voce qui è un PASS mascherato: sono cose **non provate**, provate solo in
parte, o decise e dichiarate.

## 1. Scelte dichiarate che il PO deve conoscere

**A-RC4-10 — il doppio fps resta, dichiarato.** Nel montaggio il fps è applicato
due volte: una per clip (`fps={fps},scale=…`) e una al `concat`
(`concat=n=…,fps={fps}`). Il doppio passaggio **non è stato dimostrato
difettoso**: è un allineamento ridondante, non la causa dei 624 fotogrammi (quella
era la cache che riusava una clip troncata, A-RC4-07). RC5 corregge la causa e
lascia il doppio fps com'è, con questa nota e con un test
(`test_rc5_preservati.py::test_a_rc4_10_il_doppio_fps_resta_dichiarato_e_documentato`)
che impedisce di rimuoverlo «per pulizia» in una release successiva senza una
misura che lo giustifichi.

**La cache si svuota una volta.** Al primo avvio della 3.7.5.3 le clip già in
cache non hanno il contrassegno (`<clip>.meta.json`): sono `non_tracciata` e si
rigenerano una volta sola. È il prezzo della regola «non si presume»: una clip
senza contrassegno non prova di appartenere a questo progetto, a questa sorgente
e a questo FFmpeg.

**Un FFmpeg diverso invalida le clip.** Se il Mac cambia FFmpeg, le clip vengono
rifatte: due binari diversi non producono gli stessi pixel, e riusarle insieme
sarebbe una mescolanza non dichiarata (il manifest dice quale binario ha montato).

**Una clip incompleta ferma il montaggio.** Se il materiale produce meno
fotogrammi di quelli dichiarati, il render si ferma con i numeri in chiaro invece
di consegnare un video più corto del dichiarato. La via di sola diagnosi è
`KORA_ACCETTA_CLIP_INCOMPLETE=1`: prosegue e scrive l'anomalia nel rapporto.

**Le esportazioni non si duplicano.** Una copia di progetto nasce senza export:
`derivati_invalidati.json` dice che cosa è stato lasciato fuori e perché.

## 2. Da eseguire sul Mac Intel (il collaudo è del PO)

| voce | perché non è qui | come si chiude |
|---|---|---|
| montaggio integrale con i materiali veri | Arena non ha il Mac né i media privati | `--fase 4 --db <copia> --progetto … --logo <LOGO KORA.PNG>` |
| firma istituzionale montata | l'asset `d7d6ebae…52b2` non è in questa cartella | la fase 4 lo verifica (R12) appena l'asset è presente |
| ascolto e visione del montaggio | non automatizzabile | il PO guarda il reel prodotto |
| provider reali Gemini/OpenCode | nessuna chiamata esterna consentita qui | la Home mostra gli stati misurati |

## 3. Limiti dell'ambiente di collaudo

* **`ffprobe` non esiste** in questa sandbox: il motore usa PyAV e FFmpeg di
  `imageio-ffmpeg`; ogni prova che dipende dal binario `ffprobe` è `NOT_TESTED`,
  mai `PASS`.
* **Nessun macOS**: le fasi del collaudo che cambiano il sistema (firma del
  bundle, quarantena, `launchctl`) sono dichiarate `NOT_TESTED`.
* I test che interrogano provider AI reali falliscono in questa sandbox per
  assenza di credenziali e rete: la loro condizione è **la stessa della
  baseline** `c774661`, e va letta nel confronto JUnit (blocco F), non nei totali.
