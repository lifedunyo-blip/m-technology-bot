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
def caption(title, body, hook=None):
    return ((f"{hook} ⚡\n\n" if hook else '') + f"{title}\n\n{body}\n\n💬 Siz bu haqda nima deysiz? Fikringizni izohda yozing 👇\n"
            f"➕ Obuna bo'ling — har kuni eng yangi texnologiyalar: @mtechnology.uz\n\n"
            f"Barcha yangiliklar Telegram'da: @M_technology_uz\n\n{TAGS}")[:2100]


def speech(title, body, limit=int(os.environ.get('VOICE_LIMIT', '700'))):
    """Farruh o'qiydigan matn: sarlavha + yangilik to'liq (oxirigacha, ~700 belgigacha)."""
    t = f"{title.rstrip('.!?')}. {body}"
    t = re.sub(r'https?://\S+', '', t)
    t = re.sub(r'[«»"“”()\[\]]', '', t)
    t = re.sub(r'\s+', ' ', t).strip()
    if len(t) > limit:
        cut = t[:limit]
        k = max(cut.rfind('. '), cut.rfind('! '), cut.rfind('? '))
        t = cut[:k + 1] if k > 60 else cut[:cut.rfind(' ')] + '.'
    return t.strip()


# ---------- Ovoz: Farruh (VoiceLab) ----------
VL_BASE = 'https://api.voicelab.uz'
VL_VOICE = os.environ.get('AISHA_VOICE_ID', 'voice_nAjmViMRQm1qQxVuYSdHeuKk')  # Farruh
VL_SPEED = float(os.environ.get('AISHA_SPEED', '1.1'))
USAGE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'voice_usage.json')
_TTS = {}
_U = ['', 'bir', 'ikki', 'uch', 'to‘rt', 'besh', 'olti', 'yetti', 'sakkiz', 'to‘qqiz']
_T = ['', 'o‘n', 'yigirma', 'o‘ttiz', 'qirq', 'ellik', 'oltmish', 'yetmish', 'sakson', 'to‘qson']
_BIG = [(10 ** 9, 'milliard'), (10 ** 6, 'million'), (1000, 'ming')]


