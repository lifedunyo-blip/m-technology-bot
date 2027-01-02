"""Turon Post botidan qo'lda tanlangan xabar -> M Technology Telegram va/yoki Instagram (Farrux ovozi bilan).
Ishga tushirish: .github/workflows/manual.yml (Turon boti workflow_dispatch orqali chaqiradi). 02.01.2027"""
import os, re, sys, json, urllib.request
import bot as B
import mig

J = json.loads(os.environ['JOB'])
PT = os.environ.get('POSTBOT_TOKEN', '').strip()


def tg(method, payload):
    return json.loads(B.fetch(f'https://api.telegram.org/bot{PT}/{method}', json.dumps(payload).encode(),
                              {'content-type': 'application/json'}))


def say(text):
    if PT and J.get('chat'):
        try:
            tg('sendMessage', {'chat_id': J['chat'], 'text': text})
        except Exception as e:
            print('xabar yuborilmadi:', e, file=sys.stderr)


def file_url(fid):
    return f"https://api.telegram.org/file/bot{PT}/{tg('getFile', {'file_id': fid})['result']['file_path']}"


def main():
    dests = J.get('dests') or []
    vid = file_url(J['video_file']) if J.get('video_file') else J.get('video_url')
    img = file_url(J['photo_file']) if J.get('photo_file') else J.get('image_url')
    link = J.get('link') or ''
    lines = [l.strip() for l in (J.get('text') or '').split('\n') if l.strip()]
    item = {'source': 'M Technology', 'title': (lines[0] if lines else link)[:250],
            'text': ' '.join(lines[1:]) or ' '.join(lines), 'link': link}
    if J.get('ai') or not lines:  # 02.01: 'AI yozsin' tanlansa — M Tech uslubida qayta yoziladi
        post = B.write(item)
    else:  # 'O'zimniki': matn o'zgarmaydi, faqat lotinga o'giriladi
        post = {'skip': False, 'title': B.latin(lines[0]), 'body': B.latin(' '.join(lines[1:])), 'hook': B.latin(lines[0])[:80]}
    if post.get('skip'):
        say('M Tech: ❌ бу хабар M Tech мавзусига (технология) мос эмас деб топилди, жойланмади.')
        return
    msg = B.render(post, item)
    body = B._no_meta(post.get('body', ''))
    if not img and link:
        img = B.image_of(link)
    media = None
    if vid:  # asl video: butun ekranda, Farrux ovozi bilan (yoki 'asl ovoz' tanlansa — o'zgartirilmaydi)
        try:
            with urllib.request.urlopen(urllib.request.Request(vid, headers={'User-Agent': 'Mozilla/5.0'}), timeout=120) as r:
                src = r.read()
            if J.get('voice') == 'asl':
                media = src
            else:
                media = mig.clip_video(src, post.get('hook') or post['title'], body, '', False, voice=mig.speech(post['title'], body))
        except Exception as e:
            print('asl video bo\'lmadi:', e, file=sys.stderr)
    ready = (media, '') if media else mig.build(post['title'], body, img, q=post.get('q'), page=link or None,
                                                 hook=post.get('hook'), voice=True)
    res = []
    if 'mt' in dests:
        try:
            B.tg_video(msg, ready[0])
            res.append('M Tech Telegram ✅')
        except Exception as e:
            res.append(f'M Tech Telegram ❌ {e}')
    if 'mi' in dests:
        try:
            mig.run(post['title'], body, img, ready=ready, hook=post.get('hook'), kind='reel')
            res.append('M Tech Instagram ✅')
        except Exception as e:
            res.append(f'M Tech Instagram ❌ {e}')
    say('\n'.join(res) or 'M Tech: ҳеч нарса танланмаган.')
    print(res)


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        say(f'M Tech ❌ {e}')
        raise
