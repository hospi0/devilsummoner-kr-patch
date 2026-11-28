# -*- coding: utf-8 -*-
r"""번역 TSV 검수(읽기 전용, 2026-11-28 하스피 «모든 용어·인물명·줄넘침·토큰·명사·오역·스샷 대비 칸넘침 철저히»)
  python tools/review_tr.py [폴더]   (기본 my files/번역) → work/review/검수_*.tsv + 요약 출력
  디스크·kmap·빌드오류.tsv 안 씀. 빌더(build.py)의 규칙을 그대로 가져와 같은 판정:
   A 형식(열·id·원문 불변) · B 글자(가나·판독표 밖·“"”·Galmuri14 없음·칸 밖) · C 제어/끼우기/원래 글자 토큰 · D 창 폭·줄(check_lines, 부호 뒤 공백 지운 뒤)
   E 이름 8/종족 6·쓸 수 있는 글자 · F 제자리 바이트 · G 입력판 줄 · H 글꼴 칸 수 · I EVE/MDT 64 KB 영역
   J 일본어 남음 · K 숫자·！？ 개수 차이 · L 앞줄 복사(근접 중복) · M 길이 비 이상"""
import glob, os, re, sys, struct, difflib
from collections import Counter, defaultdict
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import build as B
import check_lines
import namehook2 as H

