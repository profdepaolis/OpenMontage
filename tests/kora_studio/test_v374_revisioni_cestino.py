"""3.7.4 — Revisioni, esportazioni conservate, cestino e firma varianti.

Le prove di questo file guardano i comportamenti che l'utente può verificare
guardando l'interfaccia:

* il pannello Revisioni sa dire se il video è aggiornato, e perché no;
* una nuova esportazione **non cancella** quella precedente (finisce in
  `storico/` con la sua scheda di revisione);
* il cestino elenca, ripristina e — solo con il titolo esatto — elimina;
* le varianti della firma nascono separate e l'ufficiale non si tocca.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from fastapi.testclient import TestClient
RADICE_TEST = Path(__file__).resolve().parents[2]


@pytest.fixture()
def client(isolated_env):
    from kora_studio.api.app import create_app

    app = create_app(db_path=isolated_env["db_path"], auto_seed=False)
    with TestClient(app, headers={"X-Kora-Local": "1"}) as test_client:
        yield test_client


def _progetto(client: TestClient, titolo: str = "Revisioni 3.7.4") -> str:
    risposta = client.post("/api/projects", json={"title": titolo, "theme": "cucina"})
    assert risposta.status_code in (200, 201), risposta.text
    return risposta.json()["project"]["id"]


def _cestina(client: TestClient, pid: str) -> None:
    """Cestinare un progetto mentre la produzione lavora è vietato (409): è voluto.

    Il test annulla prima il job — nello stesso ordine in cui lo farebbe l'utente
    dal pannello Job — e poi verifica il cestino.
    """
    for job in client.get("/api/jobs").json():
        if job.get("project_id") == pid and str(job.get("state")) not in ("Completato", "Errore", "Annullato"):
            client.post(f"/api/jobs/{job['id']}/cancel")
    risposta = client.delete(f"/api/projects/{pid}")
    assert risposta.status_code in (200, 204), risposta.text


def test_un_progetto_in_produzione_non_si_puo_cestinare(client):
    """Il 409 non è un ostacolo: è la protezione che impedisce di perdere un render."""
    pid = _progetto(client)
    risposta = client.delete(f"/api/projects/{pid}")
    assert risposta.status_code == 409
    assert "job" in risposta.json()["detail"].lower()


# --------------------------------------------------------------- revisioni
def test_un_progetto_nuovo_dichiara_di_non_avere_video(client):
    pid = _progetto(client)
    dati = client.get(f"/api/projects/{pid}/revisioni").json()
    assert dati["ok"] is True
    assert dati["render"]["stato"] == "mai_renderizzato"
    assert dati["esportazioni"] == []
    assert dati["puo_rigenerare"] is False
    assert "storyboard" in dati["motivo_blocco"]


def test_la_risposta_dice_quale_revisione_contiene_il_video(client):
    pid = _progetto(client)
    dati = client.get(f"/api/projects/{pid}/revisioni").json()
    # la revisione del video e quella del progetto sono due cose diverse e
    # devono essere entrambe leggibili, anche quando valgono None
    assert "revisione_video" in dati["render"]
    assert "versione_corrente" in dati
    assert isinstance(dati["versioni"], list)


def test_l_esportazione_precedente_finisce_in_archivio(tmp_path: Path):
    from kora_studio.agents.export_manager import conserva_esportazione_precedente

    cartella = tmp_path / "exports" / "prj_1"
    cartella.mkdir(parents=True)
    video = cartella / "prj_1_reel_final.mp4"
    video.write_bytes(b"vecchio reel")
    scheda = cartella / "prj_1_reel_final.revisione.json"
    scheda.write_text(json.dumps({"revisione": 3}), encoding="utf-8")

    archiviato = conserva_esportazione_precedente(video, revisione=3)
    assert archiviato is not None
    assert archiviato.is_file()
    assert archiviato.parent.name == "storico"
    assert "rev3" in archiviato.name
    # il video è stato spostato, non copiato: il nome fisso è libero per il nuovo
    assert not video.exists()
    # la scheda viaggia con il video
    assert (archiviato.parent / f"{archiviato.stem}.revisione.json").is_file()


def test_senza_file_precedente_non_si_inventa_niente(tmp_path: Path):
    from kora_studio.agents.export_manager import conserva_esportazione_precedente

    assert conserva_esportazione_precedente(tmp_path / "non_esiste.mp4") is None
    assert not (tmp_path / "storico").exists()


# ------------------------------------------------------------------ cestino
def test_il_cestino_elenca_ripristina_e_chiede_il_titolo_per_eliminare(client):
    titolo = "Da cestinare davvero"
    pid = _progetto(client, titolo)
    _cestina(client, pid)

    elenco = client.get("/api/cestino").json()
    assert isinstance(elenco, list)
    assert any(voce["id"] == pid for voce in elenco), "il progetto cestinato deve comparire nell'elenco"

    # senza il titolo esatto l'eliminazione è rifiutata
    sbagliato = client.delete(f"/api/cestino/{pid}", params={"conferma": "titolo sbagliato"})
    assert sbagliato.status_code >= 400

    ripristino = client.post(f"/api/cestino/{pid}/ripristina")
    assert ripristino.status_code == 200
    assert client.get(f"/api/projects/{pid}").status_code == 200
    assert not any(voce["id"] == pid for voce in client.get("/api/cestino").json())


def test_l_eliminazione_definitiva_richiede_il_titolo_esatto(client):
    titolo = "Eliminazione definitiva"
    pid = _progetto(client, titolo)
    _cestina(client, pid)
    esito = client.delete(f"/api/cestino/{pid}", params={"conferma": titolo})
    assert esito.status_code == 200
    assert client.get(f"/api/projects/{pid}").status_code == 404


def test_il_pannello_cestino_non_elimina_senza_il_titolo():
    sorgente = (RADICE_TEST / "kora_studio" / "frontend/src/components/CestinoPanel.tsx").read_text(encoding="utf-8")
    assert "digitato !== progetto.title" in sorgente
    assert "disabled={!corrisponde" in sorgente


# -------------------------------------------------------- firma e varianti
def test_le_varianti_della_firma_sono_separate_dall_ufficiale(isolated_env, monkeypatch):
    from kora_studio.agents import sonic_signature

    base = isolated_env["data_dir"] / "brand" / "sonic_signature"
    monkeypatch.setattr(sonic_signature, "DATA_DIR", isolated_env["data_dir"])

    ufficiale = sonic_signature.cartella() / "kora_sonic_signature.mp3"
    ufficiale.write_bytes(b"ID3firma-ufficiale")
    prima = ufficiale.read_bytes()

    varianti = sonic_signature.cartella_varianti()
    assert varianti.parent == sonic_signature.cartella()
    assert varianti.name == "varianti"
    # la libreria delle varianti non contiene l'asset ufficiale
    assert all(p.name != "kora_sonic_signature.mp3" for p in varianti.iterdir())
    assert base.is_dir()
    assert ufficiale.read_bytes() == prima


def test_la_costante_della_firma_approvata_non_cambia():
    costante = "e55e558908a6f07250d065ee52a24dba"
    testi = [
        (RADICE_TEST / "kora_studio" / "agents/sonic_signature.py").read_text(encoding="utf-8"),
        (RADICE_TEST / "kora_studio" / "agents/voce_diretta.py").read_text(encoding="utf-8"),
    ]
    assert any(costante in testo for testo in testi), "l'impronta approvata deve restare dichiarata nel codice"
