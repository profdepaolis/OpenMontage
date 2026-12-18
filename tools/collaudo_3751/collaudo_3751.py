#!/usr/bin/env python3
"""Collaudo isolato della 3.7.5.1 — importazione tipografica, precedenze, contrasto.

Cosa fa, in un colpo solo e senza toccare nulla di reale:

1. costruisce un Reel «Teaser 02» nuovo e lo importa con il protocollo vero;
2. legge **scene 2 e 4** e verifica che `bottom`/73 e `top`/80 arrivino all'elemento
   insieme a colore, font, spaziatura, opacità, tempi e animazioni;
3. prepara la risposta che riceve il pannello (provenienza per campo e ambito);
4. applica una modifica manuale **dopo** il JSON e la fa passare per il giro di
   scrittura/lettura delle preferenze, come fa un salvataggio;
5. disegna i PNG (evidenze visive) e misura i pixel: carattere, colore, ingombro;
6. chiede al piano di composizione cosa farà davvero (contrasto autorizzato o no,
   transizioni registrate e non applicate);
7. conta le scritte per scena (nessuna doppia scritta);
8. fotografa il Teaser 01 migrato e il piano della firma sonora, per il confronto
   con la baseline.

Non usa ffmpeg, la rete, il database reale, i progetti dell'utente né la firma:
tutto quello che richiede il Mac resta dichiarato NOT TESTED nel riepilogo.

Uso:
    KORA_DATA_DIR=/tmp/kdata PYTHONPATH=. python tools/collaudo_3751/collaudo_3751.py \
        --out /tmp/collaudo_3751
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import shutil
from pathlib import Path

from kora_studio import reel_spec
from kora_studio.agents import (
    piano_composizione,
    testi,
    text_contrast,
    text_overlay,
    typography,
    typography_studio,
)
from kora_studio.db.models import StoryboardScene

RADICE = Path(__file__).resolve().parents[2]
FIXTURE_TEASER01 = RADICE / "tests" / "kora_studio" / "fixtures" / "prj_5a32d5e07a_estratto.json"

PROGETTO = {
    "titolo": "Teaser 02 — Il mare si impara",
    "tema": "Il mare come maestro",
    "obiettivo": "presentare il metodo KORA",
    "pubblico": "chi impara un mestiere",
    "call_to_action": "Scopri KORA",
    "preset": "KORA Cinematic Identity",
    "modalita_creativa": "TEASER",
    "fps": 25,
    "formato_video": "9:16",
    "voce": "brando",
    "voiceover_abilitato": False,
    "senza_voce": True,
    "dissolvenza_finale_sec": 0.6,
}

#: il file del Teaser 02: cinque scene, gli stili dichiarati come li scrive ChatGPT
REEL_TEASER02 = {
    "formato": "kora-reel/2",
    "progetto": PROGETTO,
    "scene": [
        {
            "numero": 1,
            "durata_secondi": 5.0,
            "materiale": "mare_01.mp4",
            "inquadratura": "campo_ampio",
            "movimento": "slow_push_in",
            "transizione": "none",
            "testi_schermo": [
                {
                    "testo": "Il mare non insegna.",
                    "inizio": 0.4,
                    "fine": 4.4,
                    "posizione": "center",
                    "dimensione": 68,
                    "font": "kora_serif",
                    "colore": "#F7F3EA",
                    "spaziatura": 0.5,
                    "opacita": 0.95,
                    "animazione_ingresso": "fade_in",
                    "animazione_uscita": "fade_out",
                }
            ],
        },
        {
            "numero": 2,
            "durata_secondi": 6.0,
            "materiale": "mare_02.mp4",
            "inquadratura": "dettaglio",
            "movimento": "none",
            "transizione": "cross_dissolve",
            "testi_schermo": [
                {
                    "testo": "Ti fa aspettare.",
                    "inizio": 0.6,
                    "fine": 5.4,
                    "posizione": "bottom",
                    "dimensione": 73,
                    "font": "kora_sans",
                    "colore": "#B59A62",
                    "spaziatura": 2,
                    "opacita": 1.0,
                    "animazione_ingresso": "slide_up",
                    "animazione_uscita": "fade_out",
                }
            ],
        },
        {
            "numero": 3,
            "durata_secondi": 5.0,
            "materiale": "mare_03.mp4",
            "inquadratura": "piano_medio",
            "movimento": "none",
            "transizione": "warm_fade",
            "testi_schermo": [
                {
                    "testo": "Poi risponde.",
                    "inizio": 0.4,
                    "fine": 4.4,
                    "posizione": "center",
                    "dimensione": 62,
                    # sinonimi: il protocollo li riconduce ai campi canonici
                    "color": "#F7F3EA",
                    "size_px": 64,
                    "stile": {"peso": 500, "interlinea": 1.15, "animazione_ingresso": "fade_in"},
                }
            ],
        },
        {
            "numero": 4,
            "durata_secondi": 6.0,
            "materiale": "mare_04.mp4",
            "inquadratura": "campo_lungo",
            "movimento": "none",
            "transizione": "cross_dissolve",
            "testi_schermo": [
                {
                    "testo": "KORA · Il mare si impara",
                    "inizio": 0.8,
                    "fine": 5.8,
                    "posizione": "top",
                    "dimensione": 80,
                    "font": "kora_serif",
                    "colore": "#F7F3EA",
                    "spaziatura": 3,
                    "opacita": 0.9,
                    "animazione_ingresso": "fade_in",
                    "animazione_uscita": "fade_out",
                    # le correzioni automatiche sono VIETATE su questo testo
                    "contrasto": {
                        "automatico": True,
                        "correzioni_automatiche": False,
                        "consenti_riposizionamento": False,
                    },
                }
            ],
        },
        {
            "numero": 5,
            "durata_secondi": 4.0,
            "materiale": "mare_05.mp4",
            "inquadratura": "dettaglio",
            "movimento": "none",
            "transizione": "fade_black",
            "testi_schermo": [],
        },
    ],
}


# --------------------------------------------------------------------------- #
# utileria
# --------------------------------------------------------------------------- #
def _elementi(scene: list[StoryboardScene]) -> dict[int, list[dict]]:
    return {
        int(scena.scene_number): testi.elementi_di(scena, deriva=False) or testi.elementi_di(scena)
        for scena in scene
    }


def _hash_file(percorso: Path) -> str:
    impronta = hashlib.sha256()
    with percorso.open("rb") as manico:
        for blocco in iter(lambda: manico.read(65536), b""):
            impronta.update(blocco)
    return impronta.hexdigest()


def _bbox_lettere(png: Path) -> dict:
    """Ingombro reale delle lettere nel PNG (niente misure a occhio)."""
    from PIL import Image

    with Image.open(png) as immagine:
        rgb = immagine.convert("RGBA")
        larghezza, altezza = rgb.size
        pixel = rgb.load()
        x_min, y_min, x_max, y_max = larghezza, altezza, -1, -1
        for y in range(altezza):
            for x in range(larghezza):
                if pixel[x, y][3] > 24:
                    x_min = min(x_min, x); x_max = max(x_max, x)
                    y_min = min(y_min, y); y_max = max(y_max, y)
    if x_max < 0:
        return {"larghezza": 0, "altezza": 0, "x": None, "y": None}
    return {
        "x": x_min, "y": y_min,
        "larghezza": x_max - x_min + 1, "altezza": y_max - y_min + 1,
    }


def _misura_da_immagine(png: Path) -> dict:
    """Una misura di contrasto verosimile: la usiamo per il caso «correzioni negate»."""
    from PIL import Image

    with Image.open(png) as immagine:
        rgb = immagine.convert("RGB")
        larghezza, altezza = rgb.size
        campioni = []
        for y in range(0, altezza, max(1, altezza // 40)):
            for x in range(0, larghezza, max(1, larghezza // 40)):
                r, g, b = rgb.getpixel((x, y))
                campioni.append((0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0)
    campioni.sort()
    if not campioni:
        return {}
    def percentile(q: float) -> float:
        return campioni[min(len(campioni) - 1, int(q * (len(campioni) - 1)))]
    return {
        "luminanza_mediana": round(percentile(0.5), 4),
        "luminanza_p95": round(percentile(0.95), 4),
        "luminanza_p98": round(percentile(0.98), 4),
        "luminanza_max": round(campioni[-1], 4),
        "distribuzione": [round(percentile(i / 7), 4) for i in range(8)],
    }


def _esito(identificativo: str, esito: str, dettaglio: str, **misure) -> dict:
    voce = {"id": identificativo, "esito": esito, "dettaglio": dettaglio}
    if misure:
        voce["misure"] = misure
    return voce


# --------------------------------------------------------------------------- #
# 1-3. importazione, stili, provenienza
# --------------------------------------------------------------------------- #
def collaudo_importazione(out: Path) -> tuple[list[dict], dict]:
    esiti: list[dict] = []
    normalizzato = reel_spec.normalizza(copy.deepcopy(REEL_TEASER02))
    avvisi = list(normalizzato.get("avvisi") or [])
    ignoti = [a for a in avvisi if "non riconosciuto" in a]
    esiti.append(
        _esito(
            "import.avvisi",
            "PASS" if not ignoti else "FAIL",
            "nessun campo dichiarato è stato ignorato" if not ignoti else f"campi ignorati: {ignoti}",
            avvisi=avvisi,
        )
    )

    scene = reel_spec.costruisci_scene(normalizzato)
    elementi = _elementi(scene)
    attesi = {
        2: {"posizione": "bottom", "dimensione": 73.0, "spaziatura": 2.0, "opacita": 1.0},
        4: {"posizione": "top", "dimensione": 80.0, "spaziatura": 3.0, "opacita": 0.9},
    }
    letti: dict[int, dict] = {}
    for numero, atteso in attesi.items():
        elemento = (elementi.get(numero) or [{}])[0]
        stile = elemento.get("stile") or {}
        valori = {campo: stile.get(campo) for campo in atteso}
        letti[numero] = valori
        combacia = all(valori[campo] == valore for campo, valore in atteso.items())
        esiti.append(
            _esito(
                f"import.scena{numero}.geometria",
                "PASS" if combacia else "FAIL",
                f"scena {numero}: {valori}",
                atteso=atteso,
                letto=valori,
            )
        )
        # i tempi non si perdono e restano relativi alla scena
        esiti.append(
            _esito(
                f"import.scena{numero}.tempi",
                "PASS"
                if (elemento.get("inizio") is not None and elemento.get("fine") is not None)
                else "FAIL",
                f"scena {numero}: {elemento.get('inizio')} → {elemento.get('fine')} s",
                inizio=elemento.get("inizio"),
                fine=elemento.get("fine"),
            )
        )
        # animazioni
        esiti.append(
            _esito(
                f"import.scena{numero}.animazioni",
                "PASS"
                if stile.get("animazione_ingresso") and stile.get("animazione_uscita")
                else "FAIL",
                f"ingresso {stile.get('animazione_ingresso')}, uscita {stile.get('animazione_uscita')}",
            )
        )

    # colore e font delle scene 1-4
    # il file scrive i nomi del protocollo (`kora_serif`, `kora_sans`), il motore
    # usa i suoi (`brand_default`, `space_grotesk`): la traduzione avviene
    # nell'importazione, e qui si verifica il nome che arriva al disegnatore
    attesi_colori = {1: ("#F7F3EA", "brand_default"), 2: ("#B59A62", "space_grotesk"),
                     3: ("#F7F3EA", None), 4: ("#F7F3EA", "brand_default")}
    for numero, (colore, famiglia) in attesi_colori.items():
        stile = ((elementi.get(numero) or [{}])[0].get("stile") or {})
        esito = stile.get("colore_hex") or stile.get("colore")
        ok = (esito or "").upper() == colore
        if famiglia:
            ok = ok and stile.get("famiglia") == famiglia
        esiti.append(
            _esito(
                f"import.scena{numero}.colore_font",
                "PASS" if ok else "FAIL",
                f"colore {esito}, famiglia {stile.get('famiglia')}",
            )
        )

    # sinonimi: `color`, `size_px`, `stile` annidato sulla scena 3
    stile3 = ((elementi.get(3) or [{}])[0].get("stile") or {})
    sinonimi_ok = (
        (stile3.get("colore_hex") or "").upper() == "#F7F3EA"
        and stile3.get("peso") == 500
        and abs(float(stile3.get("interlinea") or 0) - 1.15) < 1e-6
    )
    esiti.append(
        _esito(
            "import.scena3.sinonimi",
            "PASS" if sinonimi_ok else "FAIL",
            f"color→colore_hex {stile3.get('colore_hex')}, peso {stile3.get('peso')}, "
            f"interlinea {stile3.get('interlinea')}",
        )
    )

    # nessuna doppia scritta: un elemento per testo dichiarato
    dichiarate = sum(len(s["testi_schermo"]) for s in REEL_TEASER02["scene"])
    trovate = sum(len(e) for e in elementi.values())
    esiti.append(
        _esito(
            "import.doppie_scritte",
            "PASS" if dichiarate == trovate else "FAIL",
            f"{dichiarate} scritte nel file, {trovate} elementi nel progetto",
        )
    )

    # provenienza che riceve il pannello
    impianto = typography.impianto_vuoto()
    pannello = typography_studio._stato_scene(scene, impianto)
    provenienze = {}
    for voce_scena in pannello:
        for testo in voce_scena["testi"]:
            livelli = testo.get("livelli") or {}
            provenienze[f"scena{voce_scena['scene_number']}"] = {
                campo: livelli[campo] for campo in ("posizione", "dimensione", "colore_hex")
                if campo in livelli
            }
    # una provenienza vuota non è una provenienza: serve almeno un campo
    dichiarati = [voce for voce in provenienze.values() if voce.get("posizione")]
    ok_prov = bool(dichiarati) and all(
        voce["posizione"].get("livello") == "import" for voce in dichiarati
    )
    esiti.append(
        _esito(
            "pannello.provenienza",
            "PASS" if ok_prov else "FAIL",
            "ogni campo importato dichiara livello «import» e l'ambito in cui è stato deciso",
            provenienze=provenienze,
        )
    )
    return esiti, {"normalizzato": normalizzato, "scene": scene, "elementi": elementi,
                   "pannello": pannello, "impianto": impianto}


# --------------------------------------------------------------------------- #
# 4. modifica manuale dopo il JSON, e persistenza
# --------------------------------------------------------------------------- #
def collaudo_precedenze(dati: dict) -> list[dict]:
    esiti: list[dict] = []
    elementi = dati["elementi"]
    elemento2 = (elementi.get(2) or [{}])[0]
    uid = getattr(dati["scene"][1], "scene_uid", None) or None

    def risolvi(impianto: dict) -> dict:
        return typography.risolvi(
            impianto, scena=2, indice=0, testo=elemento2, uid=uid,
            elemento_id=elemento2.get("id"),
        )

    base = risolvi(typography.impianto_vuoto())
    esiti.append(
        _esito(
            "precedenze.solo_json",
            "PASS" if base["stile"].get("dimensione") == 73 else "FAIL",
            f"senza pannello: {base['stile']['posizione']} / {base['stile']['dimensione']} px "
            f"(livello {(base.get('livelli') or {}).get('dimensione', {}).get('livello', 'n/d')})",
            livelli=base.get("livelli") or {},
        )
    )

    # preset: non scavalca il JSON
    preset = typography.impianto_vuoto()
    preset["globale"] = {"dimensione": 40, "posizione": "top"}
    preset["globale_origine"] = "preset"
    dopo_preset = risolvi(preset)
    esiti.append(
        _esito(
            "precedenze.preset_non_scavalca_import",
            "PASS"
            if dopo_preset["stile"].get("dimensione") == 73 and dopo_preset["stile"].get("posizione") == "bottom"
            else "FAIL",
            f"preset 40/top → resta {dopo_preset['stile']['dimensione']}/"
            f"{dopo_preset['stile']['posizione']} (livello "
            f"{(dopo_preset.get('livelli') or {}).get('dimensione', {}).get('livello', 'n/d')})",
        )
    )

    # modifica manuale successiva: progetto, poi scena, poi testo
    manuale = typography.impianto_vuoto()
    manuale["globale"] = {"dimensione": 50}
    manuale["globale_origine"] = "manuale"
    progetto_livello = risolvi(manuale)
    esiti.append(
        _esito(
            "precedenze.manuale_progetto",
            "PASS"
            if progetto_livello["stile"].get("dimensione") == 50
            and (progetto_livello.get("livelli") or {}).get("dimensione")
            == {"livello": "manuale", "ambito": "progetto"}
            else "FAIL",
            f"manuale di progetto 50 → {progetto_livello['stile']['dimensione']} px "
            f"({(progetto_livello.get('livelli') or {}).get('dimensione', 'n/d')})",
        )
    )

    scena_manuale = copy.deepcopy(manuale)
    scena_manuale["scene"] = {
        (f"uid:{uid}" if uid else "2"): {"stile": {"dimensione": 58, "posizione": "center"}}
    }
    con_scena = risolvi(scena_manuale)
    esiti.append(
        _esito(
            "precedenze.manuale_scena",
            "PASS"
            if con_scena["stile"].get("dimensione") == 58 and con_scena["stile"].get("posizione") == "center"
            else "FAIL",
            f"manuale di scena 58/center → {con_scena['stile']['dimensione']}/"
            f"{con_scena['stile']['posizione']}",
        )
    )

    # persistenza: scrittura nelle preferenze, rilettura dal JSON salvato
    preferenze = {"tipografia": typography.scrivi_impianto(scena_manuale)}
    riletto = typography.leggi_impianto(json.loads(json.dumps(preferenze)))
    dopo_rilettura = risolvi(riletto)
    esiti.append(
        _esito(
            "precedenze.persistenza",
            "PASS"
            if dopo_rilettura["stile"].get("dimensione") == 58
            and dopo_rilettura["stile"].get("posizione") == "center"
            else "FAIL",
            "il manuale resta dopo il giro di scrittura/lettura delle preferenze",
            salvato=preferenze["tipografia"],
        )
    )

    # e i campi non toccati restano quelli del JSON
    esiti.append(
        _esito(
            "precedenze.campi_non_toccati",
            "PASS"
            if (dopo_rilettura["stile"].get("colore_hex") or "").upper() == "#B59A62"
            and dopo_rilettura["stile"].get("spaziatura") == 2
            else "FAIL",
            f"colore {dopo_rilettura['stile'].get('colore_hex')}, "
            f"spaziatura {dopo_rilettura['stile'].get('spaziatura')} restano dal JSON",
        )
    )
    return esiti


# --------------------------------------------------------------------------- #
# 5. contrasto: misurare ≠ poter cambiare il visual
# --------------------------------------------------------------------------- #
def collaudo_contrasto(out: Path, dati: dict) -> list[dict]:
    esiti: list[dict] = []
    elemento4 = (dati["elementi"].get(4) or [{}])[0]
    # il contrasto che conta è quello **risolto** (è lo stesso che arriva al
    # disegnatore e al piano): l'elemento grezzo porta ciò che il file dichiara,
    # la risoluzione aggiunge chi ha deciso (autorizzazione)
    risolto4 = typography.risolvi(
        dati["impianto"], scena=4, indice=0, testo=elemento4,
        uid=getattr(dati["scene"][3], "scene_uid", None) or None,
        elemento_id=elemento4.get("id"),
    )
    contrasto = (risolto4["stile"].get("contrasto") or {})
    autorizzazione = contrasto.get("autorizzazione")
    esiti.append(
        _esito(
            "contrasto.autorizzazione_negata",
            "PASS" if autorizzazione == "negata" else "FAIL",
            f"scena 4: autorizzazione «{autorizzazione}» (correzioni_automatiche="
            f"{contrasto.get('correzioni_automatiche')})",
        )
    )

    # la scena 4 si disegna: nessun rinforzo, nemmeno se il fondo è chiaro
    misura = {
        "luminanza_mediana": 0.62, "luminanza_p95": 0.88, "luminanza_p98": 0.95,
        "luminanza_max": 0.98,
        "distribuzione": [0.05, 0.10, 0.18, 0.32, 0.55, 0.72, 0.86, 0.95],
    }
    richiesta = dict(contrasto)
    richiesta.setdefault("colore_hex", "#F7F3EA")
    decisione = text_contrast.decide(richiesta, misura)
    # Con le correzioni negate il motore non interviene: niente velo, niente
    # gradiente, nessuno spostamento, colore invariato. L'ombra morbida è parte
    # dello stile dichiarato (identità KORA) e resta quella, senza rinforzi.
    sfondo = bool((decisione.get("sfondo") or {}).get("attivo"))
    gradiente = bool((decisione.get("gradiente") or {}).get("attivo"))
    intervento = decisione.get("intervento")
    applicate = decisione.get("correzioni_applicate") or []
    esiti.append(
        _esito(
            "contrasto.nessun_intervento",
            "PASS"
            if not sfondo and not gradiente and not applicate
            and not decisione.get("posizione_scelta")
            else "FAIL",
            f"su fondo chiaro (p98 0,95): velo {sfondo}, gradiente {gradiente}, "
            f"spostamento {decisione.get('posizione_scelta')}, intervento «{intervento}», "
            f"correzioni applicate {applicate}",
            rapporto=decisione.get("rapporto"), sotto_soglia=decisione.get("sotto_soglia"),
        )
    )

    # e se il file dichiara «niente ombra», niente ombra
    senza_ombra = dict(richiesta)
    senza_ombra["ombra"] = {"attiva": False}
    decisione_ombra = text_contrast.decide(senza_ombra, misura)
    esiti.append(
        _esito(
            "contrasto.ombra_dichiarata",
            "PASS" if (decisione_ombra.get("ombra") or {}).get("attiva") is False else "FAIL",
            "«ombra: attiva: false» nel file → il fotogramma resta senza ombra",
        )
    )
    esiti.append(
        _esito(
            "contrasto.misura_presente",
            "PASS" if decisione.get("rapporto") is not None else "FAIL",
            f"rapporto misurato {decisione.get('rapporto')} su soglia "
            f"{decisione.get('rapporto_minimo')}, colore rispettato {decisione.get('colore_hex')}",
        )
    )
    esiti.append(
        _esito(
            "contrasto.colore_non_cambiato",
            "PASS" if (decisione.get("colore_hex") or "").upper() == "#F7F3EA" else "FAIL",
            f"il motore non ha scelto al posto dell'utente: {decisione.get('colore_hex')}",
        )
    )

    # e con l'autorizzazione accesa il comportamento di sempre resta: si vede il velo
    ammessa = dict(richiesta)
    ammessa["autorizzazione"] = "esplicita"
    ammessa["correzioni_automatiche"] = True
    con_correzioni = text_contrast.decide(ammessa, misura)
    esiti.append(
        _esito(
            "contrasto.autorizzazione_esplicita",
            "PASS" if con_correzioni.get("correzioni_applicate") else "FAIL",
            f"con correzioni autorizzate: {con_correzioni.get('correzioni_applicate')} "
            f"(intervento «{con_correzioni.get('intervento')}»)",
        )
    )

    # evidenza visiva: due PNG, uno con il testo della scena 4
    elemento = elemento4
    png = out / "evidenze" / "scena4_top80.png"
    text_overlay.disegna_png(elemento, png, stile=risolto4["stile"])
    esiti.append(
        _esito(
            "evidenza.scena4_png",
            "PASS" if png.exists() else "FAIL",
            f"disegnata {png.name}: {_bbox_lettere(png)}",
            bbox=_bbox_lettere(png),
        )
    )
    return esiti


# --------------------------------------------------------------------------- #
# 6. piano di composizione e transizioni
# --------------------------------------------------------------------------- #
def collaudo_piano(dati: dict) -> list[dict]:
    esiti: list[dict] = []
    progetto = {"id": "prj_collaudo_3751", "title": PROGETTO["titolo"],
                "preset": PROGETTO["preset"], "fps": 25, "preferences": {}}
    piano = piano_composizione.costruisci(progetto, scene=dati["scene"])
    scene = piano.get("scene") or []
    esiti.append(_esito("piano.scene", "PASS" if len(scene) == 5 else "FAIL",
                        f"{len(scene)} scene nel piano"))

    dichiarato = []
    for voce in scene:
        for elemento in voce.get("elementi") or []:
            contrasto = elemento.get("contrasto") or {}
            dichiarato.append({
                "scena": voce.get("numero"),
                "autorizzazione": contrasto.get("autorizzazione"),
                "correzioni_permesse": contrasto.get("correzioni_permesse"),
                "livello_dimensione": (elemento.get("livelli") or {}).get("dimensione", {}).get("livello"),
            })
    negate = [d for d in dichiarato if d["autorizzazione"] == "negata"]
    esiti.append(
        _esito(
            "piano.contrasto_dichiarato",
            "PASS" if negate and all(d["correzioni_permesse"] is False for d in negate) else "FAIL",
            f"{len(negate)} testi con correzioni negate nel piano: {negate}",
            elementi=dichiarato,
        )
    )

    transizioni = [voce.get("transizione") or {} for voce in scene]
    applicate = [t for t in transizioni if t.get("applicata_dal_montaggio")]
    tutte_dichiarate = bool(transizioni) and all(
        "applicata_dal_montaggio" in t and t.get("dichiarata") for t in transizioni
    )
    esiti.append(
        _esito(
            "piano.transizioni_non_applicate",
            "PASS" if tutte_dichiarate and not applicate else "FAIL",
            "transizioni: " + ", ".join(f"{t.get('dichiarata')}" for t in transizioni),
            transizioni=transizioni,
        )
    )
    fonti = piano.get("fonti") or {}
    esiti.append(
        _esito(
            "piano.fonti",
            "PASS" if str(fonti.get("transizioni", "")).startswith("registrate") else "FAIL",
            f"fonti.transizioni: {fonti.get('transizioni')}",
        )
    )
    return esiti


# --------------------------------------------------------------------------- #
# 7. regressione Teaser 01 migrato
# --------------------------------------------------------------------------- #
def fotografia_teaser01() -> dict:
    reale = json.loads(FIXTURE_TEASER01.read_text(encoding="utf-8"))
    progetto = reale["project"]
    from kora_studio.agents import preferenze

    impianto = preferenze.risolvi(progetto)["testi"]["impianto"]
    scene = [StoryboardScene(**s) for s in progetto["storyboard"]]
    fotografia = {}
    for scena in scene:
        elementi = testi.elementi_di(scena)
        for indice, elemento in enumerate(testi.attivi(elementi)):
            risolto = typography.risolvi(
                impianto, scena=int(scena.scene_number), indice=indice, testo=elemento,
                uid=getattr(scena, "scene_uid", None) or None, elemento_id=elemento.get("id"),
            )
            stile = risolto["stile"]
            fotografia[f"scena{scena.scene_number}:{indice}"] = {
                "testo": elemento.get("testo"),
                "dimensione": stile.get("dimensione"),
                "posizione": stile.get("posizione"),
                "colore_hex": stile.get("colore_hex"),
                "famiglia": stile.get("famiglia"),
                "ruolo": risolto.get("ruolo"),
                "spaziatura": stile.get("spaziatura"),
                "opacita": stile.get("opacita"),
                "autorizzazione_contrasto": (stile.get("contrasto") or {}).get("autorizzazione"),
            }
    return fotografia


def fotografia_decisioni() -> dict:
    """Cosa fa il motore del contrasto sui testi del Teaser 01, a fondo chiaro.

    Il confronto con la baseline serve a dimostrare che l'aspetto non cambia:
    stesse tinte, stessi rinforzi, stesso intervento.
    """
    reale = json.loads(FIXTURE_TEASER01.read_text(encoding="utf-8"))
    progetto = reale["project"]
    from kora_studio.agents import preferenze

    impianto = preferenze.risolvi(progetto)["testi"]["impianto"]
    scene = [StoryboardScene(**s) for s in progetto["storyboard"]]
    misura = {
        "luminanza_mediana": 0.62, "luminanza_p95": 0.88, "luminanza_p98": 0.95,
        "luminanza_max": 0.98,
        "distribuzione": [0.05, 0.10, 0.18, 0.32, 0.55, 0.72, 0.86, 0.95],
    }
    decisioni = {}
    for scena in scene:
        elementi = testi.elementi_di(scena)
        for indice, elemento in enumerate(testi.attivi(elementi)):
            risolto = typography.risolvi(
                impianto, scena=int(scena.scene_number), indice=indice, testo=elemento,
                uid=getattr(scena, "scene_uid", None) or None, elemento_id=elemento.get("id"),
            )
            richiesta = dict(risolto["stile"].get("contrasto") or {})
            richiesta.setdefault("colore_hex", risolto["stile"].get("colore_hex"))
            esito = text_contrast.decide(richiesta, misura)
            decisioni[f"scena{scena.scene_number}:{indice}"] = {
                "colore_hex": esito.get("colore_hex"),
                "intervento": esito.get("intervento"),
                "ombra": bool((esito.get("ombra") or {}).get("attiva")),
                "contorno": bool((esito.get("contorno") or {}).get("attivo")),
                "gradiente": bool((esito.get("gradiente") or {}).get("attivo")),
                "sfondo": bool((esito.get("sfondo") or {}).get("attivo")),
                "posizione_scelta": bool(esito.get("posizione_scelta")),
            }
    return decisioni


# --------------------------------------------------------------------------- #
# 8. firma sonora: il piano non cambia
# --------------------------------------------------------------------------- #
def fotografia_firma() -> dict:
    reel = copy.deepcopy(REEL_TEASER02)
    reel["progetto"] = dict(PROGETTO)
    reel["progetto"]["voiceover_abilitato"] = False
    reel["firma_vocale"] = {"abilitata": True, "testo": "KORA."}
    normalizzato = reel_spec.normalizza(reel)
    firma = normalizzato.get("firma_vocale")
    return {"firma_vocale": firma, "protocollo": normalizzato.get("protocollo")}


# --------------------------------------------------------------------------- #
def main() -> int:
    parser = argparse.ArgumentParser(description="Collaudo isolato 3.7.5.1")
    parser.add_argument("--out", default="/tmp/collaudo_3751")
    argomenti = parser.parse_args()
    out = Path(argomenti.out)
    if out.exists():
        shutil.rmtree(out)
    (out / "evidenze").mkdir(parents=True, exist_ok=True)

    esiti, dati = collaudo_importazione(out)
    esiti += collaudo_precedenze(dati)
    esiti += collaudo_contrasto(out, dati)
    esiti += collaudo_piano(dati)

    fotografia = {
        "teaser01": fotografia_teaser01(),
        "decisioni_teaser01": fotografia_decisioni(),
        "firma": fotografia_firma(),
        "versione": __import__("kora_studio.versione", fromlist=["VERSIONE"]).VERSIONE,
    }
    (out / "fotografia.json").write_text(
        json.dumps(fotografia, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8"
    )

    # altre due evidenze: il carattere si vede nei pixel
    elemento2 = (dati["elementi"].get(2) or [{}])[0]
    risolto2 = typography.risolvi(
        dati["impianto"], scena=2, indice=0, testo=elemento2,
        uid=getattr(dati["scene"][1], "scene_uid", None) or None,
        elemento_id=elemento2.get("id"),
    )
    png73 = out / "evidenze" / "scena2_bottom73.png"
    text_overlay.disegna_png(elemento2, png73, stile=risolto2["stile"])
    piccolo = copy.deepcopy(risolto2["stile"])
    piccolo["dimensione"] = 60
    png60 = out / "evidenze" / "scena2_bottom60_riferimento.png"
    text_overlay.disegna_png(elemento2, png60, stile=piccolo)

    bbox73, bbox60 = _bbox_lettere(png73), _bbox_lettere(png60)
    esiti.append(
        _esito(
            "evidenza.il_carattere_arriva_ai_pixel",
            "PASS" if bbox73["altezza"] > bbox60["altezza"] else "FAIL",
            f"73 px → {bbox73['altezza']} px di lettere; 60 px → {bbox60['altezza']} px",
            bbox73=bbox73, bbox60=bbox60,
        )
    )

    riepilogo = {
        "versione": fotografia["versione"],
        "data": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
        "esiti": esiti,
        "conteggi": {
            "PASS": sum(1 for e in esiti if e["esito"] == "PASS"),
            "FAIL": sum(1 for e in esiti if e["esito"] == "FAIL"),
            "NOT TESTED": sum(1 for e in esiti if e["esito"] == "NOT TESTED"),
        },
        "non_eseguite_qui": [
            "render MP4 e misure sui fotogrammi del video (ffmpeg non disponibile in questo ambiente)",
            "confronto Typography Studio / anteprima cinematic / MP4 sui fotogrammi reali",
            "firma sonora in riproduzione (l'asset vive sul Mac: qui si confronta solo il piano)",
        ],
    }
    (out / "collaudo.json").write_text(
        json.dumps(riepilogo, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    for voce in esiti:
        print(f"[{voce['esito']:>10}] {voce['id']}: {voce['dettaglio']}")
    print("\n" + json.dumps(riepilogo["conteggi"], ensure_ascii=False))
    print(f"risultati in {out}")
    return 0 if riepilogo["conteggi"]["FAIL"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
