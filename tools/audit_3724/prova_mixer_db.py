"""Prova: il volume del mixer cambia davvero l'audio del mix, e di quanto."""
import subprocess, tempfile, sys
from pathlib import Path
sys.path.insert(0, "/home/user/OpenMontage")
from kora_studio.agents.sound_designer import SoundDesigner
from kora_studio.agents import mixer
from kora_studio.media_tools import find_ffmpeg

FF = find_ffmpeg()
base = Path(tempfile.mkdtemp(prefix="mixdb_"))
musica = base / "musica.wav"
subprocess.run([FF, "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=6", "-af", "volume=0.5", str(musica)],
               capture_output=True, check=True)

def misura(file: Path) -> float:
    esito = subprocess.run([FF, "-i", str(file), "-af", "volumedetect", "-f", "null", "-"],
                           capture_output=True, text=True)
    for riga in esito.stderr.splitlines():
        if "mean_volume" in riga:
            return float(riga.split("mean_volume:")[1].split("dB")[0].strip())
    raise SystemExit("nessuna misura")

risultati = {}
for etichetta, volume in (("0,17", 0.17), ("0,42", 0.42)):
    piano = {"include_music": True, "music": {"file_path": str(musica), "offset_sec": 0.0},
             "sfx_cues": [], "firma": {}, "clip_audio": []}
    piano = mixer.applica_al_piano(piano, {"tracce": {"musica": {"volume": volume, "fade_in_sec": 0.0, "fade_out_sec": 0.0}}}, volume_progetto=0.9)
    wav = base / f"mix_{volume}.wav"
    SoundDesigner(None).render_mix(6.0, piano, None, wav)
    risultati[etichetta] = misura(wav)
    print(f"musica {etichetta} → {risultati[etichetta]:.1f} dB")
delta = risultati["0,42"] - risultati["0,17"]
print(f"differenza misurata: +{delta:.1f} dB (atteso +7,9 dB teorici: 20·log10(0,42/0,17) = {20*__import__('math').log10(0.42/0.17):.1f})")
