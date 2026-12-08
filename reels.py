import asyncio, math, subprocess, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont
W, H, FPS, SR = 1080, 1920, 30, 44100
OR, WH, NAVY, GR = (255, 138, 31), (255, 255, 255), (14, 22, 48), (170, 182, 210)
VOICE = "uz-UZ-SardorNeural"
SCENES = [
    ("Dronlar orolni sichqonlardan tozaladi.", "DRONLAR", ["Dronlar orolni", "sichqonlardan", "tozaladi"]),
    ("Avstraliyadagi Brauz orolida olti rotorli dron taxminan ikki yuz oltmish olti ming yetti yuzta yem granulasini tashladi.",
     "BROWSE OROLI", ["Olti rotorli dron", "taxminan 266 700 ta", "yem granulasi tashladi"]),
    ("Bir yil o'tgach o'tkazilgan kuzatuvlarda tirik sichqonlar topilmadi.", "BIR YIL O'TGACH", ["Tirik sichqonlar", "topilmadi"]),
    ("Em texnologiya. Obuna bo'ling!", "M TECHNOLOGY", ["@mtechnology.uz", "Obuna bo'ling!"]),
]

def font(size):
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size)

async def speak():
    import edge_tts
    for i, s in enumerate(SCENES):
        await edge_tts.Communicate(s[0], VOICE).save(f"v{i}.mp3")

def read_voice(i):
    cmd = ["ffmpeg", "-loglevel", "error", "-i", f"v{i}.mp3", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"]
    return np.frombuffer(subprocess.check_output(cmd), np.int16) / 32768

def drone(d, x, y, t):
    for ax, ay in [(-210, -35), (-125, -75), (125, -75), (210, -35)]:
        d.line([(x, y), (x + ax, y + ay)], fill=(32, 40, 62), width=16)
        w = 40 + 45 * abs(math.cos(t * 37 + ax))
        d.line([(x + ax - w, y + ay - 20), (x + ax + w, y + ay - 20)], fill=WH, width=7)
    d.ellipse([x - 95, y - 50, x + 95, y + 50], fill=(225, 232, 248))
    d.ellipse([x - 55, y - 40, x + 55, y + 10], fill=OR)
    d.rounded_rectangle([x - 48, y + 35, x + 48, y + 90], 14, fill=OR)

def island(d, t):
    d.rectangle([0, 1000, W, H], fill=(18, 86, 136))
    for j in range(12):
        y = 1030 + j * 75
        d.line([(x, y + 7 * math.sin(x / 55 + t * 2 + j)) for x in range(0, W + 30, 24)], fill=(70, 150, 190), width=4)
    d.ellipse([70, 1060, 1010, 1390], fill=(232, 208, 150))
    d.ellipse([160, 1095, 920, 1340], fill=(76, 150, 80))
    for i in range(34):
        a, r = i * 2.4, math.sqrt((i + .5) / 34)
        x, y = 540 + math.cos(a) * r * 320, 1210 + math.sin(a) * r * 90
        d.ellipse([x - 22, y - 30, x + 22, y + 14], fill=(46, 112, 62))

def mouse(d, x, y):
    d.line([(x - 90, y + 8), (x - 30, y)], fill=(240, 165, 175), width=5)
    d.ellipse([x - 40, y - 24, x + 30, y + 22], fill=(150, 150, 165))
    d.ellipse([x + 12, y - 22, x + 56, y + 14], fill=(150, 150, 165))
    d.ellipse([x + 16, y - 40, x + 40, y - 16], fill=(240, 165, 175))
    d.ellipse([x + 40, y - 10, x + 47, y - 3], fill=NAVY)

def label(d, y, text, size, color, box=NAVY):
    f = font(size)
    w = f.getlength(text) / 2 + 30
    d.rounded_rectangle([540 - w, y - size * .8, 540 + w, y + size * .8], 24, fill=box)
    d.text((540, y), text, font=f, fill=color, anchor="mm")

def frame(k, u, t, length):
    im = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(im)
    if k < 3:
        island(d, t)
    if k == 0:
        for i, (x, y) in enumerate([(330, 1180), (650, 1140), (520, 1270), (760, 1230)]):
            mouse(d, x + 30 * math.sin(t * 2.3 + i), y)
        drone(d, 540 - 800 * max(0, 1 - u / 1.5) ** 3, 850 + 14 * math.sin(t * 3), t)
    elif k == 1:
        x = 540 + 240 * math.sin(u * .8)
        for j in range(70):
            p = (t * .9 + j * .137) % 1
            px, py = x + ((j * 53) % 101 - 50) * (.5 + p * 3), 940 + p * p * 330
            d.ellipse([px - 7, py - 7, px + 7, py + 7], fill=(255, 190, 80))
        drone(d, x, 850, t)
    elif k == 2:
        mx, my = 540 + 270 * math.sin(u * 1.1), 1200 + 55 * math.sin(u * 2.2)
        d.ellipse([mx - 120, my - 120, mx + 120, my + 120], outline=WH, width=18)
        d.line([(mx + 88, my + 88), (mx + 190, my + 190)], fill=WH, width=36)
    else:
        drone(d, 540, 1100 + 22 * math.sin(t * 3), t)
    _, tag, lines = SCENES[k]
    label(d, 290, tag, 40, NAVY, OR)
    for i, line in enumerate(lines):
        if u > .2 + i * .25:
            label(d, 430 + i * 130, line, 68, OR if i == len(lines) - 1 else WH)
    words = SCENES[k][0] if k != 1 else "Avstraliyadagi Browse orolida olti rotorli dron taxminan 266 700 ta yem granulasini tashladi."
    words = words.replace("Em texnologiya", "M Technology").split()
    chunks = [" ".join(words[i:i + 3]) for i in range(0, len(words), 3)]
    v = u - .3
    if 0 <= v < length:
        label(d, 1500, chunks[min(len(chunks) - 1, int(v / length * len(chunks)))], 44, WH)
    d.text((540, 1600), "Chizma rasm: haqiqiy tasvir emas", font=font(26), fill=GR, anchor="mm")
    d.rectangle([0, 0, W * t / TOTAL, 10], fill=OR)
    return im

asyncio.run(speak())
voices = [read_voice(i) for i in range(len(SCENES))]
lengths = [len(v) / SR for v in voices]
scene_frames = [int((n + .9) * FPS) for n in lengths]
TOTAL = sum(scene_frames) / FPS
audio = np.zeros(int(TOTAL * SR) + SR)
t = np.arange(len(audio)) / SR
for f in (220, 261.6, 329.6):
    audio += .012 * np.sin(2 * np.pi * f * t)
start = 0
for v, n in zip(voices, scene_frames):
    i = int((start / FPS + .3) * SR)
    audio[i:i + len(v)] += v
    start += n
audio = np.clip(audio[:int(TOTAL * SR)], -1, 1)
with wave.open("audio.wav", "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((audio * 32767).astype(np.int16).tobytes())
enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920",
                        "-r", str(FPS), "-i", "-", "-i", "audio.wav", "-c:v", "libx264", "-preset", "veryfast",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", "reels.mp4"], stdin=subprocess.PIPE)
done = 0
for k, n in enumerate(scene_frames):
    for j in range(n):
        enc.stdin.write(frame(k, j / FPS, done / FPS, lengths[k]).tobytes())
        done += 1
enc.stdin.close()
assert enc.wait() == 0
