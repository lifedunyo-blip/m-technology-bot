"""M Technology -> Instagram (@mtechnology.uz): kuniga 1 ta post, 1 ta ovozli Reels (Sardor), 1 ta istoriya.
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
    return f"{title}\n\n{body}\n\nBarcha yangiliklar Telegram'da: @M_technology_uz\n\n{TAGS}"[:2100]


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


# ---------- Ovozli Reels ----------
async def _tts(text, path):
    import edge_tts
    await edge_tts.Communicate(text, VOICE, rate='+5%').save(path)


def reel_video(img, title, body):
    W, H, FPS, SR = 1080, 1920, 30, 44100
    d0 = tempfile.mkdtemp()
    text = speech(title, body)
    asyncio.run(_tts(text, f'{d0}/v.mp3'))
    pcm = subprocess.check_output(['ffmpeg', '-loglevel', 'error', '-i', f'{d0}/v.mp3', '-ac', '1', '-ar', str(SR),
                                   '-f', 's16le', '-'])
    n = len(pcm) // 2
    dur = n / SR + 1.2
    # musiqasiz, faqat ovoz (+ boshida 0.4 s jimlik)
    lead = int(0.4 * SR)
    with wave.open(f'{d0}/a.wav', 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(b'\0\0' * lead + pcm + b'\0\0' * int(0.8 * SR))
    # fon: rasm (sekin yaqinlashadi) yoki chiziqli fon
    p = _photo(img) if img else None
    big = _cover(p, 1200, 900) if p else None
    base = _bg(W, H)
    bd = ImageDraw.Draw(base)
    _brand(bd, 60, 150)
    f = _f(58)
    tl = _wrap(bd, title, f, W - 120, 4)
    for i, l in enumerate(tl):
        bd.text((60, 1080 + i * 76), l, font=f, fill=WH)
    bd.text((W // 2, H - 90), '@mtechnology.uz', font=_f(32, False), fill=GR, anchor='mm')
    words = text.split()
    chunks = [' '.join(words[i:i + 4]) for i in range(0, len(words), 4)]
    lens = [len(c) + 1 for c in chunks]
    tot = sum(lens)
    starts, acc = [], 0
    for L in lens:
        starts.append(0.4 + (n / SR) * acc / tot)
        acc += L
    frames = int(dur * FPS)
    enc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                            '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-i', f'{d0}/a.wav',
                            '-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-c:a', 'aac',
                            '-b:a', '128k', '-shortest', '-movflags', '+faststart', f'{d0}/o.mp4'],
                           stdin=subprocess.PIPE)
    cf = _f(52)
    last_k, last_frame = None, None
    for i in range(frames):
        t = i / FPS
        if big is not None:
            z = 1 + 0.12 * t / dur
            cw, ch = int(1200 / z), int(900 / z)
            x0, y0 = (1200 - cw) // 2, (900 - ch) // 2
            ph = big.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, 810), Image.BILINEAR)
        k = max([j for j, s in enumerate(starts) if s <= t] or [0])
        if big is None and k == last_k:
            enc.stdin.write(last_frame)
            continue
        im = base.copy()
        if big is not None:
            im.paste(ph, (0, 250))
        d = ImageDraw.Draw(im)
        if t >= 0.3:
            c = chunks[k]
            tw = d.textlength(c, font=cf)
            if tw > W - 120:
                cf2 = _f(int(52 * (W - 120) / tw))
                tw = d.textlength(c, font=cf2)
            else:
                cf2 = cf
            d.rounded_rectangle([W / 2 - tw / 2 - 30, 1560, W / 2 + tw / 2 + 30, 1660], 26, fill=OR)
            d.text((W / 2, 1610), c, font=cf2, fill=NAVY, anchor='mm')
        d.rectangle([0, 0, W * t / dur, 10], fill=OR)
        last_k, last_frame = k, im.tobytes()
        enc.stdin.write(last_frame)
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
    """Bitta yangilikni shu vaqt bo'lagiga mos ko'rinishda Instagram'ga joylaydi."""
    s = slot()
    img = fetch_img(img_url)
    log(f'Instagram ({s}): rasm {"bor" if img else "yoq"}')
    if s == 'post':
        media = feed_card(img, title)
    elif s == 'reel':
        media = reel_video(img, title, body)
    else:
        media = story_card(img, title)
    if dry:
        open('ig_test.' + ('mp4' if s == 'reel' else 'jpg'), 'wb').write(media)
        log(f'Instagram sinov: {len(media)} bayt tayyor, akkaunt: {whoami()}')
        return None
    if s == 'post':
        r = _publish({'image_url': upload(media, 'jpg', 'image/jpeg'), 'caption': caption(title, body)})
    elif s == 'reel':
        r = _publish({'video_url': upload(media, 'mp4', 'video/mp4'), 'media_type': 'REELS',
                      'caption': caption(title, body), 'share_to_feed': 'true'})
    else:
        r = _publish({'image_url': upload(media, 'jpg', 'image/jpeg'), 'media_type': 'STORIES'})
    log(f'Instagram {s}: joylandi ({r})')
    return r