FOLDER = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'my files', '번역')
OUTD = os.path.join(ROOT, 'work', 'review'); os.makedirs(OUTD, exist_ok=True)
JP = re.compile(r'[ぁ-ゖァ-ヺ一-鿿]')


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    R = B._rows(sorted(glob.glob(os.path.join(FOLDER, '*.tsv'))))
    orig = {r['id']: r for r in B._rows(sorted(glob.glob(os.path.join(ROOT, 'my files', 'tsv', '*.tsv'))))}
    cm = B.charmap(); probs = []

    def P(cat, r, why): probs.append((cat, r['id'] if isinstance(r, dict) else r, r['_f'] if isinstance(r, dict) else '', why,
                                      r.get('원문', '') if isinstance(r, dict) else '', r.get('번역', '') if isinstance(r, dict) else ''))
    # A 형식
    for r in R:
        o = orig.get(r['id'])
        if not o: P('A형식', r, '원본 tsv 에 없는 id'); continue
        for c in ('파일', '종류', '위치', '바이트', '최대', '원문'):
            if o[c] != r[c]: P('A형식', r, '%s 열 바뀜' % c)
        if '\t' in r.get('번역', '') or r['번역'] != r['번역'].strip(' 　'):
            if r['번역'] != r['번역'].strip(' 　'): P('A형식', r, '번역 앞뒤 공백')
    ids = [r['id'] for r in R]
    for k, n in Counter(ids).items():
        if n > 1: P('A형식', k, 'id 중복 %d' % n)
    tr = [r for r in R if r['번역'].strip() and r['번역'] != r['원문']]          # 빌더와 같음: 원문 그대로 = 미번역
    for r in R:
        if not r['번역'].strip() and r['원문'].strip(): P('A형식', r, '미번역(번역 빈칸)')
    # B 글자
    enc = B.Enc(cm, defaultdict(lambda: 0x100))
    K12 = B.k12_ids(); enc12 = B.Enc12(B.Enc(cm, defaultdict(lambda: 0x1B0)), defaultdict(lambda: 0x128))
    ko = set()
    for r in tr:
        t = B.squeeze(r['번역']) if r['종류'] in ('EVE', 'MDT') else r['번역']
        for ch in B.TOK.sub('', t):
            if B.is_ko(ch): ko.add(ch)
        if r['종류'] in ('REC1', 'RACE'): continue
        try: (enc12 if r['id'] in K12 else enc)(t)          # 업마전(FONT12 화면) 줄은 빌더처럼 FONT12 규칙
        except B.BuildError as e: P('B글자', r, str(e))
        if re.search(r'\{(?![0-9A-F]{3,4}\})', t) or re.search(r'(?<!\{[0-9A-F]{3})(?<!\{[0-9A-F]{4})\}', t): P('B글자', r, '깨진 {토큰}')
    for ch in sorted(ko):
        try: B.glyph16(ch)
        except B.BuildError as e: P('B글자', '글꼴', str(e))
    # H 글꼴 칸
    import json
    km = json.load(open(B.KMAP, encoding='utf-8')) if os.path.exists(B.KMAP) else {}
    keep = set(ch for r in tr for ch in B.TOK.sub('', r['번역']) if not B.is_ko(ch))
    slots = [k for k in range(0x100, 0x750) if B.is_kana_kanji(cm.get(k, ('', ''))[0]) and cm[k][0] not in keep]
    need = len(ko | set(km))
    print('한글 음절 %d (기존 kmap %d 포함 합 %d) · 칸 %d' % (len(ko), len(km), need, len(slots)))
    if need > len(slots): P('H글꼴칸', '글꼴', '한글 %d > 칸 %d' % (need, len(slots)))
    # C 토큰
    for r in tr:
        a = B.TOK.findall(r['원문']); b = B.TOK.findall(r['번역'])
        ia = [int(x, 16) for x in a]; ib = [int(x, 16) for x in b]
        fa = [x for x in ia if x & 0x8000 and x not in B.FREE_CTRL and x not in B.INS]
        fb = [x for x in ib if x & 0x8000 and x not in B.FREE_CTRL and x not in B.INS]
        if fa != fb: P('C토큰', r, '제어 코드 순서·개수 다름 %s / %s' % (B.fmt(fa), B.fmt(fb)))
        if sorted(x for x in ia if x in B.INS) != sorted(x for x in ib if x in B.INS): P('C토큰', r, '끼우기 코드 다름 %s / %s' % (B.fmt(sorted(x for x in ia if x in B.INS)), B.fmt(sorted(x for x in ib if x in B.INS))))
        ra = Counter(x for x in a if not int(x, 16) & 0x8000); rb = Counter(x for x in b if not int(x, 16) & 0x8000)
        if ra != rb: P('C토큰', r, '원래 글자 토큰 다름 %s / %s' % (dict(ra), dict(rb)))
        for c in (0x8003, 0x8004):
            if ia.count(c) != ib.count(c): P('C대기', r, '{%04X} 개수 원문 %d / 번역 %d' % (c, ia.count(c), ib.count(c)))
        if ia.count(0x8002) != ib.count(0x8002): P('C쪽', r, '{8002} 쪽 수 원문 %d / 번역 %d' % (ia.count(0x8002), ib.count(0x8002)))
        if r['원문'].startswith(tuple('{%04X}' % x for x in ia[:1])) and ia and not r['번역'].startswith('{%04X}' % ia[0]) and ia[0] & 0x8000 and ia[0] not in (0x8001,):
            P('C토큰', r, '맨 앞 토큰 위치 다름')
    # D 창 폭(부호 뒤 공백 지운 뒤 = 실제 들어갈 글)
    sq = []
    for r in tr:
        d = dict(r)
        if r['종류'] in ('EVE', 'MDT'): d['번역'] = B.squeeze(r['번역'])
        sq.append(d)
    bad, W = check_lines.check(sq)
    print('끼우기 폭', W)
    for r, kind, why in bad: P('D창폭', r, '%s · %s' % (kind, why))
    # E 이름
    for r in tr:
        if r['종류'] in ('REC1', 'RACE'):
            lim = 8 if r['종류'] == 'REC1' else 6; t = r['번역']
            if len(t) > lim: P('E이름', r, '%d자 > %d' % (len(t), lim))
            for ch in t:
                if not (B.is_ko(ch) or ch in H.RAW): P('E이름', r, '쓸 수 없는 글자 «%s»' % ch)
    # F 제자리
    for r in tr:
        if r['종류'] in ('FIX', 'REC2'):
            try:
                ws = enc(r['번역']); n = int(r['바이트'])
                if 2 * len(ws) + 2 > n: P('F제자리', r, '%d B > 원문 %d B' % (2 * len(ws) + 2, n))
            except B.BuildError: pass
    # G 입력판
    for r in tr:
        if r['id'] in ['D%05d' % i for i in range(12151, 12163)] and r['번역'] != r['원문']: P('G입력판', r, '입력판 줄은 빌더가 무시·오류(번역 비울 것)')
    # I EVE/MDT 영역
    try:
        D = B.Disc(1)
        reps = defaultdict(dict)
        for r in tr:
            if r['종류'] in ('EVE', 'MDT'):
                try: reps[(r['종류'], r['파일'])][int(r['위치'], 16)] = enc(B.squeeze(r['번역'])) + [0x8000]
                except B.BuildError: pass
        for (k, f), rp in sorted(reps.items()):
            d = bytes(D.read('/' + f))
            try:
                if k == 'EVE':
                    w = struct.unpack('>%dH' % (len(d) // 2), d); n = 0
                    while 0x2400 + n < 0x2800 and w[0x2400 + n] != 0xFFFF and (not n or w[0x2400 + n] > w[0x2400 + n - 1]): n += 1
                    _, dd = B.rebuild_table(d, 0x4800, n, 0x2800, len(d), rp, f)
                else:
                    dd2 = d[:len(d) // 2 * 2]; w = struct.unpack('>%dH' % (len(dd2) // 2), dd2); n = 1
                    while 1 + n < 0x200 and w[1 + n] != 0xFFFF and w[1 + n] > w[n]: n += 1
                    _, dd = B.rebuild_table(dd2, 2, n, 0x200, len(dd2), rp, f)
                if dd: print('  영역: %s 같은 메시지 합쳐서 맞춤' % f)
            except B.BuildError as e: P('I영역', f, str(e))
    except Exception as e:
        print('영역 검사 못 함:', e)
    # J 일본어 남음
    for r in tr:
        t = B.TOK.sub('', r['번역']).replace('ー', '')
        m = JP.findall(t)
        if m: P('J일본어', r, '번역에 가나·한자 %s' % ''.join(m))
    # K 숫자·부호
    for r in tr:
        ja, ko_ = B.TOK.sub('', r['원문']), B.TOK.sub('', r['번역'])
        za = re.findall(r'[0-9０-９]+', ja); zb = re.findall(r'[0-9]+', ko_)
        nz = lambda xs: sorted(x.translate(str.maketrans('０１２３４５６７８９', '0123456789')) for x in xs)
        if nz(za) != nz(zb): P('K숫자', r, '숫자 원문 %s / 번역 %s' % (nz(za), nz(zb)))
        for a, bset in (('？', '?？'), ('！', '!！')):
            if (ja.count(a) > 0) != (sum(ko_.count(x) for x in bset) > 0): P('K부호', r, '%s 있음/없음 다름' % a)
    # L 앞줄 복사
    by = defaultdict(list)
    for r in R: by[r['파일']].append(r)
    for f, rs in by.items():
        for a, b in zip(rs, rs[1:]):
            if not a['번역'] or not b['번역'] or len(b['번역']) < 6: continue
            sk = difflib.SequenceMatcher(None, a['번역'], b['번역']).ratio()
            sj = difflib.SequenceMatcher(None, a['원문'], b['원문']).ratio()
            if sk >= 0.62 and sj <= 0.45: P('L앞줄복사', b, '번역 유사 %.2f / 원문 %.2f · 앞줄 %s' % (sk, sj, a['id']))
    # M 길이 비
    for r in tr:
        if r['종류'] != 'EVE': continue
        a = len(B.TOK.sub('', r['원문'])); b = len(B.TOK.sub('', r['번역']).replace(' ', ''))
        if a >= 12 and (b < a * 0.35 or b > a * 2.2): P('M길이', r, '원문 %d자 / 번역 %d자' % (a, b))
    # 출력
    cnt = Counter(p[0] for p in probs)
    for c, n in sorted(cnt.items()): print('%-8s %5d' % (c, n))
    with open(os.path.join(OUTD, '검수_기계.tsv'), 'w', encoding='utf-8') as fo:
        fo.write('분류\tid\t파일\t문제\t원문\t번역\n')
        for p in probs: fo.write('\t'.join(str(x).replace('\t', ' ') for x in p) + '\n')
    print('→', os.path.join(OUTD, '검수_기계.tsv'))


if __name__ == '__main__':
    main()
