# -*- coding: utf-8 -*-
r"""미추출 문자열 전수 검사 (2026-11-28, 하스피 «대사 말고 죄다 미추출이야»)
  인코딩 3가지로 디스크 원본 전 파일을 훑음:
    F16 = u16 FONT16 번호(판독표 data/charmap.tsv) · KJ = u16 KANJI.FON 번호(그림을 FONT16 칸과 맞춰 글자로) · B8 = 1바이트 FONT8(FONT16 앞 256칸과 같은 순서)
  이미 다루는 범위(my files/tsv 추출 줄 · data/fixed_tr.tsv 자리 · data/tr_extra) 는 뺌.
  점수 = 글자 2-gram 이 대사 원문(추출 줄)에 나온 비율. 가나·한자 1자 이상 · 3자 이상.
  python tools/scan_unextracted.py → work/check/미추출_전수2.tsv (점수순) + 파일별 요약 출력"""
import csv, glob, os, struct, sys
from collections import Counter, defaultdict
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
D1 = os.path.join(ROOT, 'work', 'disc1')
SKIP_EXT = ('.PCM', '.ADX', '.CPK', '.FON', '.COF', '.AIF', '.CHR', '.ECD', '.MDL', '.EXB')


def charmap():
    cm = {}
    for l in open(os.path.join(ROOT, 'data', 'charmap.tsv'), encoding='utf-8'):
        q = l.rstrip('\n').split('\t')
        try: cm[int(q[0], 16)] = q[1]
        except (ValueError, IndexError): pass
    return cm


def is_jp(ch):
    o = ord(ch)
    return 0x3040 <= o <= 0x30FF or 0x4E00 <= o <= 0x9FFF


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    cm = charmap()
    f16 = open(os.path.join(D1, 'FONT16.FON'), 'rb').read(); kj = open(os.path.join(D1, 'KANJI.FON'), 'rb').read()
    g2c = {}
    for c in range(len(f16) // 32): g2c.setdefault(f16[32 * c:32 * c + 32], c)
    kjmap = {}
    for j in range(1, len(kj) // 32):
        c = g2c.get(kj[32 * j:32 * j + 32])
        if c is not None and c in cm: kjmap[j] = cm[c]
    # 다루는 범위 + 2-gram
    cov = defaultdict(list); big = Counter()
    for g in glob.glob(os.path.join(ROOT, 'my files', 'tsv', '*.tsv')):
        for r in csv.DictReader(open(g, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE):
            a = int(r['위치'], 16); cov[r['파일']].append((a, a + int(r['바이트'])))
            t = r['원문']
            for i in range(len(t) - 1): big[t[i:i + 2]] += 1
    import build as B, fixed_tr as FX
    bcm = B.charmap()
    for r in FX.load_rows():
        for f in FX.files_for(r['파일']):
            try: locs = FX.locate(FX.orig(f), bcm, r['원문'], r['범위'])
            except Exception: continue
            for off, n, cap, capf in locs: cov[f].append((off, off + 2 * max(n, capf)))
    bigset = {k for k, v in big.items() if v >= 2}

    def covered(f, a, b): return any(x < b and a < y for x, y in cov.get(f, []))

    def score(t):
        s = t.replace('　', '')
        if len(s) < 3 or not any(is_jp(c) for c in s): return 0
        pairs = [s[i:i + 2] for i in range(len(s) - 1)]
        return sum(p in bigset for p in pairs) / len(pairs)

    out = []
    files = []
    for root, ds, fs in os.walk(D1):
        for fn in fs:
            p = os.path.join(root, fn); rel = os.path.relpath(p, D1).replace('\\', '/')
            if fn.upper().endswith(SKIP_EXT) or fn.upper().startswith('BGM'): continue
            files.append((rel, p))
    if os.environ.get('SCAN_EXT'):                       # 11-28: 건너뛰던 종류(.ECD·.EVC·.COF·.CHR·.MAP 등)를 디스크에서 바로 — SCAN_EXT=.ECD,.EVC
        import iso
        exts = tuple(e.strip().upper() for e in os.environ['SCAN_EXT'].split(','))
        DISC = iso.Disc(1)
        files = [(p_.strip('/'), ('iso', p_)) for p_, l_, s_ in DISC.files if p_.upper().endswith(exts) and s_ <= 8_000_000]
    for rel, p in sorted(files):
        d = DISC.read(p[1]) if isinstance(p, tuple) else open(p, 'rb').read(); n = len(d) // 2
        ws = struct.unpack('>%dH' % n, d[:2 * n])
        for enc, dec in (('F16', lambda w: cm.get(w) if 0 < w < 0x750 else ('　' if w == 0 else None)),
                         ('KJ', lambda w: kjmap.get(w) if w else '　')):
            i = 0
            while i < n:
                if dec(ws[i]) in (None, '　'): i += 1; continue
                j = i; zeros = 0; t = ''
                while j < n:
                    c = dec(ws[j])
                    if c is None: break
                    if c == '　':
                        zeros += 1
                        if zeros > 2: break
                    else: zeros = 0
                    t += c; j += 1
                t = t.rstrip('　'); sc = score(t)
                if sc >= 0.5 and not covered(rel, 2 * i, 2 * i + 2 * len(t)):
                    end = ws[i + len(t)] if i + len(t) < n else -1
                    out.append((rel, enc, 2 * i, len(t), round(sc, 2), '%04X' % end if end >= 0 else '', t))
                i = max(j, i + 1)
        # 1바이트
        i = 0
        while i < len(d):
            c = cm.get(d[i]) if 0x3F <= d[i] < 0x100 else None
            if c is None: i += 1; continue
            j = i; t = ''
            while j < len(d) and 0x3F <= d[j] < 0x100 and cm.get(d[j]): t += cm[d[j]]; j += 1
            sc = score(t)
            if sc >= 0.5 and not covered(rel, i, j):
                out.append((rel, 'B8', i, len(t), round(sc, 2), '%02X' % d[j] if j < len(d) else '', t))
            i = j
    out.sort(key=lambda x: (-x[4], -x[3]))
    op = os.path.join(ROOT, 'work', 'check', '미추출_전수3_%s.tsv' % os.environ['SCAN_EXT'].replace('.', '').replace(',', '_') if os.environ.get('SCAN_EXT') else '미추출_전수2.tsv')
    with open(op, 'w', encoding='utf-8', newline='\n') as fo:
        fo.write('파일\t인코딩\t위치\t글자수\t점수\t뒤\t글\n')
        for r in out: fo.write('%s\t%s\t%X\t%d\t%.2f\t%s\t%s\n' % r)
    summ = Counter((r[0], r[1]) for r in out if r[4] >= 0.8)
    print('후보 %d (점수 0.8+ %d)' % (len(out), sum(summ.values())))
    for (f, e), k in summ.most_common(): print('  %-22s %-3s %d' % (f, e, k))
    print('→', op)


if __name__ == '__main__':
    main()
