"""M Technology -> Instagram (@mtechnology.uz): kuniga 2 ta musiqali Reels + 1 ta video-istoriya (ovozsiz, ma'lumot izohda).
Turon botidan butunlay alohida: o'z kaliti (IG_PAGE_TOKEN), o'z Instagram ID si, o'z GitHub reposi."""
import os, io, re, json, time, math, wave, asyncio, subprocess, tempfile, urllib.request, urllib.error, urllib.parse
from PIL import Image, ImageDraw, ImageFont, ImageFilter

GRAPH = 'https://graph.facebook.com/v25.0'
IG_ID = os.environ.get('IG_USER_ID', '17841445367112953')  # mtechnology.uz
TAG, KEEP = 'ig-media', 12
NAVY, OR, WH, GR = (14, 22, 48), (255, 138, 31), (255, 255, 255), (170, 182, 210)
FB = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
FR = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
VOICE = 'uz-UZ-SardorNeural'
TAGS = '#texnologiya #sunniyintellekt #robot #gadjet #innovatsiya #mtechnology'


def enabled():
    return bool(os.environ.get('IG_PAGE_TOKEN')) and bool(os.environ.get('GITHUB_TOKEN'))


def slot():
    """Toshkent vaqti bo'yicha: ertalab — post, kunduzi — Reels, kechqurun — istoriya."""
    s = os.environ.get('IG_SLOT', '').strip()
    if s:
        return s
    h = time.gmtime(time.time() + 5 * 3600).tm_hour
    return 'post' if h < 13 else ('reel' if h < 18 else 'story')


# ---------- HTTP ----------
def _req(url, data=None, headers=None, method=None):
    h = dict(headers or {})
    body = None
    if data is not None:
        if isinstance(data, (bytes, bytearray)):
            body = bytes(data)
        else:
            body = urllib.parse.urlencode(data).encode()
            h.setdefault('Content-Type', 'application/x-www-form-urlencoded')
    r = urllib.request.Request(url, data=body, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=120) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'HTTP {e.code}: {e.read().decode("utf-8", "ignore")[:300]}') from None


def _fb(path, data=None, method=None):
    return _req(GRAPH + path, data, {'Authorization': 'Bearer ' + os.environ['IG_PAGE_TOKEN']}, method)


def _gh(url, data=None, method=None, ctype=None):
    h = {'Authorization': 'Bearer ' + os.environ['GITHUB_TOKEN'], 'Accept': 'application/vnd.github+json',
         'User-Agent': 'm-technology-bot'}
    if ctype:
        h['Content-Type'] = ctype
    if isinstance(data, dict):
        data = json.dumps(data).encode()
        h['Content-Type'] = 'application/json'
    return _req(url, data, h, method)


def upload(data, ext, ctype):
    """Faylni ochiq havolaga qo'yadi (shu reponing GitHub Release'i), eskilarini o'chiradi."""
    repo = os.environ.get('GITHUB_REPOSITORY', 'lifedunyo-blip/m-technology-bot')
    base = f'https://api.github.com/repos/{repo}'
    try:
        rel = _gh(f'{base}/releases/tags/{TAG}')
    except RuntimeError as e:
        if '404' not in str(e):
            raise
        rel = _gh(f'{base}/releases', {'tag_name': TAG, 'name': 'Instagram media (avtomatik)',
                                       'body': "Instagram uchun vaqtinchalik fayllar.", 'prerelease': True}, 'POST')
    for a in sorted(_gh(f"{base}/releases/{rel['id']}/assets?per_page=100"), key=lambda a: a['created_at'])[:-KEEP]:
        try:
            _gh(f"{base}/releases/assets/{a['id']}", method='DELETE')
        except Exception:
            pass
    up = rel['upload_url'].split('{')[0] + f'?name=mtech_{int(time.time())}.{ext}'
    return _gh(up, data, 'POST', ctype)['browser_download_url']


def _wait(cid, tries=60, pause=5):
    for _ in range(tries):
        st = _fb(f'/{cid}?fields=status_code').get('status_code')
        if st == 'FINISHED':
            return
        if st == 'ERROR':
            raise RuntimeError('Instagram faylni qabul qilmadi')
        time.sleep(pause)
    raise RuntimeError("Instagram fayli tayyor bo'lmadi")


def _publish(params):
    cid = _fb(f'/{IG_ID}/media', params, 'POST')['id']
    _wait(cid, 60 if 'video_url' in params else 20, 5 if 'video_url' in params else 3)
    return _fb(f'/{IG_ID}/media_publish', {'creation_id': cid}, 'POST').get('id')


