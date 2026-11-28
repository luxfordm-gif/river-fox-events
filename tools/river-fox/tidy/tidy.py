#!/usr/bin/env python3
"""Tidy a talking clip of Laura's: cut the "ums" and "ers" and shorten long pauses (Matt, 28 Nov 2026: "remove the ums").

    python3 tidy.py CLIP --words WORK/clip.words.json [--out DIR] [--keep 12.3,40] [--dry]

Run it on each clip where she talks, BEFORE the storyboard and the build. It writes, next to the clip (or in --out):
    <clip>-tidy.mp4   the tidied clip, same size and frame rate, used in the build like any other clip
and in the words file's folder (the job's work folder):
    <clip>-tidy.wav, <clip>-tidy.words.json   the voice and word times on the tidied timeline (fillers dropped),
                                              so captions and story.py follow the new timing
    <clip>-tidy.cuts.json                    every cut, with its time in the original and in the tidied clip

The transcript must list the fillers: transcribe with `transcribe.py --fillers` (plain Whisper leaves every "um" out;
tested 28 Nov 2026, 0 of 5 without the prompt, 5 of 5 with it).

What it does (rules agreed with Matt on 19 and 28 Nov 2026):
  - Finds where she is really speaking from the LOUDNESS of the sound (20 ms steps), never from the transcript's times
    alone (Whisper's times drift by up to half a second). Each separate burst of sound is matched to the words Whisper heard.
  - A burst that is only a filler (um, umm, uh, er, erm) is cut, with the gap around it closed to --join (0.25 s).
    A filler run into a real word with no pause ("the-erm") can't be cut cleanly: it is left in and listed under CHECK.
  - A pause longer than --gap (0.7 s) is shortened to --leave (0.3 s). Shorter pauses are her natural rhythm: kept.
    Never every pause: clipping all of them makes her sound rushed (rejected 19 Nov 2026).
  - Sound that no word covers (a laugh, a word Whisper missed, a bump) is never cut: its gap is left alone and listed
    under CHECK, so a person listens before it goes.
  - The start and end of the clip are left as they are (the build chooses where each shot starts and ends), except a
    filler at the very start or end, which goes.
  - A cut on her face jumps. To hide it, the picture switches between the normal framing and a tighter crop (--punch,
    130%, the same hard cut-in the reels already use; never an animated zoom) at each cut, centred on her face. No switch
    in the first 4 seconds (the opening stays on one framing) or into a piece under 1 second (it would flicker): those
    cuts stay plain jumps and are listed. --punch 0 switches it off (use it when other footage will cover her voice).
  - Cut points land in the quiet between bursts and on whole frames, with a 10 ms sound fade either side, so there
    are no clicks and the sound never drifts from the picture.

--keep 12.3,40   leave alone any cut that would touch these seconds (original clip times), when Matt wants one kept.
--dry            print the plan only; nothing is written.
Needs ffmpeg and numpy. Face finding uses ../story-builder/face.swift (Apple Vision, Mac only); elsewhere, or with
no face found, the crop is centred high in the frame and the report says so (or give --face 0.5,0.38)."""
import argparse, json, os, subprocess, sys, tempfile, shutil
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument('clip')
ap.add_argument('--words', required=True, help='the clip\'s words.json from transcribe.py --fillers')
ap.add_argument('--out', help='folder for the tidied clip (default: next to the clip)')
ap.add_argument('--gap', type=float, default=0.7, help='pauses longer than this are shortened')
ap.add_argument('--leave', type=float, default=0.3, help='what a long pause is shortened to')
ap.add_argument('--join', type=float, default=0.25, help='the gap left where a filler was')
ap.add_argument('--punch', type=float, default=1.3, help='tighter framing at cuts (0 = off)')
ap.add_argument('--face', help='face centre as cx,cy fractions of the frame, if the finder misses')
ap.add_argument('--keep', default='', help='original-clip seconds whose cuts are left alone')
ap.add_argument('--dry', action='store_true')
a = ap.parse_args()

