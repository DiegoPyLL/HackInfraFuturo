"""Une la captura de pantalla (grab2/rec.mkv) con la voz de AnIA y recorta: uv run --with pillow python post.py"""
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image

FF = "C:/Users/Marbeck-Two/AppData/Local/uv/cache/archive-v0/87AM47TouWushA7O/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe"
D = Path("grab2")
m = json.loads((D / "meta.json").read_text(encoding="utf-8"))
VOL = float(sys.argv[1]) if len(sys.argv) > 1 else 0.9

# 1. el destello magenta: su primer cuadro fija la hora del video
fr = D / "fr"
fr.mkdir(exist_ok=True)
for f in fr.glob("*.png"):
    f.unlink()
subprocess.run([FF, "-loglevel", "error", "-t", "12", "-i", str(D / "rec.mkv"), "-vf", "scale=64:-1",
                str(fr / "%05d.png")], check=True)
vF = None
for i, f in enumerate(sorted(fr.glob("*.png"))):
    r, g, b = Image.open(f).convert("RGB").resize((1, 1)).getpixel((0, 0))
    if r > 230 and g < 40 and b > 230:
        vF = i / 30
        break
assert vF is not None, "no se encontró el destello"
vt = lambda wall: vF + (wall - m["tFlash"]) / 1000
inicio, fin = vt(m["corte"]), vt(m["fin"])
cA = inicio + m["T_ENV"] + 9
cB = cA + m["OFF"]
print(f"destello {vF:.2f}s · inicio {inicio:.2f} · quitar {cA:.2f}-{cB:.2f} · fin {fin:.2f}")

# 2. tramos de voz: de cada «playing» a su pausa o fin
tramos = []
abierto = {}
for ev in m["eventos"]:
    if ev["tipo"] == "playing":
        abierto[ev["id"]] = ev
    elif ev["tipo"] in ("pause", "ended") and ev["id"] in abierto:
        a = abierto.pop(ev["id"])
        tramos.append((ev["id"], vt(a["t"]), a["pos"], (ev["t"] - a["t"]) / 1000))
for id_, a in abierto.items():
    tramos.append((id_, vt(a["t"]), a["pos"], (m["fin"] - a["t"]) / 1000))
tramos = [t for t in tramos if (D / f"voz_{t[0]}.mp3").exists() and t[3] > 0.2]
print("tramos de voz:", [(i, round(s, 1), round(d, 1)) for i, s, _, d in tramos])

entradas = ["-i", str(D / "rec.mkv")]
filtros = []
for k, (id_, s, pos, dur) in enumerate(tramos, start=1):
    entradas += ["-i", str(D / f"voz_{id_}.mp3")]
    filtros.append(f"[{k}:a]atrim=start={pos:.3f}:duration={dur:.3f},asetpts=PTS-STARTPTS,"
                   f"aresample=48000,adelay={int(s * 1000)}:all=1,volume={VOL}[v{k}]")
n = len(tramos)
total = fin + 1
filtros.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={total:.3f}[sil]")
filtros.append("[sil]" + "".join(f"[v{k}]" for k in range(1, n + 1)) +
               f"amix=inputs={n + 1}:normalize=0:duration=first[voz]")
filtros.append("[voz]asplit=2[vz1][vz2]")
# mismos cortes en imagen y sonido
filtros.append(f"[0:v]trim={inicio:.3f}:{cA:.3f},setpts=PTS-STARTPTS[a];[0:v]trim={cB:.3f}:{fin:.3f},setpts=PTS-STARTPTS[b];"
               f"[a][b]concat=n=2:v=1:a=0[v]")
for nombre, src in (("x", "vz1"), ("y", "vz2")):
    filtros.append(f"[{src}]asplit=2[{nombre}1][{nombre}2];[{nombre}1]atrim={inicio:.3f}:{cA:.3f},asetpts=PTS-STARTPTS[{nombre}a];"
                   f"[{nombre}2]atrim={cB:.3f}:{fin:.3f},asetpts=PTS-STARTPTS[{nombre}b];"
                   f"[{nombre}a][{nombre}b]concat=n=2:v=0:a=1[{nombre}]")
subprocess.run([FF, "-loglevel", "error", "-y", *entradas, "-filter_complex", ";".join(filtros),
                "-map", "[v]", "-map", "[x]", "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
                "-r", "30", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "demo-estacion-central-con-voz.mp4",
                "-map", "[y]", "-c:a", "pcm_s16le", "voz-ania.wav"], check=True)
subprocess.run([FF, "-loglevel", "error", "-y", "-i", "demo-estacion-central-con-voz.mp4", "-an", "-c:v", "copy",
                "demo-estacion-central-sin-voz.mp4"], check=True)
print("listo")