def whoami():
    return _fb(f'/{IG_ID}?fields=username,followers_count,media_count')


# ---------- Matn ----------
def caption(title, body):
    return (f"{title}\n\n{body}\n\n💬 Siz bu haqda nima deysiz? Fikringizni izohda yozing 👇\n\n"
            f"Barcha yangiliklar Telegram'da: @M_technology_uz\n\n{TAGS}")[:2100]


def speech(title, body):
    t = f"{title}. {body}"
    t = re.sub(r'https?://\S+', '', t)
    t = re.sub(r'[«»"“”()\[\]]', '', t)
    if len(t) > 520:  # ~30 soniya
        cut = t[:520]
        t = cut[:max(cut.rfind('. '), cut.rfind('! '), cut.rfind('? ')) + 1] or cut
    return t.strip() + " M Technology. Obuna bo'ling!"


# ---------- Rasm ----------
def _f(size, bold=True):
    return ImageFont.truetype(FB if bold else FR, size)


def _wrap(d, text, font, width, max_lines):
    words, lines, cur = text.split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if d.textlength(t, font=font) <= width:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip('.,;:') + '…'
    return lines


def _photo(data):
    try:
        im = Image.open(io.BytesIO(data)).convert('RGB')
        return im if im.width >= 300 else None
    except Exception:
        return None