FILL = {'um', 'umm', 'ummm', 'uh', 'uhh', 'uhm', 'er', 'err', 'erm', 'errm', 'ehm'}
STEP = 0.02           # loudness step (s)
PAD = 0.06            # kept either side of every burst of real speech (soft starts, trailing s)
OPENING = 4.0         # no framing switch before this point of the tidied clip
MIN_PIECE = 1.0       # no framing switch into a piece shorter than this
norm = lambda w: ''.join(c for c in w.lower() if c.isalnum())
mmss = lambda t: '%d:%04.1f' % (int(t // 60), t % 60)
keeps = [float(x) for x in a.keep.split(',') if x.strip()]

def probe(path, entries, stream='v:0'):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', stream, '-show_entries', entries,
                          '-of', 'json', path], capture_output=True, text=True).stdout
    return json.loads(out)

info = probe(a.clip, 'stream=r_frame_rate,avg_frame_rate:format=duration')
num, den = (info['streams'][0].get('avg_frame_rate') or info['streams'][0]['r_frame_rate']).split('/')
FPS = float(num) / float(den) if float(den) else 30.0
if not 10 <= FPS <= 120: FPS = 30.0
DUR = float(info['format']['duration'])
snap = lambda t: round(t * FPS) / FPS      # every cut on a whole frame