def _num(n):
    if n == 0:
        return 'nol'
    out = []
    for v, w in _BIG:
        if n >= v:
            q, n = divmod(n, v)
            out.append(_num(q) + ' ' + w)
    if n >= 100:
        q, n = divmod(n, 100)
        out.append('yuz' if q == 1 else _U[q] + ' yuz')
    if n >= 10:
        out.append(_T[n // 10]); n %= 10
    if n:
        out.append(_U[n])
    return ' '.join(out)


def _ord(words):
    return words + ('nchi' if words[-1] in 'aeiou' else 'inchi')


def say_numbers(t):
    """Raqamlarni o'qiladigan so'zga aylantiradi (Turon bilan bir xil qoidalar)."""
    t = re.sub(r'(?<=\d)[ \u00a0](?=\d{3}\b)', '', t)
    t = re.sub(r'(\d+)[.,](\d+)\s*%', lambda m: f"{_num(int(m.group(1)))} butun {_num(int(m.group(2)))} foiz", t)
    t = re.sub(r'(\d+)\s*%', lambda m: _num(int(m.group(1))) + ' foiz', t)
    t = re.sub(r'(\d+)[.,](\d+)', lambda m: f"{_num(int(m.group(1)))} butun {_num(int(m.group(2)))}", t)
    t = re.sub(r'\b(\d+)-(?=[^\W\d])', lambda m: _ord(_num(int(m.group(1)))) + ' ', t)
    t = re.sub(r'\b(\d{4})\s+(?=yil(?!lik))', lambda m: _ord(_num(int(m.group(1)))) + ' ', t, flags=re.I)
    t = re.sub(r'\b([1-9]|[12]\d|3[01])\s+(?=(yanvar|fevral|mart|aprel|may|iyun|iyul|avgust|sentabr|oktabr|noyabr|dekabr)\w*)',
               lambda m: _ord(_num(int(m.group(1)))) + ' ', t, flags=re.I)
    t = re.sub(r'(?<!\d)(\d{1,12})(?!\d)([^\W\d])?', lambda m: _num(int(m.group(1))) + (' ' + m.group(2) if m.group(2) else ''), t)
    return re.sub(r'  +', ' ', t)


def _vl(path, key, body=None, extra=None):
    h = {'Authorization': 'Bearer ' + key, 'User-Agent': 'm-technology-bot/1.0'}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h['Content-Type'] = 'application/json'
    h.update(extra or {})
    req = urllib.request.Request(VL_BASE + path if path.startswith('/') else path, data=data, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=150) as r:
            return r.status, r.headers.get('Content-Type', ''), r.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'VoiceLab {e.code}: {e.read()[:300]!r}')


def _vl_tts(text, key):
    import uuid
    body = {'text': text, 'language': 'uz', 'voice_id': VL_VOICE}
    if VL_SPEED != 1:
        body['speed'] = VL_SPEED
    st, ct, data = _vl('/v1/tts', key, body, {'Idempotency-Key': 'mtech-' + uuid.uuid4().hex})
    if st == 200 and 'audio' in ct:
        return data
    j = json.loads(data)
    url = j.get('status_url') or f"/v1/tts/generations/{j.get('id')}"
    for _ in range(90):
        time.sleep(2)
        g = json.loads(_vl(url, key)[2])
        if g.get('status') == 'completed':
            with urllib.request.urlopen(g['audio_url'], timeout=120) as r:
                return r.read()
        if g.get('status') == 'failed':
            raise RuntimeError('VoiceLab failed: ' + str(g.get('error'))[:200])
    raise RuntimeError('VoiceLab: kutish vaqti tugadi')


def _usage(add=0, err=None):
    """Kredit hisobi (M Tech o'zi sarflagani). Turon bilan bitta tarif — kunlik tekshiruv ikkalasini qo'shib hisoblaydi."""
    try:
        u = json.load(open(USAGE_FILE, encoding='utf-8'))
    except Exception:
        u = {}
    tl = time.gmtime(time.time() + 5 * 3600)
    m = time.strftime('%Y-%m', tl)
    if u.get('month') != m:
        u = {'month': m, 'chars': 0}
    if add:
        u['chars'] = u.get('chars', 0) + add
        u['ok_at'] = time.strftime('%Y-%m-%d %H:%M', tl)
    if err:
        u['fail'] = err[:300]
        u['fail_at'] = time.strftime('%Y-%m-%d %H:%M', tl)
    try:
        json.dump(u, open(USAGE_FILE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass


def farruh(text, log=print):
    """Matn -> (44.1 kHz mono int16 bayt, davomiylik, [[so'z, boshi, oxiri], ...]) yoki None (kalit yo'q / xato)."""
    key = os.environ.get('AISHA_API_KEY', '').strip()
    if not key or not text:
        return None
    if text in _TTS:
        return _TTS[text]
    try:
        spoken = re.sub(r'\s*[,;:]\s*', ' ', say_numbers(text))
        spoken = re.sub(r'\s+—\s+', ' ', spoken)
        spoken = re.sub(r'  +', ' ', spoken).strip()
        for _i in range(3):  # VoiceLab vaqtinchalik xatosi (504 timeout) bo'lsa qayta urinadi (18.12)
            try:
                raw = _vl_tts(spoken, key)
                break
            except Exception as e:
                if _i == 2 or not re.search(r'timeout|retryable|50[234]|kutish', str(e), re.I):
                    raise
                log(f'Farruh ovozi: qayta urinish ({str(e)[:120]})')
                time.sleep(20)
        d0 = tempfile.mkdtemp()
        open(f'{d0}/r', 'wb').write(raw)
        pcm = subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{d0}/r', '-af',
                              'silenceremove=start_periods=1:start_threshold=-45dB,areverse,'
                              'silenceremove=start_periods=1:start_threshold=-45dB,areverse',
                              '-ar', '44100', '-ac', '1', '-f', 's16le', '-'], check=True, capture_output=True).stdout
        dur = len(pcm) / 2 / 44100
        if dur < 2:
            raise RuntimeError('ovoz juda qisqa chiqdi')
        toks = text.split()
        wts = [len(w) + (4 if re.search(r'[.!?…]$', w) else 2 if re.search(r'[,;:]$', w) else 0) + 1 for w in toks]
        tot, acc, words = sum(wts) or 1, 0.0, []
        for w, k in zip(toks, wts):
            s = dur * acc / tot
            acc += k
            words.append([w, s, dur * acc / tot])
        _usage(add=len(spoken))
        log(f'Farruh ovozi: {dur:.1f} s, {len(spoken)} belgi')
        _TTS[text] = (pcm, dur, words)
        return _TTS[text]
    except Exception as e:
        log(f"Farruh ovozi bo'lmadi (musiqa bilan davom etaman): {str(e)[:300]}")
        _usage(err=str(e))
        return None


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


CTA_S = 2.2  # video oxirida "OBUNA BO'LING" kartasi (soniya)


def _cta_png(path, W=1080, H=1920):
    """Yakuniy chaqiriq: obuna bo'lish (Instagram statistikasi: oxirida chaqiriq yo'q edi)."""
    im = Image.new('RGBA', (W, H), (0, 0, 0, 175))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((90, 760, W - 90, 1160), 48, fill=OR)
    d.text((W // 2, 870), "OBUNA BO'LING", font=_f(84), fill='white', anchor='mm')
    d.text((W // 2, 975), 'Eng yangi texnologiyalar', font=_f(48), fill='white', anchor='mm')
    d.text((W // 2, 1040), 'har kuni — @mtechnology.uz', font=_f(48), fill='white', anchor='mm')
    im.save(path)
    return im


def _soundtrack(path, seconds, story=False, voice=None, lead=0.6):
    """Fon musiqasi; voice berilsa Farruh o'qiydi va video uzunligi ovozga moslanadi (musiqa pastroq)."""
    import numpy as np
    SR = 44100
    seed = int(time.time() // 86400) + (1 if story else 0)
    vo = farruh(voice) if voice else None
    if vo:
        pcm, vdur, _ = vo
        seconds = lead + vdur + 0.4 + CTA_S
        mus = np.frombuffer(music(seconds, SR, seed=seed), np.int16).astype(np.float32) * 0.42
        v = np.frombuffer(pcm, np.int16).astype(np.float32)
        a0 = int(lead * SR)
        n = min(len(v), len(mus) - a0)
        mus[a0:a0 + n] += v[:n] * 0.95
        mix = np.clip(mus, -32767, 32767).astype(np.int16).tobytes()
    else:
        seconds += CTA_S
        mix = music(seconds, SR, seed=seed)
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(mix)
    return seconds, vo


def video(img, title, seconds=12, story=False, voice=None):
    """Ovozsiz musiqali vertikal video: to'liq ekran rasm (sekin yaqinlashadi) + katta sarlavha."""
    import numpy as np
    W, H, FPS, SR = 1080, 1920, 30, 44100
    d0 = tempfile.mkdtemp()
    seconds, _ = _soundtrack(f'{d0}/a.wav', seconds, story, voice)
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
    cta = _cta_png(f'{d0}/cta.png')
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
        if tt >= seconds - CTA_S:
            im.alpha_composite(cta)
        dd = ImageDraw.Draw(im)
        dd.rectangle([0, 0, W * tt / seconds, 8], fill=OR)
        enc.stdin.write(im.convert('RGB').tobytes())
    enc.stdin.close()
    if enc.wait():
        raise RuntimeError("video yig'ilmadi")
    return open(f'{d0}/o.mp4', 'rb').read()


# ---------- Haqiqiy video (Pexels bepul kutubxonasi / NASA) + subtitr ----------
def _ua():
    return {'User-Agent': 'Mozilla/5.0 (m-technology-bot)'}


def stock_video(q):
    """Mavzuga mos bepul video: Pixabay (Content License — bepul, ruxsatsiz) yoki Pexels. (bayt, manba) qaytaradi."""
    import random
    qs = [q] + ([q.split()[-1]] if q and len(q.split()) > 1 else [])
    rnd = random.Random(int(time.time() // 3600))
    pk = os.environ.get('PIXABAY_API_KEY', '').strip()
    for qq in (qs if pk and q else []):
        try:
            r = _req('https://pixabay.com/api/videos/?' + urllib.parse.urlencode(
                {'key': pk, 'q': qq[:100], 'safesearch': 'true', 'per_page': 20, 'order': 'popular'}), headers=_ua())
        except Exception as e:
            print('Pixabay xatosi:', e)
            continue
        hits = [h for h in r.get('hits', []) if h.get('duration', 0) >= 6]
        top = hits[:6]
        rnd.shuffle(top)
        for h in top:
            v = h.get('videos', {})
            f = next((v[k] for k in ('medium', 'large', 'small') if v.get(k, {}).get('url') and 0 < v[k].get('size', 0) < 60_000_000), None)
            if not f:
                continue
            try:
                with urllib.request.urlopen(urllib.request.Request(f['url'], headers=_ua()), timeout=120) as resp:
                    data = resp.read()
                if len(data) > 200000:
                    return data, 'Video: ' + (h.get('user') or 'Pixabay') + ' / Pixabay'
            except Exception as e:
                print('Pixabay video yuklanmadi:', e)
    key = os.environ.get('PEXELS_API_KEY', '').strip()
    for qq in (qs if key and q else []):
        try:
            r = _req('https://api.pexels.com/videos/search?' + urllib.parse.urlencode(
                {'query': qq, 'orientation': 'portrait', 'per_page': 15, 'size': 'medium'}), headers=dict(_ua(), Authorization=key))
        except Exception as e:
            print('Pexels xatosi:', e)
            continue
        top = [v for v in r.get('videos', []) if v.get('duration', 0) >= 6][:6]
        rnd.shuffle(top)
        for v in top:
            files = [f for f in v.get('video_files', []) if f.get('file_type') == 'video/mp4' and f.get('height')
                     and f['height'] >= 1280]
            if not files:
                continue
            f = min(files, key=lambda f: abs(f['height'] - 1920))
            try:
                with urllib.request.urlopen(urllib.request.Request(f['link'], headers=_ua()), timeout=120) as resp:
                    data = resp.read()
                if len(data) > 200000:
                    return data, 'Video: ' + (v.get('user') or {}).get('name', 'Pexels') + ' / Pexels'
            except Exception as e:
                print('Pexels video yuklanmadi:', e)
    return None


def page_video(url):
    """Yangilik sahifasining o'z videosi (og:video yoki <video>/<source> .mp4) — rasmiy manbadan. YouTube olinmaydi."""
    if not url or 'youtube.com' in url or 'youtu.be' in url:
        return None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=_ua()), timeout=40) as r:
            page = r.read(3_000_000).decode('utf-8', 'replace')
    except Exception as e:
        print('Sahifa ochilmadi:', e)
        return None
    import html as _h
    cands = []
    for m in re.finditer(r'<meta[^>]+(?:property|name)=["\'](?:og:video(?::secure_url|:url)?|twitter:player:stream)["\'][^>]*>', page, re.I):
        c = re.search(r'content=["\']([^"\']+)', m.group(0))
        if c:
            cands.append(c.group(1))
    cands += re.findall(r'<(?:video|source)[^>]+src=["\']([^"\']+\.mp4[^"\']*)', page, re.I)
    for c in cands:
        c = _h.unescape(c)
        if c.startswith('//'):
            c = 'https:' + c
        if not c.startswith('http') or 'youtube' in c or not re.search(r'\.mp4(\?|$)', c, re.I):
            continue
        try:
            with urllib.request.urlopen(urllib.request.Request(c, headers=_ua()), timeout=120) as r:
                data = r.read(70_000_000)
            if data[4:8] == b'ftyp' and len(data) > 300000:
                return data, 'Video: ' + urllib.parse.urlparse(url).netloc.replace('www.', '')
        except Exception as e:
            print('Sahifa videosi yuklanmadi:', e)
    return None


def _sub_png(words, hi, path, W=1080):
    """Ixcham bir qatorli subtitr: oq harflar, hozirgi so'z to'q sariq (shatterlab uslubi)."""
    size = 60
    f = _fc(size)
    d = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    while size > 36 and d.textlength(' '.join(words), font=f) > W - 120:
        size -= 4
        f = _fc(size)
    im = Image.new('RGBA', (W, 120), (0, 0, 0, 0))
    dd = ImageDraw.Draw(im)
    x = (W - d.textlength(' '.join(words), font=f)) / 2
    for k, w in enumerate(words):
        dd.text((x, 60), w, font=f, anchor='lm', fill=(OR + (255,)) if k == hi else (255, 255, 255, 255),
                stroke_width=5, stroke_fill=(0, 0, 0, 230))
        x += d.textlength(w + ' ', font=f)
    im.save(path)


def clip_video(src, title, body, credit='', story=False, voice=None):
    """Haqiqiy video ustiga: tepada katta sarlavha, pastda so'zma-so'z subtitr (sariq), orqada musiqa. Ovoz yo'q."""
    import numpy as np
    W, H, SR = 1080, 1920, 44100
    d0 = tempfile.mkdtemp()
    open(f'{d0}/src.mp4', 'wb').write(src)
    words = re.sub(r'\s+', ' ', body).strip().split()
    seconds = max(10.0, min(30.0, len(words) * 0.42 + 3))
    seconds, vo = _soundtrack(f'{d0}/a.wav', seconds, story, voice)
    lead = 0.6
    # statik qatlam: tepadan va pastdan soya + M TECHNOLOGY + sarlavha + manba
    g = np.zeros((H, W, 4), np.uint8)
    ys = np.arange(H)
    a = np.clip((700 - ys) / 700, 0, 1) ** 1.2 * 215 + np.clip((ys - 1250) / 670, 0, 1) ** 1.5 * 190
    g[..., 3] = np.clip(a, 0, 255)[:, None].astype(np.uint8)
    base = Image.fromarray(g, 'RGBA')
    lay, rows = headline_layer(title, W, 700, 150)
    base.alpha_composite(lay.crop((0, 0, W, 700)), (0, 0))
    bd = ImageDraw.Draw(base)
    _brand(bd, 50, 60)
    if credit and 'Pixabay' not in credit and 'Pexels' not in credit:  # bepul kutubxona videolarida manba yozilmaydi
        bd.text((W - 30, H - 40), credit, font=_f(24, False), fill=(220, 220, 230, 200), anchor='rs')
    bd.text((W // 2, H - 90), "Batafsil — izohda" if not story else "Batafsil Telegram'da: @M_technology_uz",
            font=_f(32), fill=(240, 240, 245, 255), anchor='mm')
    base.save(f'{d0}/base.png')
    # subtitr: 4 so'zli qator, har bir so'z navbat bilan to'q sariq bo'ladi; vaqt so'z uzunligiga qarab
    if vo:  # subtitr Farruh o'qiyotgan so'zlarga mos
        vwords = vo[2]
        words = [w for w, _, _ in vwords]
        times = [(lead + s, lead + e) for _, s, e in vwords]
    else:
        words = words or title.split()
        lens = [len(w) + 2 for w in words]
        span = seconds - 2.2
        t0, acc, times = 1.0, 0, []
        for L in lens:
            a1 = t0 + span * acc / sum(lens)
            acc += L
            times.append((a1, t0 + span * acc / sum(lens)))
    inputs = ['-stream_loop', '-1', '-i', f'{d0}/src.mp4', '-i', f'{d0}/base.png']
    chunks = []
    for k in range(len(words)):
        g0 = k - k % 4
        _sub_png(words[g0:g0 + 4], k - g0, f'{d0}/s{k}.png')
        inputs += ['-i', f'{d0}/s{k}.png']
        chunks.append(k)
    _cta_png(f'{d0}/cta.png')
    inputs += ['-i', f'{d0}/cta.png', '-i', f'{d0}/a.wav']
    try:
        wh = subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                                      'stream=width,height', '-of', 'csv=p=0', f'{d0}/src.mp4']).decode().split(',')
        landscape = int(wh[0]) > int(wh[1])
    except Exception:
        landscape = False
    if landscape:  # gorizontal video: o'rtada to'liq, orqasida xira kattalashtirilgan nusxasi
        fc = (f'[0:v]fps=30,split[x][y];[x]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},'
              f'scale=270:480,boxblur=12:2,scale={W}:{H},eq=brightness=-0.12[bg];'
              f'[y]scale={W}:-2[fg];[bg][fg]overlay=0:(H-h)/2+60,setsar=1[v0];[v0][1:v]overlay=0:0[b0]')
    else:
        fc = f'[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30,setsar=1[v0];[v0][1:v]overlay=0:0[b0]'
    last = 'b0'
    for k, (a1, b1) in enumerate(times):
        fc += f";[{last}][{k + 2}:v]overlay=0:1300:enable='between(t,{a1:.2f},{b1:.2f})'[b{k + 1}]"
        last = f'b{k + 1}'
    fc += f";[{last}][{len(chunks) + 2}:v]overlay=0:0:enable='gte(t,{seconds - CTA_S:.2f})'[bc]"
    fc += ';[bc]format=yuv420p[vo]'
    cmd = ['ffmpeg', '-y', '-loglevel', 'error'] + inputs + ['-filter_complex', fc, '-map', '[vo]',
           '-map', f'{len(chunks) + 3}:a', '-t', f'{seconds:.2f}', '-c:v', 'libx264', '-preset', 'veryfast',
           '-crf', '22', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', f'{d0}/o.mp4']
    subprocess.run(cmd, check=True, timeout=600)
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


def build(title, body, img_url, q=None, vid=None, page=None, story=False, log=print, hook=None, voice=True):
    """Video tayyorlaydi (Telegram va Instagram uchun). Manba: NASA -> sahifaning rasmiy videosi -> yangilik rasmi -> Pixabay."""
    media, credit = None, ''
    try:
        src = None
        if vid:
            with urllib.request.urlopen(urllib.request.Request(vid, headers=_ua()), timeout=120) as r:
                src, credit = r.read(), 'Video: NASA'
        else:
            got = page_video(page)
            # statistika (12.12.2026): mavzuga aloqasiz stok video ko'p o'tkazib yuboriladi —
            # sahifada video bo'lmasa, yangilikning o'z rasmidan video; rasm ham bo'lmasa — stok video
            if not got and not fetch_img(img_url):
                got = stock_video(q)
            if got:
                src, credit = got
        if src:
            media = clip_video(src, (hook or title), body, credit, story, voice=speech(title, body) if voice else None)
    except Exception as e:
        log(f"Haqiqiy video bo'lmadi, rasmdan qilinadi: {e}")
        credit = ''
    if media is None:
        media = video(fetch_img(img_url), (hook or title), story=story, voice=speech(title, body) if voice else None)
    log(f'Video tayyor: {credit or "rasmli video"}, qidiruv: {q}')
    return media, credit


def run(title, body, img_url, dry=False, log=print, q=None, vid=None, page=None, ready=None, hook=None, kind=None):
    """Bitta yangilik -> Instagram (ovozsiz, musiqali): ertalab va kunduzi Reels, kechqurun video-istoriya.
    ready=(video, manba) berilsa, qayta yasalmaydi (Telegram uchun yasalgani ishlatiladi)."""
    s = kind or slot()
    story = s == 'story'
    if ready:
        media, credit = ready
    else:  # istoriya — Farruhsiz, faqat musiqa
        media, credit = build(title, body, img_url, q, vid, page, story, log, hook, voice=not story)
    if dry:
        open('ig_test.mp4', 'wb').write(media)
        log(f'Instagram sinov: {len(media)} bayt tayyor, akkaunt: {whoami()}')
        return None
    url = upload(media, 'mp4', 'video/mp4')
    cap = caption(title, body, hook)
    if story:
        r = _publish({'video_url': url, 'media_type': 'STORIES'})
    else:
        r = _publish({'video_url': url, 'media_type': 'REELS', 'caption': cap[:2200], 'share_to_feed': 'true'})
    log(f'Instagram {s}: joylandi ({r})')
    return r
