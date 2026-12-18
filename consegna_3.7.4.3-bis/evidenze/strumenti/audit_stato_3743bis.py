#!/usr/bin/env python3
"""3.7.4.3-bis — misure di sola diagnosi sullo stato del progetto.

Non modifica il motore e non tocca il progetto reale: legge l'estratto fedele
`tests/kora_studio/fixtures/prj_5a32d5e07a_estratto.json` (revisione 61) e
interroga le funzioni che il render usa davvero (`preferenze`, `typography`,
`render_state`, `cinematic_editor._scene_cache_key`), per misurare:

  A. quanti testi identici vivono in due campi della stessa scena;
  B. quale fonte vince sul contrasto (lo dichiarato contro il dichiarato);
  C. gli argomenti passati al montaggio dai due percorsi di produzione;
  D. la dissolvenza finale quando l'utente scrive 0;
  E. la firma sonora letta dal pannello Mixer contro quella letta dal render;
  F. quali campi invalidano la cache (e quali no);
  G. lo stile effettivo per scena: valore, provenienza, e cosa succede se
     l'utente cambia solo posizione o dimensione.

Uso:
    /tmp/venvA/bin/python evidenze/strumenti/audit_stato_3743bis.py [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parents[3]
FIXTURE = RADICE / "tests" / "kora_studio" / "fixtures" / "prj_5a32d5e07a_estratto.json"
if str(RADICE) not in sys.path:
    sys.path.insert(0, str(RADICE))


def _norm(testo: object) -> str:
    return " ".join(str(testo or "").split()).casefold()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    args = ap.parse_args()

    from kora_studio.agents import preferenze, render_state, typography
    from kora_studio.agents.cinematic_editor import CinematicPreviewRenderer
    from kora_studio.db.models import StoryboardScene

    estratto = json.loads(FIXTURE.read_text(encoding="utf-8"))
    progetto = estratto["project"]
    prefs = progetto["preferences"]
    scene = [StoryboardScene(**s) for s in progetto["storyboard"]]
    impianto = typography.leggi_impianto(prefs)
    esito: dict[str, object] = {"fixture": str(FIXTURE.relative_to(RADICE))}

    # ---------------------------------------------------------------- A. doppioni
    doppioni = []
    for sc in scene:
        testi = [t for t in (sc.screen_texts or []) if isinstance(t, dict)]
        primo = _norm(testi[0].get("testo")) if testi else ""
        titolo = _norm(sc.title_text)
        doppioni.append(
            {
                "scena": sc.scene_number,
                "is_outro": bool(sc.is_outro),
                "title_text": sc.title_text,
                "subtitle_text": sc.subtitle_text,
                "screen_texts": [t.get("testo") for t in testi],
                "titolo_uguale_al_primo_testo": bool(titolo) and titolo == primo,
                "ramo_anteprima_legacy_attivo": bool(
                    not sc.is_outro and (sc.subtitle_text.strip() or (sc.title_text or "").strip())
                ),
            }
        )
    esito["A_doppioni"] = doppioni
    esito["A_conteggio_scene_con_doppione"] = sum(
        1 for d in doppioni if d["titolo_uguale_al_primo_testo"] and d["ramo_anteprima_legacy_attivo"]
    )

    # ------------------------------------------------------------ B. precedenze
    decisione = preferenze.testi(prefs)
    esito["B_preferenze_testi"] = {
        "da": decisione["da"],
        "contrasto": decisione["contrasto"],
        "contrasto_automatico": decisione["contrasto_automatico"],
        "rapporto_minimo": decisione["rapporto_minimo"],
        "spec_automatico": (prefs["reel_spec"].get("testi_contrasto") or {}).get("automatico"),
        "studio_automatico": ((impianto.get("globale") or {}).get("contrasto") or {}).get("automatico"),
    }

    # l'utente spegne l'ombra nello Studio e alza la soglia a 7: il reel_spec la riaccende?
    prefs_prova = json.loads(json.dumps(prefs))
    globale = prefs_prova["tipografia"]["globale"]
    globale["contrasto"] = typography.normalizza_contrasto(
        {
            "automatico": False,
            "colore": "#F7F3EA",
            "correzioni_automatiche": False,
            "ombra": {"attiva": False},
            "rapporto_minimo": 7.0,
        },
        globale.get("contrasto"),
    )
    dopo = preferenze.testi(prefs_prova)
    esito["B_scelta_studio_contro_reel_spec"] = {
        "studio_ha_scritto": {"ombra.attiva": False, "rapporto_minimo": 7.0, "automatico": False},
        "risultato_effettivo": {
            "ombra": dopo["contrasto"].get("ombra"),
            "rapporto_minimo": dopo["contrasto"].get("rapporto_minimo"),
            "automatico": dopo["contrasto"].get("automatico"),
            "da": dopo["da"],
        },
        "ombra_del_reel_spec_vince": bool((dopo["contrasto"].get("ombra") or {}).get("attiva")),
        "soglia_del_reel_spec_vince": dopo["contrasto"].get("rapporto_minimo") == 4.5,
    }

    # ------------------------------------- C. argomenti dei due percorsi di produzione
    argc = preferenze.argc_render({"preferences": prefs}, scenes=scene)
    spec_contrasto = prefs["reel_spec"].get("testi_contrasto") or {}
    esito["C_argomenti_montaggio"] = {
        "percorso_interfaccia_director.argomenti_testi": {
            "contrasto_auto": argc["contrasto_auto"],
            "rapporto_contrasto_minimo": argc["rapporto_contrasto_minimo"],
            "tipografia_scene": sorted((argc["tipografia"].get("scene") or {})),
            "opzioni_outro": argc["opzioni_outro"],
        },
        "percorso_json_production_json.righe_726_746": {
            "contrasto_auto": bool(spec_contrasto.get("automatico", True)),
            "rapporto_contrasto_minimo": float(spec_contrasto.get("rapporto_minimo", 4.5)),
            "tipografia": "typography.leggi_impianto(preferences) — nessun argc_render",
        },
        "i_due_percorsi_coincidono": bool(
            argc["contrasto_auto"] == bool(spec_contrasto.get("automatico", True))
            and float(argc["rapporto_contrasto_minimo"]) == float(spec_contrasto.get("rapporto_minimo", 4.5))
        ),
    }

    # ------------------------------------------------- D. dissolvenza finale = 0
    prefs_zero = json.loads(json.dumps(prefs))
    prefs_zero["reel_spec"]["testi_outro"] = {"dissolvenza_finale_sec": 0}
    esito["D_dissolvenza_finale"] = {
        "chiesto": 0,
        "ottenuto": render_state.opzioni_outro(prefs_zero["reel_spec"], {"preferences": prefs_zero})[
            "dissolvenza_finale_sec"
        ],
        "motivo": "`dichiarati.get(...) or reel_spec.get(...) or 0.5`: uno 0 esplicito cade sul default",
    }

    # ----------------------------------------------------------- E. firma sonora
    firma_render = preferenze.firma(prefs)
    esito["E_firma"] = {
        "render_legge_reel_spec.firma_vocale": {
            "abilitata": firma_render["abilitata"],
            "da": firma_render["da"],
        },
        "pannello_mixer_legge_reel_spec.firma": prefs["reel_spec"].get("firma"),
        "mixer_dichiara_richiesta": bool((prefs["reel_spec"].get("firma") or {}).get("abilitata")),
        "divergenza": firma_render["abilitata"]
        and not bool((prefs["reel_spec"].get("firma") or {}).get("abilitata")),
    }

    # ------------------------------------------------------------------ F. cache
    def chiave_scena(sc) -> str:
        finto = object.__new__(CinematicPreviewRenderer)
        # metodo non legato a un vault: la chiave non tocca il disco
        from kora_studio.agents import cinematic_editor as ce

        return ce.CinematicEditor._scene_cache_key(finto, sc, "sha_finto", 12.0)  # type: ignore[arg-type]

    sc3 = next(s for s in scene if s.scene_number == 3)
    base_testi = preferenze.impronta_testi(progetto, scene)
    base_clip = chiave_scena(sc3)
    sc3_b = sc3.model_copy(deep=True)
    sc3_b.title_text = "Titolo diverso"
    solo_titolo_testi = preferenze.impronta_testi(progetto, [sc3_b if s.scene_number == 3 else s for s in scene])
    solo_titolo_clip = chiave_scena(sc3_b)
    sc3_c = sc3.model_copy(deep=True)
    sc3_c.screen_texts = [{**sc3_c.screen_texts[0], "testo": "Testo diverso"}]
    solo_editoriale_testi = preferenze.impronta_testi(
        progetto, [sc3_c if s.scene_number == 3 else s for s in scene]
    )
    sc3_d = sc3.model_copy(deep=True)
    sc3_d.subtitle_text = "Sottotitolo nuovo"
    solo_sottotitolo_testi = preferenze.impronta_testi(
        progetto, [sc3_d if s.scene_number == 3 else s for s in scene]
    )
    esito["F_cache"] = {
        "impronta_testi_cambia_se_cambia_title_text": solo_titolo_testi != base_testi,
        "impronta_testi_cambia_se_cambia_screen_texts": solo_editoriale_testi != base_testi,
        "impronta_testi_cambia_se_cambia_subtitle_text": solo_sottotitolo_testi != base_testi,
        "chiave_clip_cambia_se_cambia_title_text": solo_titolo_clip != base_clip,
        "nota": (
            "la clip di scena non contiene testo (commento alle righe 142-148) ma la chiave "
            "include title_text, caption_style e caption_overrides (righe 132-136); "
            "l'impronta dei testi invece ignora titoli e sottotitoli (preferenze.py:298-340)"
        ),
    }

    # --------------------------------------------------------- G. stile effettivo
    per_scena = []
    for sc in scene:
        testi = [t for t in (sc.screen_texts or []) if isinstance(t, dict)]
        if not testi:
            continue
        risolto = typography.risolvi(
            impianto, scena=sc.scene_number, indice=0, testo=testi[0], uid=sc.scene_uid or None
        )
        stile = risolto["stile"]
        per_scena.append(
            {
                "scena": sc.scene_number,
                "chiave_scena": risolto.get("chiave_scena"),
                "dimensione": stile.get("dimensione"),
                "posizione": stile.get("posizione"),
                "colore": stile.get("colore"),
                "contrasto_automatico": (stile.get("contrasto") or {}).get("automatico"),
                "provenienza": {k: v for k, v in risolto["provenienza"].items() if k in (
                    "dimensione", "posizione", "colore", "contrasto"
                )},
            }
        )
    # l'utente cambia solo la posizione di un testo di scena 5
    impianto_prova = json.loads(json.dumps(impianto))
    uid5 = (next((s.scene_uid for s in scene if s.scene_number == 5), "") or "")[:8]
    chiave5 = next(
        (k for k in (impianto_prova.get("scene") or {}) if uid5 and uid5 in k),
        None,
    )
    if chiave5:
        voce = impianto_prova["scene"][chiave5]
        voce["stile"] = typography.normalizza_stile({"posizione": "top"}, voce.get("stile") or {})
    sc5 = next(s for s in scene if s.scene_number == 5)
    dopo_posizione = typography.risolvi(
        impianto_prova,
        scena=5,
        indice=0,
        testo=(sc5.screen_texts or [{}])[0],
        uid=sc5.scene_uid or None,
    )["stile"]
    esito["G_stile_effettivo"] = per_scena
    esito["G_solo_posizione"] = {
        "posizione": dopo_posizione.get("posizione"),
        "colore": dopo_posizione.get("colore"),
        "contrasto": dopo_posizione.get("contrasto"),
        "conclusione": (
            "cambiare la posizione non tocca colore e contrasto nello stile risolto: "
            "il colore manuale sopravvive finché il livello che lo contiene resta nel giro"
        ),
    }

    testo = json.dumps(esito, ensure_ascii=False, indent=2, default=str)
    if args.json:
        Path(args.json).write_text(testo, encoding="utf-8")
    print(testo)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
