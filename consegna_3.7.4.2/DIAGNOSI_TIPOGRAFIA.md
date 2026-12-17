# Diagnosi — perché il Typography Studio non obbediva (3.7.4.1)

Non un'opinione: ogni punto è stato riprodotto prima di correggere, con
`tools/audit_3742/riproduzione_tipografia.py` sul progetto reale
`Teaser 01 · Il vento`, in un ambiente isolato (`KORA_DATA_DIR` temporanea,
`auto_seed=False`, nessuna rete). Sulla 3.7.4.1 lo script chiudeva **3/5**.

## Difetto 1 — il default copiato nel testo spegneva la scelta manuale

Il montaggio, quando costruisce le scene, copia il contrasto di progetto dentro
**ogni** testo (`kora_studio/reel_spec.py`):

```python
contrasto_voce = dict(contrasto_default)     # {"automatico": True, "rapporto_minimo": 4.5, …}
contrasto_voce.update(voce_testo.get("contrasto") or {})
voce_testo["contrasto"] = contrasto_voce
```

Il risultato, visto sul progetto vero:

```json
"contrasto": {"automatico": true, "rapporto_minimo": 4.5,
              "ombra": {...}, "gradiente": {"opacita": 0.28}, "sfondo": {"attivo": false}}
```

Quel `automatico: true` è un **default**, non una scelta. Ma la risoluzione dello
stile è a livelli (ruolo → testo → progetto → scena → elemento) e l'elemento è
l'ultimo: il default vinceva sulla scelta manuale fatta nel pannello. Misura:

```
POST /api/tipografia/{id}   {"contrasto": {"automatico": false, "colore": "#F7F3EA"}}
POST /api/tipografia/{id}/anteprima   scena 3, fondo chiaro
→ manuale: false · intervento: "velo" · sfondo.attivo: true · colore_hex: "#F7F3EA"
```

Cioè: colore avorio (casualmente uguale all'avorio di marca) e **velo imposto**.
È il rettangolo nero che l'utente vedeva nel video.

**Correzione**: `typography.normalizza_contrasto` non lascia che un
`automatico: true` **senza `colore`** e **senza `correzioni_automatiche`** spenga
una modalità manuale già attiva. Una scelta deliberata dichiara sempre il colore
(anche `null`) o le correzioni, quindi resta governabile.

## Difetto 2 — l'anteprima con override vuoto cancellava lo stile salvato

```
POST /api/tipografia/{id}/anteprima {"override_testo": {}}
```

`{}` è un dizionario: `typography_studio.anteprima` lo applicava, **sostituendo**
lo stile del testo salvato con il vuoto → si tornava al default automatico →
colore perso e scrim rimesso. Misura dopo la correzione:

```
manuale: true · intervento: "ombra" · sfondo.attivo: false · colore_hex: "#FFC400"
```

## Difetto 3 — l'override di scena esisteva ma non si vedeva

`stato()` cercava l'override con la chiave `"3"`, mentre `salva()` lo scrive con
l'identità stabile della scena (`uid:…`). Il pannello mostrava quindi
`override_scena: null` pur dichiarando `provenienza.posizione: "scena"`: nessun
asterisco, nessun modo di capire dove fosse la modifica.

## Difetto 4 — i rinforzi non arrivavano ai pixel

* lo scrim aveva colore e margine **cablati**: i controlli «Colore» e «Margini»
  dello Studio non cambiavano niente;
* con `margine: 0` il velo veniva disegnato a 26 px, con `offset: 0` l'ombra
  tornava a 3 px: `float(x or default)` tratta lo zero come «assente»;
* l'elenco «Strategie ammesse» era informativo: nessun campo da spegnere, e
  infatti in manuale il motore continuava a usare le sue.

## Difetto 5 — il pannello si apriva dove non c'era niente da fare

Il pannello si apriva sempre sulla **scena 1**; su `Teaser 01` le scene 1, 2 e 4
non hanno testi. Risultato: nessun controllo attivo, «Salva solo questo testo»
disabilitato, nessuna anteprima — sembrava rotto. Ora si apre sulla prima scena
con testi.

## Come si vede che è chiuso

| Difetto | Prima | Dopo |
|---|---|---|
| Manuale ignorato | `sfondo.attivo true`, `intervento velo` | `sfondo.attivo false`, `intervento ombra`, colore intatto |
| Override vuoto | colore perso | colore salvato rispettato |
| Override di scena invisibile | `override_scena null` | `{"posizione": "top", "x": 20}` |
| Valori `0` | margine 0 → 26 px | margine 0 → 0 px |
| Pannello sulla scena vuota | scena 1, nessun testo | prima scena con testi |

La riproduzione passa da **3/5** a **8/8**; il confronto anteprima ↔ MP4 misura
`0` pixel scuri sotto il testo in entrambi (contro i 32 della 3.7.4.1).
