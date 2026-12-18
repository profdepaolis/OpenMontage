# 3.7.4.3-bis · Unificazione dello stato del progetto e dei motori di composizione

**Fase**: diagnosi. **Non** contiene installer, **non** contiene patch al motore, **non** è stata eseguita alcuna installazione sul Mac dell'utente.
**In attesa**: validazione di ChatGPT sui cinque documenti qui sotto, prima di qualunque release.

| documento | che cosa risponde |
|---|---|
| `01_DIAGNOSI_ARCHITETTURALE.md` | com'è fatto oggi il ciclo di vita del JSON, i due motori di testo, i percorsi di produzione; audit dei 15 punti con `file:riga`; il difetto riprodotto |
| `02_SCHEMA_FONTI_E_PRECEDENZE.md` | quali sono le fonti, chi vince su chi, la regola «esplicito vince» (`false`/`0`/`""`), l'elemento con identità stabile, il Piano Effettivo di Composizione |
| `03_ELENCO_CAUSE.md` | 22 cause con riferimenti al codice, severità e misura |
| `04_MIGRAZIONE_NON_DISTRUTTIVA.md` | backup verificato, inventario, sei classi di unificazione, identità stabile, giornale, rollback, casi limite |
| `05_PIANO_DI_COLLAUDO.md` | 26 prove con soglie numeriche, fixture che conserva i campi legacy, correzioni al pacchetto di collaudo |

---

## Il risultato principale, in tre righe

Il difetto **non è un problema di tipografia**: è la mancanza di un piano effettivo di composizione. L'importazione scrive lo stesso testo in `title_text` **e** in `screen_texts[0]` (`reel_spec.py:848` e `:853`); l'anteprima disegna `title_text` con un vecchio motore parallelo (`cinematic_editor.py:1098-1139` + `_render_subtitle_overlay_png`, 250-321) e poi ridisegna `screen_texts` (`:1141-1180`); la produzione disegna solo `screen_texts` e ignora i titoli (`:620-664`). Da qui la doppia scritta nelle scene 3, 5, 6 **e** la differenza tra anteprima e MP4.

## Come è stato accertato

Il collaudo della 3.7.4.3 è stato rieseguito nella sandbox: **13/13 OK in 97,2 s**, e negli stessi fotogrammi che dichiara corretti ci sono due testi. Prova: `evidenze/fotogrammi/anteprima_scena3_6s.png` (testo tipografico in alto, titolo legacy spaziato a metà altezza, che esce anche dal bordo). Conteggi: **364 / 286 / 169 px** di tinta del titolo legacy nelle scene 3/5/6 dell'anteprima e **0 px** negli stessi istanti del finale MP4.

## Le misure di precedenza (già raccolte)

* lo Studio spegne l'ombra e porta la soglia a 7,0 → il piano effettivo **riaccende l'ombra e riporta 4,5** (il `reel_spec` vince) e dichiara `da: tipografia.globale.contrasto`: **misurato**;
* percorso JSON e percorso interfaccia passano `contrasto_auto` **diverso** (`True` / `False`): **misurato**;
* `dissolvenza_finale_sec: 0` diventa **0,5**: **misurato**;
* il pannello Mixer dichiara la firma «non richiesta» mentre il render la monta: **misurato**;
* la cache si invalida per `title_text` sulla **clip** (che non contiene testo) e non si invalida per `title_text`/`subtitle_text` sull'impronta dei **testi**: **misurato**.

## Che cosa non è stato fatto (per scelta)

* nessuna modifica a `kora_studio/` in questa fase;
* nessun installer, nessun nuovo pacchetto di release;
* nessuna migrazione applicata a progetti reali (solo strategia e strumenti di inventario);
* nessuna chiamata Cartesia: la firma sonora non è stata toccata né rigenerata.

## Che cosa serve per procedere

1. validazione dei cinque documenti (in particolare della struttura del Piano Effettivo di Composizione e delle sei classi di migrazione);
2. indicazione su due decisioni che cambiano il risultato:
   * **titolo legacy diverso** dal primo testo editoriale: si conserva come elemento autonomo (proposta) o si converte in testo editoriale? — la proposta è «conservare» e marcare `da_verificare`;
   * **sottotitoli del parlato**: restano un canale separato con il loro motore (proposta) o diventano elementi tipografici come gli altri?

Con la validazione, la release successiva può essere preparata nell'ordine indicato in `04` §6 (schema → doppio binario diagnostico → migrazione in prova → attivazione → collaudo), senza mai lasciare un progetto in uno stato illeggibile.
