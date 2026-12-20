# 05 — PIANO DEFINITIVO DELLE DIPENDENZE E DELLE FASI

**Nessun impegno temporale.** Complessità relative: **B** bassa · **M** media · **A** alta.
Le etichette 3.7.5.3 / 3.7.6 / 3.7.7 / 3.8.0 restano **indicative** (master §10).

---

## 1. Grafo delle dipendenze

```
                    ┌──────────────────────── FASE 0 — fondamenta ────────────────────────┐
                    │ F0.1 impronta per nodo + manifest di export      (A2/A.4)   M        │
                    │ F0.2 resolver unico firma id→versione→hash       (D10)     M        │
                    │ F0.3 timeline unica come modello condiviso       (C8/B7)   M        │
                    │ F0.4 schema element testuale + contratti v2      (B8)      M        │
                    └───────────────┬───────────────────┬──────────────────┬─────────────┘
                                    │                   │                  │
                      ┌─────────────▼──────┐  ┌─────────▼───────┐  ┌───────▼──────────┐
                      │ FASE 1 — MODULO A  │  │ FASE 2 — MOD. B │  │ FASE 3 — MOD. C  │
                      │ A1,A2,A3,A4,A5     │  │ B2,B3,B4,B5,B7  │  │ C1,C2,C3,C4      │
                      │ complessità M      │  │ B8,B9,B6,B11    │  │ C5,C6,C7,C8      │
                      └─────────┬──────────┘  └────────┬────────┘  └───────┬──────────┘
                                │                      │                    │
                                │        ┌─────────────▼────────────────────▼──────┐
                                └───────►│ FASE 4 — MODULO D (3.8.0)                │
                                         │ D2,D3,D4,D5,D6,D7,D8,D9,D1               │
                                         │ complessità M (rischio A sulla protezione)│
                                         └──────────────────────────────────────────┘

  TRASVERSALE, sempre: B10/R-T1…R-T3 (tre Reel intatti) · §9 collaudi · §10 consegne
  FACOLTATIVA E SUBORDINATA AI GATE: adattatore HyperFrames (G1–G8) — non blocca nulla
```

## 2. Regole di precedenza

1. **F0 prima di tutto**: senza impronta per nodo (F0.1) ogni modulo invalida l'intero progetto;
   senza resolver (F0.2) D resta decorativo; senza timeline (F0.3) B e C divergono.
2. **B non dipende da C per esistere**, ma il *timing assoluto* (B7) richiede il modello di F0.3.
3. **C dipende da F0.3** e dal raccordo firma di D per la durata/coda (D9).
4. **D per ultimo**, ma **F0.2 prima di tutto D**: la protezione non si progetta dopo la sintesi.
5. **HyperFrames in nessuna fase, finché i gate non sono superati**; se superati, entra solo come
   adattatore opzionale dentro B9, spendibile e revocabile con un interruttore.

## 3. Fasi, consegne e milestone verificabili

| Fase | Contenuto | Complessità | Milestone verificabile (prova) |
|---|---|---|---|
| **F0** | F0.1 impronta per nodo + export manifest; F0.2 resolver unico; F0.3 timeline modello; F0.4 schema `kora-composizione/2` | M | un cambio di testo invalida solo il nodo testo; un `firma_id` assente produce blocco; la durata di scena ha una sola fonte |
| **F1** — Modulo A | aree A1–A5 e codici A.1–A.8, B.1 | M | A-T1…A-T10 verdi; manifest verifica sé stesso; health espone l'interprete; tre Reel invariati |
| **F2** — Modulo B | editor (B2), stili (B3), motion nativo (B4), template (B5), timing (B7), contratto (B8), adattatori/equivalenza (B9), Template Director opzionale (B6) | A | B-T1…B-T15 verdi; «+ testo» apre l'editor; un elemento = un solo layer nel comando FFmpeg |
| **F3** — Modulo C | adattamento (C1), inquadratura (C2), trim (C3), movimento (C4), **transizioni reali** (C5), qualità (C6), provenienza (C7), timeline visibile (C8) | A | C-T1…C-T9 verdi; `xfade` presente; anteprima = master sui frame di giunzione |
| **F4** — Modulo D | percorso (D2), voci (D3), bozze/costi (D4), libreria (D5), snapshot (D6), archivio (D7), duplicazione (D8), Mixer (D9), protezione (D1) | M (rischio A) | D-T1…D-T15 verdi; hash dell'istituzionale invariato in ogni prova |
| **G** — gate HyperFrames | G1–G8 | M | solo su autorizzazione separata; esito PASS/FAIL per ogni gate |

## 4. Accorpamenti ammessi e sconsigliati

| Accorpamento | Verdetto | Motivo |
|---|---|---|
| A + ritocchi di GUI senza nuovi effetti | **consigliato** | riduce la frammentazione; il master lo prevede (§10) |
| editor testuale di base **prima** di qualunque motore avanzato | **obbligatorio** | lo dice il master (§10): il difetto sentito è l'editor, non il motore |
| B e C in un'unica consegna | **sconsigliato** | due motori di invalidazione diversi (testo e video) in un solo collaudo |
| D insieme a C | **sconsigliato** | D ha il rischio più alto (protocollo firma) e va isolato per poter fare rollback |
| HyperFrames dentro B | **ammesso solo come adattatore spento** | nessuna dipendenza obbligatoria (B13) |

## 5. Requisiti di consegna (per ogni fase autorizzata)

1. branch creato **dal tag stabile**; 2. build frontend inclusa; 3. pacchetto coerente con il
commit; 4. `SHA256SUMS` + manifest con conteggio atteso; 5. prova sull'archivio **esatto**;
6. fixture e strumenti di collaudo; 7. preflight non distruttivo; 8. backup **bloccante** di
codice e dati con DB coerente; 9. sostituzione conservativa sulla stessa installazione, `.venv`,
asset, dati e credenziali preservati; 10. nessun rinnovo di dipendenze; 11. rollback sicuro e
documentato; 12. dry-run delle migrazioni per singolo progetto con journal; 13. nuova baseline
**solo** dopo collaudo Mac e accettazione esplicita del PO.

## 6. Risorse e costi (stimabili solo in forma relativa)

| Voce | Stima | Nota |
|---|---|---|
| Sviluppo F0–F4 | complessità M/A come in §3 | nessuna data: dipende dalle autorizzazioni |
| Spazio disco | trascurabile per A/B; **rilevante** per C se si conservano anteprime multiple | da definire in fase di progetto esecutivo |
| Chiamate TTS | **zero** senza conferma esplicita (D2/D4) | costo mostrato prima |
| HyperFrames | spazio per Node 22 + Chromium (~centinaia di MB), RAM ~256 MB per worker | solo dopo i gate |

## 7. Cosa non è deciso

Ordine di rilascio definitivo, numeri di versione, calendario, numero di consegne e scelta di
accorpare A con i ritocchi di GUI: sono decisioni del PO, da prendere **dopo** l'autorizzazione
della fase 0, non ora.