# 1. Loudness every 20 ms, from the clip's own sound
tmp = tempfile.mkdtemp(prefix='tidy-')
raw = os.path.join(tmp, 'a.raw')
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', a.clip, '-vn', '-ac', '1', '-ar', '16000', '-f', 's16le', raw], check=True)
pcm = np.fromfile(raw, dtype=np.int16).astype(float)
n = int(0.02 * 16000)
frames = pcm[:len(pcm) // n * n].reshape(-1, n)
db = 20 * np.log10(np.sqrt((frames ** 2).mean(1)) + 1e-6)
floor, level = np.percentile(db, 10), np.percentile(db, 90)
thr = floor + 0.4 * (level - floor)
loud = db > thr
# close dips under 80 ms (consonants), then drop blips under 60 ms
runs = []
i = 0
while i < len(loud):
    if loud[i]:
        j = i
        while j < len(loud) and loud[j]: j += 1
        runs.append([i * STEP, j * STEP]); i = j
    else: i += 1
merged = []
for r in runs:
    if merged and r[0] - merged[-1][1] < 0.08: merged[-1][1] = r[1]
    else: merged.append(r)
# split a burst where the sound dips well below its own level (two words with a tiny gap, a quiet room's threshold too low)
def split(r):
    i0, i1 = int(round(r[0] / STEP)), int(round(r[1] / STEP))
    seg = db[i0:i1]
    if len(seg) < 8: return [r]
    med = np.median(seg)
    for k in range(3, len(seg) - 3):
        if seg[k] < med - 15 and seg[k] == seg[max(0, k - 4):k + 5].min():
            return split([r[0], (i0 + k) * STEP]) + split([(i0 + k + 1) * STEP, r[1]])
    return [r]
merged = [p for r in merged for p in split(r)]
bursts = [{'a': r[0], 'b': r[1], 'words': []} for r in merged if r[1] - r[0] >= 0.06]

def voiced_share(t0, t1):
    seg = pcm[int(t0 * 16000):int(t1 * 16000)]; fl, hop, vals = 640, 320, []
    for k in range(0, len(seg) - fl, hop):
        f = seg[k:k + fl] - seg[k:k + fl].mean()
        if np.sqrt((f ** 2).mean()) < 30: continue
        ac = np.correlate(f, f, 'full')[fl - 1:]; ac = ac / (ac[0] + 1e-9)
        vals.append(ac[53:213].max() > 0.5)
    return float(np.mean(vals)) if vals else 0.0

# 2. Match each word Whisper heard to the burst it overlaps most (or the nearest, for zero-length words)
words = json.load(open(a.words))
for w in words:
    best, score = None, None
    for bi, b in enumerate(bursts):
        ov = min(w['end'], b['b']) - max(w['start'], b['a'])
        dist = 0 if ov > 0 else min(abs(w['start'] - b['b']), abs(b['a'] - w['end']), abs(w['start'] - b['a']))
        s = (ov if ov > 0 else -dist)
        if score is None or s > score: best, score = bi, s
    if best is not None and score > -0.4: bursts[best]['words'].append(w); w['_b'] = best
for b in bursts: b['words'].sort(key=lambda w: w['start'])
# Whisper often puts a filler half a second out. If it landed on real speech but a burst of voice that no word explains
# sits within a second of it, that burst is the "um": move it there.
for bi, b in enumerate(bursts):
    for w in [w for w in b['words'] if norm(w['word']) in FILL]:
        if len(b['words']) < 2: continue
        near = [(abs((c['a'] + c['b']) / 2 - (w['start'] + w['end']) / 2), ci) for ci, c in enumerate(bursts)
                if not c['words'] and 0.12 <= c['b'] - c['a'] <= 1.5
                and min(abs(c['a'] - w['end']), abs(w['start'] - c['b']), abs(c['a'] - w['start'])) < 1.0
                and voiced_share(c['a'], c['b']) >= 0.3]
        if near:
            ci = min(near)[1]; b['words'].remove(w); bursts[ci]['words'].append(w); w['_b'] = ci
# A filler joined to the first or last word of a burst: split at the dip nearest Whisper's boundary, if there is one
extra = []
for bi, b in enumerate(bursts):
    ws = b['words']
    if len(ws) < 2: continue
    i0, i1 = int(round(b['a'] / STEP)), int(round(b['b'] / STEP)); med = np.median(db[i0:i1])
    for w, first in ((ws[0], True), (ws[-1], False)):
        if norm(w['word']) not in FILL or w not in b['words']: continue
        edge = w['end'] if first else w['start']
        lo, hi = max(i0 + 3, int((edge - 0.2) / STEP)), min(i1 - 3, int((edge + 0.2) / STEP))
        if hi <= lo: continue
        k = lo + int(np.argmin(db[lo:hi]))
        if db[k] > med - 6: continue
        cut_t = k * STEP
        if first: extra.append({'a': b['a'], 'b': cut_t, 'words': [w]}); b['a'] = cut_t + STEP
        else: extra.append({'a': cut_t + STEP, 'b': b['b'], 'words': [w]}); b['b'] = cut_t
        b['words'].remove(w)
bursts = sorted(bursts + extra, key=lambda b: b['a'])
for bi, b in enumerate(bursts):
    for w in b['words']: w['_b'] = bi
for b in bursts:
    ws = [norm(w['word']) for w in b['words']]
    b['kind'] = ('filler' if ws and all(x in FILL for x in ws) else
                 'speech' if ws else
                 'unheard')
    b['mixed'] = b['kind'] == 'speech' and any(x in FILL for x in ws)
if os.environ.get('TIDY_DEBUG'):
    for b in bursts: print('  burst %.2f-%.2f %-7s %s' % (b['a'], b['b'], b['kind'], ' '.join(w['word'] for w in b['words'])))

check = []
for b in bursts:
    if b['mixed']:
        check.append('%s  an "%s" runs straight into a word, left in' % (mmss(b['a']), next(w['word'] for w in b['words'] if norm(w['word']) in FILL)))
    if b['kind'] == 'unheard' and b['b'] - b['a'] >= 0.12:
        v = voiced_share(b['a'], b['b'])
        what = 'a voice with no words (a laugh, or a word the transcript missed)' if v >= 0.3 else 'a sound with no words (a bump?)'
        check.append('%s  %s, %.1fs: its pause left alone, listen to it' % (mmss(b['a']), what, b['b'] - b['a']))

# 3. Plan the cuts, gap by gap between bursts of real speech
speech = [b for b in bursts if b['kind'] == 'speech']
cuts = []   # [a, b, why]
def add(c0, c1, why):
    c0, c1 = snap(max(c0, 0)), snap(min(c1, DUR))
    if c1 - c0 < 1.5 / FPS: return
    hit = [k for k in keeps if c0 - 0.3 <= k <= c1 + 0.3]
    if hit: check.append('%s  %s: kept, as asked (--keep %s)' % (mmss(c0), why, hit[0])); return
    cuts.append([c0, c1, why])
for s0, s1 in zip(speech, speech[1:]):
    g0, g1 = s0['b'] + PAD, s1['a'] - PAD          # the quiet between two bursts of speech
    inside = [b for b in bursts if b['a'] >= s0['b'] and b['b'] <= s1['a']]
    if any(b['kind'] == 'unheard' and b['b'] - b['a'] >= 0.12 for b in inside): continue
    fills = [b for b in inside if b['kind'] == 'filler']
    gap = s1['a'] - s0['b']
    if fills:
        # mid-sentence ("the, um, flower") closes to --join; a filler after a real pause (a new sentence) keeps --leave
        natural = max(fills[0]['a'] - s0['b'], s1['a'] - fills[-1]['b'])
        target = a.leave if natural >= 0.4 else a.join
        head = min(target / 2, max(fills[0]['a'] - 0.02 - s0['b'], 0))
        tail = min(target / 2, max(s1['a'] - fills[-1]['b'] - 0.02, 0))
        head, tail = max(head, STEP), max(tail, STEP)   # always land in the quiet frame, never on a word's first sound
        said = ', '.join('"%s"' % w['word'] for f in fills for w in f['words'])
        add(s0['b'] + head, s1['a'] - tail, 'cut %s' % said)
    elif gap > a.gap:
        add(s0['b'] + a.leave / 2, s1['a'] - a.leave / 2, 'pause %.1fs shortened to %.1fs' % (gap, a.leave))
# a filler at the very start or end goes too
if speech:
    lead = [b for b in bursts if b['b'] <= speech[0]['a'] and b['kind'] == 'filler']
    if lead: add(lead[0]['a'] - 0.04, speech[0]['a'] - 0.15, 'cut "%s" at the start' % lead[0]['words'][0]['word'])
    trail = [b for b in bursts if b['a'] >= speech[-1]['b'] and b['kind'] == 'filler']
    if trail: add(speech[-1]['b'] + 0.15, trail[-1]['b'] + 0.04, 'cut "%s" at the end' % trail[-1]['words'][0]['word'])
cuts.sort()

# 4. Pieces to keep, their place in the tidied clip, and the framing of each
pieces, t = [], 0.0
for c0, c1, _ in cuts:
    if c0 > t: pieces.append([t, c0])
    t = max(t, c1)
if snap(DUR) > t: pieces.append([t, snap(DUR)])
out_t, plan = 0.0, []
tight = False
for k, (p0, p1) in enumerate(pieces):
    d = p1 - p0
    if k and a.punch > 1:
        if out_t >= OPENING and d >= MIN_PIECE: tight = not tight
        else: check.append('%s  plain jump cut (%s), framing kept' % (mmss(out_t), 'in the first 4 seconds' if out_t < OPENING else 'piece under 1s'))
    plan.append({'src': [round(p0, 3), round(p1, 3)], 'at': round(out_t, 3), 'tight': tight})
    out_t += d
NEW = out_t
def to_new(t):
    for p in plan:
        s0, s1 = p['src']
        if t < s0: return p['at']
        if t <= s1: return p['at'] + t - s0
    return NEW

# 5. Report
nf = sum(1 for c in cuts if c[2].startswith('cut'))
np_ = len(cuts) - nf
print('%s: %s -> %s (%.1fs shorter). %d filler cut%s, %d long pause%s shortened.' % (
    os.path.basename(a.clip), mmss(DUR), mmss(NEW), DUR - NEW, nf, '' if nf == 1 else 's', np_, '' if np_ == 1 else 's'))
for c0, c1, why in cuts:
    print('  %s (now %s)  %s, %.2fs removed' % (mmss(c0), mmss(to_new(c0)), why, c1 - c0))
sw = sum(1 for p, q in zip(plan, plan[1:]) if p['tight'] != q['tight'])
if a.punch > 1: print('Framing switches at %d of %d cuts to hide the jump.' % (sw, len(cuts)))
if check:
    print('CHECK (listen or look before the build):')
    for c in check: print('  ' + c)
if not words or not any(norm(w['word']) in FILL for w in words):
    print('NOTE: the transcript has no fillers at all. Was it made with transcribe.py --fillers? Plain Whisper leaves them out.')
if a.dry: shutil.rmtree(tmp); sys.exit(0)

# 6. Face centre for the tight framing
face = None
if a.face: face = tuple(float(x) for x in a.face.split(','))
elif a.punch > 1 and sw:
    fb = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'story-builder', 'face')
    if not os.path.exists(fb) and shutil.which('swiftc') and os.path.exists(fb + '.swift'):
        subprocess.run(['swiftc', '-O', fb + '.swift', '-o', fb])
    if os.path.exists(fb):
        shots = []
        for k, p in enumerate(q for q in plan if q['tight']):
            f = os.path.join(tmp, 'f%d.png' % k)
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str((p['src'][0] + p['src'][1]) / 2), '-i', a.clip,
                            '-frames:v', '1', '-vf', 'scale=540:-1', f], check=True); shots.append(f)
        res = subprocess.run([fb] + shots, capture_output=True, text=True).stdout.splitlines()
        pts = [(float(l.split()[1]), float(l.split()[2])) for l in res if 'none' not in l and len(l.split()) >= 3]
        if len(pts) >= max(1, len(shots) // 2): face = (float(np.median([x for x, _ in pts])), float(np.median([y for _, y in pts])))
    if face: print('Tight framing centred on her face at %.2f, %.2f.' % face)
    else:
        face = (0.5, 0.38); print('Face not found (or not on a Mac): tight framing centred high in the frame. Look at the cut frames in the draft.')

# 7. Render: each piece on whole frames, sound as plain audio joined exactly, then put together
out_dir = a.out or os.path.dirname(os.path.abspath(a.clip))
stem = os.path.splitext(os.path.basename(a.clip))[0]
mp4 = os.path.join(out_dir, stem + '-tidy.mp4')
vlist, alist = open(os.path.join(tmp, 'v.txt'), 'w'), open(os.path.join(tmp, 'a.txt'), 'w')
for k, p in enumerate(plan):
    s0, s1 = p['src']; nfr = max(1, round((s1 - s0) * FPS)); d = nfr / FPS
    vf = []
    if p['tight']:
        z = a.punch; cx, cy = face
        vf.append("crop=trunc(iw/%s/2)*2:trunc(ih/%s/2)*2:'max(0,min(iw-ow,%s*iw-ow/2))':'max(0,min(ih-oh,%s*ih-oh/2))'" % (z, z, cx, cy))
        vf.append('scale=trunc(iw*%s/2)*2:trunc(ih*%s/2)*2:flags=lanczos' % (z, z))
    vf += ['fps=%s/%s' % (num, den), 'setsar=1', 'format=yuv420p']
    vk, ak = os.path.join(tmp, 'v%03d.mp4' % k), os.path.join(tmp, 'a%03d.wav' % k)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '%.4f' % s0, '-i', a.clip, '-frames:v', str(nfr), '-an',
                    '-vf', ','.join(vf), '-c:v', 'libx264', '-crf', '14', '-preset', 'medium', vk], check=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '%.4f' % s0, '-t', '%.4f' % d, '-i', a.clip, '-vn',
                    '-af', 'apad,atrim=0:%.4f,afade=t=in:d=0.01,afade=t=out:st=%.4f:d=0.01' % (d, max(d - 0.01, 0)),
                    '-ar', '48000', '-ac', '2', '-c:a', 'pcm_s16le', ak], check=True)
    vlist.write("file '%s'\n" % vk); alist.write("file '%s'\n" % ak)
