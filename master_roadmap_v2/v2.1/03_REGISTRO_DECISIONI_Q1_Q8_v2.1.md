# 03 — REGISTRO DELLE DECISIONI Q1–Q8 (APPROVATE)

**Fonte**: mandato di riconciliazione v2.1, firmato dal Product Owner con supervisione di ChatGPT.
Tutte le otto domande di `10_DECISIONI_RESIDUE.md` sono **chiuse**. Non sono più proposte: sono
vincoli di progetto.

---

## 1. Registro

| ID | Decisione approvata | Effetto sul progetto | Dove si applica |
|---|---|---|---|
| **Q1** | Rinominare i preset «Hyperframes» come **preset nativi KORA**; riservare il nome HyperFrames all'**effettivo motore esterno** | l'interfaccia non può più usare «Hyperframes» per i preset; il vocabolario cita il nome del preset o «Animazione KORA»; l'etichetta «HyperFrames» compare **solo** se l'adattatore esterno è attivo e verificato | `05` §5 v2.0 (catalogo), `03` §7 v2.0 (wireframe), `04` §6, GUI |
| **Q2** | Procedere **subito** alla verifica documentale di HyperFrames, **senza installazioni** | è stato eseguito: repo, licenza, versione, requisiti, telemetria, gate G1–G8 (`04`) | `04` |
| **Q3** | **Vietare** la sostituzione della firma istituzionale nel flusso ordinario; nuove firme = **asset indipendenti e versionati** | la promozione ad asset ufficiale non esiste nel flusso normale: approvazione **solo in libreria**; `istituzionale` non è destinazione di scrittura; `approva_variante` va affiancato da una via che **non** promuove, e la promozione resta disattivata | `07` §2 (D1), §3 v2.0; `02` §7; `06` D-T1/D-T2 |
| **Q4** | Transizioni non implementate: **visibili ma disabilitate**, con indicazione «Non ancora disponibile» | nessuna etichetta ingannevole; il controllo resta a schermo, in grigio, con la dicitura esatta; `xfade` non esiste ancora nel codice (`cinematic_editor.py:1079`, `piano_composizione.py:392`) | `06` §3 v2.0 (C5), `02` §9; GUI |
| **Q5** | Time-stretch audio **solo** previa conferma esplicita | il default è audio clip muto; il time-stretch è un'opzione che l'utente attiva e che dichiara fattore e degrado | `06` §2 (C4), `07` §2 (D8) |
| **Q6** | Snapshot della firma **alla creazione del Reel**, preservando i progetti precedenti | il Reel nasce con `firma_snapshot = {id, versione, sha256}`; i Reel esistenti restano in eredità finché non si interviene esplicitamente; nessuna migrazione | `07` §2 (D6), §4; `02` §3.3 |
| **Q7** | Avviso di inutilizzo della firma **solo** nei progetti aperti e nella libreria; **nessuna archiviazione automatica** | niente notifiche globali; l'archivio resta manuale e reversibile (decisione 4/5 confermata) | `07` §2 (D7) |
| **Q8** | Riconciliare **integralmente** le sezioni mancanti, senza omettere requisiti | il documento ufficiale è stato scaricato in byte grezzi e letto per intero (349 righe, §1–§13): B1, B3, B4, D9, D10 acquisiti e riportati | `01` §1–§9; `02` |

## 2. Come cambia il progetto per effetto delle decisioni

| Decisione | Prima (v2.0) | Ora (v2.1) |
|---|---|---|
| Q1 | proposta aperta, con dubbio sul nome | **regola**: preset nativi con nome proprio; «HyperFrames» solo per il motore |
| Q2 | gate G1 aperto, nessuna verifica | verifica eseguita; gate G1–G8 con stato esplicito; **nessun gate decisivo superato** |
| Q3 | «promozione disattivata» proposta | **divieto** nel flusso ordinario; ammessa solo come decisione straordinaria futura |
| Q4 | scelta fra nascondere o avvisare | **visibile e disabilitata**, dicitura obbligatoria |
| Q5 | «solo su conferma» come default proposto | **vincolo**: nessun time-stretch senza conferma |
| Q6 | «alla creazione o alla prima modifica» | **alla creazione**, senza toccare i progetti esistenti |
| Q7 | «progetti aperti» proposta | **progetti aperti + libreria**, niente altro |
| Q8 | buco dichiarato | **chiuso** |

## 3. Le cinque decisioni precedenti restano intatte

1/5 tutte le voci disponibili (Brando, Tiziana comprese) · 2/5 nessun limite rigido, avviso a
3 bozze con costi visibili · 3/5 cambio di predefinita valido **solo per i nuovi Reel** ·
4/5 archiviazione solo manuale e reversibile con segnalazione dopo 30 giorni · 5/5 duplicazione
con time-stretch locale **o** nuova sintesi.
Q6 e Q7 **non le modificano**: le rendono operative (Q6 è il meccanismo dello snapshot previsto
dalla 3/5; Q7 è la lettura restrittiva della 4/5).

## 4. Decisioni residue dopo v2.1

Nessuna delle otto domande è più aperta. Restano **tre questioni tecniche** che non sono
decisioni di prodotto e che appartengono ai gate:

| # | Questione | Chi la chiude |
|---|---|---|
| R1 | supporto di 25 fps e del canale alpha nel motore esterno (G2, G4) | prova autorizzata sul Mac |
| R2 | disponibilità di Node ≥ 22.19 e pre-cache del browser per un funzionamento offline (G1, G7) | prova autorizzata sul Mac |
| R3 | licenza del catalogo blocchi e dei font usati nei template (G8) | verifica documentale aggiuntiva |

Nessuna di queste blocca il Modulo A, l'editor nativo del Modulo B o il Modulo C.