def _cover(im, W, H):
    s = max(W / im.width, H / im.height)
    im = im.resize((math.ceil(im.width * s), math.ceil(im.height * s)), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2
    return im.crop((x, y, x + W, y + H))


def _bg(W, H):
    im = Image.new('RGB', (W, H), NAVY)
    d = ImageDraw.Draw(im)
    for i in range(0, W + H, 90):  # yengil chiziqli fon
        d.line([(i, 0), (i - H, H)], fill=(22, 34, 70), width=3)
    return im


def _brand(d, x, y):
    f = _f(34)
    w = d.textlength('M TECHNOLOGY', font=f)
    d.rounded_rectangle([x, y, x + w + 44, y + 62], 18, fill=OR)
    d.text((x + 22, y + 31), 'M TECHNOLOGY', font=f, fill=NAVY, anchor='lm')


def feed_card(img, title):
    W, H, PH = 1080, 1350, 860
    im = _bg(W, H)
    p = _photo(img) if img else None
    if p:
        im.paste(_cover(p, W, PH), (0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([0, PH, W, H], fill=NAVY)
    d.rectangle([0, PH, W, PH + 10], fill=OR)
    _brand(d, 50, PH - 90 if p else 80)
    f = _f(54)
    lines = _wrap(d, title, f, W - 100, 5 if p else 9)
    y0 = PH + 60 if p else 260
    for i, l in enumerate(lines):
        d.text((50, y0 + i * 72), l, font=f, fill=WH)
    d.text((50, H - 60), '@mtechnology.uz', font=_f(30, False), fill=GR)
    out = io.BytesIO()
    im.save(out, 'JPEG', quality=92)
    return out.getvalue()


def story_card(img, title):
    W, H = 1080, 1920
    p = _photo(img) if img else None
    im = _cover(p, W, H).filter(ImageFilter.GaussianBlur(40)) if p else _bg(W, H)
    im = Image.blend(im, Image.new('RGB', (W, H), NAVY), 0.55)
    d = ImageDraw.Draw(im)
    if p:
        ph = _cover(p, 960, 720)
        im.paste(ph, (60, 420))
    _brand(d, 60, 280)
    f = _f(60)
    for i, l in enumerate(_wrap(d, title, f, W - 120, 6)):
        d.text((60, 1200 + i * 80), l, font=f, fill=WH)
    d.rounded_rectangle([60, 1720, W - 60, 1820], 30, fill=OR)
    d.text((W // 2, 1770), "Batafsil Telegram'da: @M_technology_uz", font=_f(38), fill=NAVY, anchor='mm')
    out = io.BytesIO()
    im.save(out, 'JPEG', quality=92)
    return out.getvalue()


# ---------- Musiqali video (ovozsiz, @technology uslubida) ----------
FC = '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf'


def _fc(size):
    try:
        return ImageFont.truetype(FC, size)
    except OSError:
        return ImageFont.truetype(FB, size)


def music(seconds, sr=44100, seed=0):
    """O'zimiz yaratgan (mualliflik huquqisiz) jarangdor texno fon musiqasi: pad + arpedjio + yengil ritm."""
    import numpy as np
    rng = np.random.default_rng(seed)
    n = int(seconds * sr)
    t = np.arange(n) / sr
    bpm = 112
    beat = 60 / bpm
    progs = [[(220.0, 261.6, 329.6), (174.6, 220.0, 261.6), (261.6, 329.6, 392.0), (196.0, 246.9, 293.7)],
             [(196.0, 246.9, 293.7), (220.0, 261.6, 329.6), (174.6, 220.0, 261.6), (261.6, 329.6, 392.0)],
             [(246.9, 293.7, 370.0), (196.0, 246.9, 293.7), (220.0, 277.2, 329.6), (185.0, 220.0, 277.2)]]
    prog = progs[seed % len(progs)]
    bar = beat * 4
    out = np.zeros(n)
    for k in range(int(seconds / bar) + 1):
        a, b = int(k * bar * sr), min(n, int((k + 1) * bar * sr))
        if a >= n:
            break
        ch = prog[k % len(prog)]
        tt = t[a:b] - k * bar
        env = np.minimum(1, tt / 0.3) * np.minimum(1, (bar - tt) / 0.3)
        for f in ch:  # yumshoq pad
            out[a:b] += 0.10 * env * (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * f * 2.004 * tt))
        out[a:b] += 0.12 * env * np.sin(2 * np.pi * ch[0] / 2 * tt)  # bas
        step = beat / 2  # arpedjio (sakkizlik notalar)
        for m in range(8):
            s0 = a + int(m * step * sr)
            s1 = min(b, s0 + int(step * sr))
            if s0 >= b:
                break
            f = ch[m % 3] * (2 if m % 4 == 3 else 1)
            u = np.arange(s1 - s0) / sr
            out[s0:s1] += 0.09 * np.exp(-u * 9) * np.sin(2 * np.pi * f * 2 * u)
    for m in range(int(seconds / beat) + 1):  # yengil ritm
        s0 = int(m * beat * sr)
        if s0 >= n:
            break
        u = np.arange(min(n - s0, int(0.25 * sr))) / sr
        out[s0:s0 + len(u)] += 0.35 * np.exp(-u * 18) * np.sin(2 * np.pi * (55 + 90 * np.exp(-u * 30)) * u)  # kik
        h0 = s0 + int(beat / 2 * sr)
        if h0 < n:
            L = min(n - h0, int(0.05 * sr))
            out[h0:h0 + L] += 0.05 * np.exp(-np.arange(L) / sr * 80) * rng.standard_normal(L)  # hi-hat
    out *= np.minimum(1, t / 1.0) * np.minimum(1, (seconds - t) / 1.5)
    out = out / (np.abs(out).max() or 1) * 0.30  # past-o'rta balandlik
    return (out * 32767).astype(np.int16).tobytes()


_STOP = {'va', 'bilan', 'uchun', 'bu', 'u', 'bir', 'yangi', 'endi', 'ham', 'qanday', 'nima', 'eng', 'yil', 'yilda'}


def _hot(word, i):
    """Ajratib ko'rsatiladigan so'z: raqam, brend/nom (katta harf bilan) yoki birinchi muhim so'z."""
    w = word.strip('.,:;!?«»"()')
    return bool(re.search(r'\d', w)) or (i > 0 and w[:1].isupper() and w.lower() not in _STOP)


def headline_layer(title, W, H, top):
    """Katta, qalin, BOSH HARFLI sarlavha; muhim so'zlar to'q sariq. RGBA qatlam + qatorlar soni."""
    words = title.split()
    hot = [_hot(w, i) for i, w in enumerate(words)]
    if ':' in title:  # "Neuralink: ..." — ikki nuqtagacha bo'lgan nom ham ajratiladi
        for i, w in enumerate(words):
            hot[i] = True
            if w.endswith(':'):
                break
    if not any(hot) and words:
        hot[0] = True
    up = [w.upper() for w in words]
    size = 118
    while size > 60:
        f = _fc(size)
        d = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
        lines, cur = [], []
        for k, w in enumerate(up):
            test = ' '.join(up[j] for j in cur + [k])
            if cur and d.textlength(test, font=f) > W - 100:
                lines.append(cur)
                cur = [k]
            else:
                cur.append(k)
        if cur:
            lines.append(cur)
        if len(lines) * size * 1.05 <= H - top - 220:
            break
        size -= 8
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    y = top
    rows = []
    for ln in lines:
        x = 50
        for k in ln:
            txt = up[k]
            d.text((x + 4, y + 4), txt, font=f, fill=(0, 0, 0, 160))
            d.text((x, y), txt, font=f, fill=OR + (255,) if hot[k] else WH + (255,))
            x += d.textlength(txt + ' ', font=f)
        rows.append((y, y + int(size * 1.05)))
        y += int(size * 1.05)
    return lay, rows


def video(img, title, seconds=12, story=False):
    """Ovozsiz musiqali vertikal video: to'liq ekran rasm (sekin yaqinlashadi) + katta sarlavha."""
    import numpy as np
    W, H, FPS, SR = 1080, 1920, 30, 44100
    d0 = tempfile.mkdtemp()
    with wave.open(f'{d0}/a.wav', 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(music(seconds, SR, seed=int(time.time() // 86400) + (1 if story else 0)))
    p = _photo(img) if img else None
    big = _cover(p, 1188, 2112) if p else _bg(1188, 2112)
    # pastdan qorayadigan soya (matn o'qilishi uchun)
    g = np.zeros((H, W, 4), np.uint8)
    ys = np.arange(H)
    a = np.clip((ys - H * 0.35) / (H * 0.45), 0, 1) ** 1.3 * 235
    g[..., 3] = a[:, None].astype(np.uint8)
    shade = Image.fromarray(g, 'RGBA')
    top = int(H * 0.56)
    lay, rows = headline_layer(title, W, H, top)
    tag = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(tag)
    _brand(td, 50, top - 100)
    td.text((W // 2, H - 70), "Batafsil — izohda" if not story else "Batafsil Telegram'da: @M_technology_uz",
            font=_f(34), fill=(235, 235, 245, 255), anchor='mm')
    frames = int(seconds * FPS)
    enc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                            '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-i', f'{d0}/a.wav',
                            '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', '-pix_fmt', 'yuv420p',
                            '-c:a', 'aac', '-b:a', '128k', '-shortest', '-movflags', '+faststart', f'{d0}/o.mp4'],
                           stdin=subprocess.PIPE)
    for i in range(frames):
        tt = i / FPS
        z = 1.1 - 0.1 * tt / seconds  # sekin uzoqlashish
        cw, ch = int(1188 / 1.1 * z), int(2112 / 1.1 * z)
        x0, y0 = (1188 - cw) // 2, (2112 - ch) // 2
        im = big.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BILINEAR).convert('RGBA')
        im.alpha_composite(shade)
        im.alpha_composite(tag)
        # sarlavha qatorlari birin-ketin pastdan chiqadi
        for r, (ya, yb) in enumerate(rows):
            u = min(1.0, max(0.0, (tt - 0.25 - 0.18 * r) / 0.35))
            if u <= 0:
                continue
            piece = lay.crop((0, ya, W, yb + 10))
            if u < 1:
                al = piece.getchannel('A').point(lambda v, u=u: int(v * u))
                piece.putalpha(al)
            im.alpha_composite(piece, (0, ya + int((1 - u) * 40)))
        dd = ImageDraw.Draw(im)
        dd.rectangle([0, 0, W * tt / seconds, 8], fill=OR)
        enc.stdin.write(im.convert('RGB').tobytes())
    enc.stdin.close()
    if enc.wait():
        raise RuntimeError("video yig'ilmadi")
    return open(f'{d0}/o.mp4', 'rb').read()


# ---------- Asosiy ----------
def fetch_img(url):
    if not url:
        return None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=40) as r:
            d = r.read()
        return d if len(d) > 15000 else None
    except Exception:
        return None


def run(title, body, img_url, dry=False, log=print):
    """Bitta yangilik -> Instagram: ertalab va kunduzi musiqali Reels, kechqurun video-istoriya (ovozsiz)."""
    s = slot()
    img = fetch_img(img_url)
    log(f'Instagram ({s}): rasm {"bor" if img else "yoq"}')
    media = video(img, title, story=(s == 'story'))
    if dry:
        open('ig_test.mp4', 'wb').write(media)
        log(f'Instagram sinov: {len(media)} bayt tayyor, akkaunt: {whoami()}')
        return None
    url = upload(media, 'mp4', 'video/mp4')
    if s == 'story':
        r = _publish({'video_url': url, 'media_type': 'STORIES'})
    else:
        r = _publish({'video_url': url, 'media_type': 'REELS', 'caption': caption(title, body), 'share_to_feed': 'true'})
    log(f'Instagram {s}: joylandi ({r})')
    return r