vlist.close(); alist.close()
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', vlist.name, '-f', 'concat', '-safe', '0',
                '-i', alist.name, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k',
                '-movflags', '+faststart', mp4], check=True)

# 8. The voice and words on the new timeline, for captions and story.py
work = os.path.dirname(os.path.abspath(a.words))
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', mp4, '-vn', '-af', 'loudnorm=I=-16', '-ar', '16000', '-ac', '1',
                os.path.join(work, stem + '-tidy.wav')], check=True)
cut_bursts = {i for i, b in enumerate(bursts) if b['kind'] == 'filler' and any(c0 <= b['a'] and b['b'] <= c1 for c0, c1, _ in cuts)}
nw = [{'word': w['word'], 'start': round(to_new(w['start']), 3), 'end': round(to_new(w['end']), 3)}
      for w in words if not (norm(w['word']) in FILL and w.get('_b') in cut_bursts)]
json.dump(nw, open(os.path.join(work, stem + '-tidy.words.json'), 'w'))
json.dump({'clip': os.path.basename(a.clip), 'before': round(DUR, 2), 'after': round(NEW, 2),
           'cuts': [{'from': c0, 'to': c1, 'now_at': round(to_new(c0), 3), 'why': why} for c0, c1, why in cuts],
           'pieces': plan, 'check': check}, open(os.path.join(work, stem + '-tidy.cuts.json'), 'w'), indent=1)
got = float(probe(mp4, 'format=duration')['format']['duration'])
print('Wrote %s (%s) and its -tidy.wav, -tidy.words.json, -tidy.cuts.json in %s.' % (os.path.basename(mp4), mmss(got), work))
if abs(got - NEW) > 0.1: print('WARNING: the clip came out %.2fs from the plan; check the sound is in time.' % (got - NEW))
shutil.rmtree(tmp)
