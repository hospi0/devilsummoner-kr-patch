# -*- coding: utf-8 -*-
r"""정해진 길이 제자리 문자열(0x8000 끝 없음 — 설정·로드·세이브·던전·장소 이름 표 등) 번역 적용 (2026-11-28 하스피 «번역이 하나도 없어»)
  data/fixed_tr.tsv: 파일 · 원문 · 번역 · 범위(all = 파일 안 모든 자리, 숫자 = n 번째만) · 메모
  원문을 파일 안에서 «FONT16 판독표로 푼 글자열»로 찾아(u16 정렬) 그 자리에 번역을 씀.
  한도 = 원문 글자 수 + 뒤에 이어진 0 칸 수 − 1(0 하나는 끝으로 남김, 뒤가 0 이 아니면 원문 글자 수). 남는 칸은 0(빈칸).
  python tools/fixed_tr.py  → 검사(찾기·한도) 결과 출력. build.py 가 apply() 를 부름."""
import os, sys, struct
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)


def load_rows():
    p = os.path.join(ROOT, 'data', 'fixed_tr.tsv')
    out = []
    for l in open(p, encoding='utf-8').read().splitlines()[1:]:
        if not l.strip() or l.startswith('#'): continue
        c = l.split('\t') + ['', '', '']
        out.append({'파일': c[0], '원문': c[1].replace('_', '\x00'), '번역': c[2], '범위': c[3] or 'all', '메모': c[4]})
    return out


def decode(d, cm):
    n = len(d) // 2; ws = struct.unpack('>%dH' % n, d[:2 * n])
    s = ''.join((cm.get(w, ('', ''))[0] or '\x01')[0] if 0 < w < 0x750 else ('\x00' if w == 0 else '\x01') for w in ws)
    return ws, s


def locate(d, cm, jp, mode='all'):
    """mode: all = 뒤가 0·글자 아님(이름 칸 끝) · sub = 부분 일치 · full = all 과 같음(한도만 다름) · @OFF = 그 자리만(원문 확인)"""
    ws, s = decode(d, cm)
    if mode.startswith('@'):
        i = int(mode[1:], 16) // 2
        hits = [i] if s[i:i + len(jp)] == jp else []
    else:
        hits = []; i = s.find(jp)
        while i >= 0:
            nxt = s[i + len(jp):i + len(jp) + 1]
            if mode == 'sub' or nxt in ('', chr(0), chr(1)): hits.append(i)
            i = s.find(jp, i + 1)
    out = []
    for i in hits:
        n = len(jp); z = 0
        while i + n + z < len(ws) and ws[i + n + z] == 0: z += 1
        out.append((2 * i, n, n + max(0, z - 1), n + z))
    return out


_COV = None


def covered(f, off, n):
    """원래 추출(my files/tsv) 줄 범위와 겹치나 — 번역된 줄 안쪽을 덮지 않게"""
    global _COV
    if _COV is None:
        import glob, csv
        _COV = {}
        for g in glob.glob(os.path.join(ROOT, 'my files', 'tsv', '*.tsv')):
            for r in csv.DictReader(open(g, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE):
                _COV.setdefault(r['파일'], []).append((int(r['위치'], 16), int(r['위치'], 16) + int(r['바이트'])))
    return any(a < off + 2 * n and off < b for a, b in _COV.get(f, []))


_ORIG = {}


def orig(f):
    if f not in _ORIG:
        import iso
        _ORIG[f] = iso.Disc(1).read('/' + f)
    return _ORIG[f]


def files_for(pat):
    if '*' not in pat: return [pat]
    import iso, fnmatch
    return [p.strip('/') for p, l, s in iso.Disc(1).files if fnmatch.fnmatch(p.strip('/'), pat)]


def apply(base, get, enc, errs):
    """원본 바이트에서 원문 자리를 찾아(get(f) 버퍼에) 번역을 씀. 범위: all · 숫자(n 번째) · full(뒤 0 칸까지 끝 0 없이 다 씀 — 4칸 고정 목록)"""
    import build as B
    cm = B.charmap(); done = 0
    for k, r in enumerate(load_rows()):
        rid = 'FX%04d' % k; anyhit = False
        try: ws = enc(r['번역'])
        except B.BuildError as e: errs.append((rid, str(e), r['번역'])); continue
        for f in files_for(r['파일']):
            locs = locate(orig(f), cm, r['원문'], r['범위'])
            if not locs: continue
            anyhit = True
            d = get(f)
            for off, n, cap, capfull in locs:
                if r['범위'] == 'all' and covered(f, off, n): continue      # 이미 추출·번역된 줄 안쪽
                c = capfull if r['범위'] == 'full' else cap
                if len(ws) > c:
                    if r['메모'].startswith('장소'): print('  장소 이름 칸 좁아 건너뜀 %s %X(%d) %s' % (f, off, c, r['번역'])); continue   # 4칸 고정 목록 줄이 따로 씀
                    errs.append((rid, '%s %X 한도 %d < %d «%s»' % (f, off, c, len(ws), r['번역']), r['번역'])); break
                new = ws + [0] * (max(n, len(ws)) - len(ws))
                d[off:off + 2 * len(new)] = struct.pack('>%dH' % len(new), *new); done += 1
        if not anyhit and not r['메모'].startswith('장소'): errs.append((rid, '원문 못 찾음 %s «%s»' % (r['파일'], r['원문']), r['번역']))   # 장소 이름은 파일마다 있는 것만
    return done


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    import build as B
    cm = B.charmap(); enc = B.Enc(cm, __import__('collections').defaultdict(lambda: 0x1B0))
    for k, r in enumerate(load_rows()):
        try: ko = len(enc(r['번역']))
        except B.BuildError as e: print('FX%04d 글자 오류 %s' % (k, e)); continue
        tot = 0; bad = []
        for f in files_for(r['파일']):
            locs = locate(orig(f), cm, r['원문'], r['범위']); tot += len(locs)
            for off, n, cap, capfull in locs:
                c = capfull if r['범위'] == 'full' else cap
                if ko > c and not r['메모'].startswith('장소'): bad.append('%s:%X(%d)' % (f, off, c))
        flag = '못찾음!' if not tot else ('넘침! ' + ' '.join(bad[:3]) if bad else '')
        print('FX%04d %-12s %s → %s · 자리 %d %s' % (k, r['파일'], r['원문'].replace('\x00', '_')[:24], r['번역'][:24], tot, flag))
