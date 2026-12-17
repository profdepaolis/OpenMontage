"""3.7.4.2 — l'anteprima del pannello, catturata dall'API vera.

Produce le due cose che servono al collaudo dell'interfaccia:

* `stato_pannello.json` — quello che il pannello riceve da `GET /api/tipografia/{id}`
  sul progetto reale «Teaser 01 · Il vento», con lo stile salvato ai tre livelli;
* `anteprime.json` — le risposte di `POST /api/tipografia/{id}/anteprima` in
  modalità manuale e con le correzioni automatiche accese.

Nessun dato dell'utente: l'ambiente è una cartella temporanea, `auto_seed=False`,
zero chiamate di rete. Uso:

    .venv/bin/python tools/audit_3742/cattura_pannello.py [cartella_di_uscita]
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

RADICE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RADICE))

USCITA = Path(sys.argv[1]) if len(sys.argv) > 1 else RADICE / "consegna_3.7.4.2" / "evidenze"
BASE = Path(tempfile.mkdtemp(prefix="kora_3742_pannello_"))
os.environ["KORA_DATA_DIR"] = str(BASE / "kora_data")
(BASE / "kora_data").mkdir(parents=True, exist_ok=True)

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

FIXTURE = RADICE / "tools" / "audit_3723" / "teaser01_originale.json"


def _progetto(client: TestClient) -> str:
    from kora_studio import reel_spec
    from kora_studio.agents.director import KoraDirector
    from kora_studio.db.database import Database

    normalizzato = reel_spec.normalizza(json.loads(FIXTURE.read_text(encoding="utf-8")))
    director = KoraDirector(db=Database(BASE / "kora_data" / "kora_studio.db"))
    pid = director.create_project(
        title="Teaser 01 · Il vento",
        theme=normalizzato["progetto"]["tema"],
        mode="theme",
        preset=normalizzato["progetto"]["preset"],
        production_mode=normalizzato["progetto"]["produzione"],
        voice_id=normalizzato["progetto"]["voce"],
        target_duration_sec=normalizzato["progetto"]["durata_secondi"],
        concept=None,
        preferences={
            "origine": "cattura_pannello_3.7.4.2",
            "senza_voce": True,
            "senza_audio": True,
            "reel_spec": {"testi_contrasto": normalizzato.get("testi_contrasto") or {}},
        },
        prebuilt_scenes=reel_spec.costruisci_scene(normalizzato),
    )["id"]

    # fondo chiaro sulla scena 3: è la condizione in cui il motore imponeva lo scrim
    chiaro = BASE / "kora_data" / "fondo_chiaro.png"
    Image.new("RGB", (1080, 1920), (238, 232, 220)).save(chiaro)
    asset = director.vault.ingest_file(
        chiaro,
        origin="collaudo",
        authenticity_status="autentico",
        usage_rights="proprietario_kora",
        category="Collaudo",
        tags=["collaudo"],
    )
    _proj, scene = director._project_scenes(pid)
    for scena in scene:
        if int(scena.scene_number) == 3:
            scena.selected_asset_id = str(asset["id"])
    director._persist_scenes(pid, scene, "cattura pannello 3.7.4.2")
    return pid


def main() -> int:
    from kora_studio.api.app import create_app

    USCITA.mkdir(parents=True, exist_ok=True)
    client = TestClient(
        create_app(db_path=BASE / "kora_data" / "kora_studio.db", auto_seed=False),
        headers={"X-Kora-Local": "1"},
    )
    pid = _progetto(client)

    # uno stile davvero personalizzato, salvato ai tre livelli
    client.put(f"/api/tipografia/{pid}", json={"globale": {"dimensione": 66, "peso": 600}})
    client.put(
        f"/api/tipografia/{pid}",
        json={"scene": {"3": {"stile": {"posizione": "top", "x": 20}}}},
    )
    client.put(
        f"/api/tipografia/{pid}",
        json={
            "scene": {
                "3": {
                    "testi": {
                        "0": {
                            "colore": "#FFC400",
                            "contrasto": {
                                "automatico": False,
                                "colore": "#FFC400",
                                "rapporto_minimo": 4.5,
                                "correzioni_automatiche": False,
                                "ombra": {
                                    "attiva": True,
                                    "colore": "#224C66",
                                    "opacita": 0.6,
                                    "offset": 6,
                                    "raggio": 12,
                                },
                                "sfondo": {
                                    "attivo": False,
                                    "consentito": False,
                                    "opacita": 0.5,
                                    "margine": 40,
                                    "colore": "#12110F",
                                },
                            },
                        }
                    }
                }
            }
        },
    )

    stato = client.get(f"/api/tipografia/{pid}").json()
    manuale = client.post(
        f"/api/tipografia/{pid}/anteprima",
        json={"scena": 3, "indice": 0, "override_testo": {}, "secondo": 0.5},
    ).json()
    # con le correzioni automatiche accese: il motore può usare il velo
    automatiche = client.post(
        f"/api/tipografia/{pid}/anteprima",
        json={
            "scena": 3,
            "indice": 0,
            "override_testo": {"contrasto": {"automatico": False, "colore": "#FFC400", "correzioni_automatiche": True}},
            "secondo": 0.5,
        },
    ).json()

    (USCITA / "stato_pannello.json").write_text(
        json.dumps(
            {"projectId": pid, "projectTitle": "Teaser 01 · Il vento", "stato": stato},
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    (USCITA / "anteprime.json").write_text(
        json.dumps({"manuale": manuale, "automatiche": automatiche}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    print(f"scritto in {USCITA}")
    print(
        "manuale:",
        {k: manuale["contrasto"].get(k) for k in ("manuale", "correzioni_automatiche", "intervento", "colore_hex")},
        "· sfondo attivo:",
        (manuale["contrasto"].get("sfondo") or {}).get("attivo"),
    )
    print(
        "correzioni accese:",
        {k: automatiche["contrasto"].get(k) for k in ("manuale", "correzioni_automatiche", "intervento")},
        "· sfondo attivo:",
        (automatiche["contrasto"].get("sfondo") or {}).get("attivo"),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
