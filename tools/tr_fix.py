# -*- coding: utf-8 -*-
r"""하스피 번역 → 고친 번역 (2026-11-28, 하스피 «1 이름표 원문대로 2 자동처리 인물 다수쪽 지명 … 거센소리 조사는 빼고 자연스럽게»)
  입력  my files/번역/*.tsv (읽기만)  →  출력 work/tr/*.tsv (같은 파일 나눔·열) · 기록 work/review/changes.tsv
  차례: ① 이름 표 data/tr_names_fix.tsv  ② 표기 규칙 TERMS(원문에 그 낱말이 있는 줄에서만)  ③ 손 고침 data/tr_manual.tsv(id·옛 조각·새 조각)
        ④ «·»→«・»  ⑤ 창 넘침 쪽만 자동 다시 접기(tools/rewrap.py)
  python tools/tr_fix.py   (원문 기준이라 몇 번 돌려도 같은 결과)"""
import glob, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import rewrap

SRC = os.path.join(ROOT, 'my files', '번역')
OUT = os.path.join(ROOT, 'work', 'tr')
LOG = os.path.join(ROOT, 'work', 'review', 'changes.tsv')

SEG = r'(?:(?<=^)|(?<=\}))'          # 줄 머리(화자 이름 자리) = 문장 처음 또는 제어 코드 바로 뒤
# (원문 조건, 옛 표기 정규식, 새 표기, 사유)
TERMS = [
    # 인물 — 다수 표기
    ('久美子|クミコ', '구미코', '쿠미코', '인물 다수 표기'),
    ('ヴィクトル', '빅터', '빅토르', '인물 다수 표기'),
    ('ユリア', '율리아', '유리아', '인물 다수 표기'),
    # 화자 이름표 — 다수 표기·원문
    ('警官：', SEG + '경관：', '경찰：', '화자 다수 표기'),
    ('近所の人：', SEG + '이웃 주민：', '이웃 사람：', '화자 다수 표기'),
    ('百地警部：', SEG + '모모치：', '모모치 경부：', '화자 다수 표기'),
    ('磯野刑事：', SEG + '이소노：', '이소노 형사：', '화자 다수 표기'),
    ('吾妻教授：', SEG + '아즈마：', '아즈마 교수：', '화자 다수 표기'),
    ('久美子の父：', SEG + '쿠미코 부：', '쿠미코의 아버지：', '화자 다수 표기'),
    ('久美子の母：', SEG + '쿠미코 모：', '쿠미코의 어머니：', '화자 다수 표기'),
    ('女の声：', SEG + '여자 목소리：', '여자의 목소리：', '화자 다수 표기'),
    ('現場監督：', SEG + '현장 감독：', '현장감독：', '화자 다수 표기'),
    ('OL：', SEG + '직장 여성：', 'OL：', '화자 원문'),
    # 지명 — 하스피 지정
    ('北山', '(?<!키)기타야마', '키타야마', '지명 지정'),
    ('業魔殿', '고마덴', '업마전', '지명 지정'),
    ('笠置山', '카사기야마', '카사기산', '지명 지정'),
    ('四川', '쓰촨', '사천', '지명 지정'),
    ('氷川', '빙천 ?신사', '히카와 신사', '지명 지정'),
    ('矢来', '시래구', '야라이구', '지명 지정'),
    ('東亜', '도아 ?TV', '동아TV', '지명 지정'),
    ('東亜', '동아 TV', '동아TV', '지명 지정'),
    ('天堂組', '천당조', '텐도구미', '지명 지정'),
    ('朝日区', '조일구', '아사히구', '지명 지정'),
    # 거센소리(ツ→츠)
    ('ヨモツシコメ', '요모쓰시코메', '요모츠시코메', '거센소리'),
]


FIT_RULES = [          # (정규식, 바꿈) — 넘칠 때만 차례로. 띄어쓰기는 안 뺌
    (r'후열에서 공격 가능', '후열 공격 가능'), (r'보스 전용', '보스만'), (r'적 전용', '적만'),
    (r'깃들어 있다', '깃듦'), (r'을 지킨다', '을 지킴'), (r'적 1열 전체에게', '적 1열에'), (r'적 1열 전체를', '적 1열을'),
    (r'(\d)회 공격', r'\1연타'), (r'전열/후열에? 공격', '전・후열 공격'), (r'전열 전체 공격', '전열 공격'), (r'(?<![열])전체 공격', '총공격'),
    (r'(단일\{8001\}.*)아군 1체를 ', r'\1아군을 '), (r'(단일\{8001\}.*)아군 1체(의)? ', r'\1아군 '),
    (r'(전체\{8001\}.*)아군 (전원|전체)(의)? ', r'\1아군 '), (r'(전체\{8001\}.*)적 전체(의)? ', r'\1적 '),
    (r'에게 큰 데미지', '에 큰 데미지'), (r'(체|적|원)에게 ', r'\1에 '), (r'([을를]) 치료', ' 치료'), (r'([을를]) 부활', ' 부활'), (r'([을를]) 주살', ' 주살'),
    (r'HP를 ', 'HP '), (r'MP를 ', 'MP '), (r'적 1체에 (\S\S)계 데미지', r'1체에 \1계 데미지'), (r'복수의 적에 ', '여럿에 '), (r'신성 방어구', '신성장비'), (r'마성 방어구', '마성장비'), (r'공격 흡수', '흡수'),
]


def inplace_bytes(t):
    n = 0; i = 0
    while i < len(t):
        m = re.match(r'\{[0-9A-F]{3,4}\}', t[i:])
        if m: n += 1; i += m.end(); continue
        n += 1; i += 1
    return 2 * n + 2


def resist_layout(t, cap):
    """«물리에 강　마법을 반사» 같은 문구 → 뜻 묶음으로 앞줄 8칸(빈칸 채움) + 뒷줄 ≤8칸"""
    words = [w for w in re.split('[ 　]+', t) if w]
    END = re.compile('(강|약|반사|흡수|무효|무효화)$')
    groups, cur = [], []
    for w in words:
        cur.append(w)
        if END.search(w): groups.append(' '.join(cur)); cur = []
    if cur: groups.append(' '.join(cur))
    for k in range(len(groups), 0, -1):
        a = ' '.join(groups[:k]); b = ' '.join(groups[k:])
        if len(a) <= 8 and len(b) <= 8:
            return (a + '　' * (8 - len(a)) + b) if b else a
    return None


def load():
    files = []
    for f in sorted(glob.glob(os.path.join(SRC, '*.tsv'))):
        ls = open(f, encoding='utf-8').read().splitlines()
        head = ls[0].split('\t'); rows = []
        for l in ls[1:]:
            p = l.split('\t') + [''] * (len(head) - len(l.split('\t')))
            rows.append(dict(zip(head, p)))
        files.append((os.path.basename(f), head, rows))
    return files


def read_tsv(p):
    ls = open(p, encoding='utf-8').read().splitlines()
    head = ls[0].split('\t')
    return [dict(zip(head, l.split('\t'))) for l in ls[1:] if l.strip() and not l.startswith('#')]


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    files = load(); log = []
    byid = {r['id']: r for _, _, rs in files for r in rs}

    def setv(r, new, why):
        if new != r['번역']: log.append((r['id'], why, r['번역'], new)); r['번역'] = new
    # ⓪ 번역 TSV 에 아예 없는 추출 줄(D12308~ 이름 입력 질문·漢字 탭·기본 이름 등, 번역 파일 나간 뒤 추출) → my files/tsv 줄 + data/tr_extra.tsv 번역
    #    (11-28 하스피 «예전에 한글화 되고 테스트도 끝난거» — 시험 빌드 번역이 work/tr 로 옮길 때 빠졌음)
    import glob as _g, csv as _c
    ext = {e['id']: e for e in read_tsv(os.path.join(ROOT, 'data', 'tr_extra.tsv'))}
    src = {}
    for g in sorted(_g.glob(os.path.join(ROOT, 'my files', 'tsv', '*.tsv'))):
        for r in _c.DictReader(open(g, encoding='utf-8'), delimiter='	', quoting=_c.QUOTE_NONE): src[r['id']] = r
    for k, e in ext.items():
        if k in byid: continue
        if k in src: r = dict(src[k])
        else: r = {h: e.get(h, '') for h in ('id', '파일', '종류', '위치', '바이트', '최대', '원문')}; r['id'] = k   # 추출에도 없는 줄(MDT 0번 등)
        r['번역'] = ''; files[-1][2].append(r); byid[k] = r
        setv(r, e['번역'], '추가 줄: ' + e['사유'])
    # ① 이름 표
    for e in read_tsv(os.path.join(ROOT, 'data', 'tr_names_fix.tsv')):
        r = byid[e['id']]
        assert r['원문'] == e['원문'], (e['id'], r['원문'], e['원문'])
        setv(r, e['번역'], '이름 표: ' + e['사유'])
    # ①-2 업마전(FONT12 화면) 문구 — 추출이 FONT16 판독표로 깨져 있던 D09412~D09626 을 FONT12 로 풀어 번역(data/upmajeon_tr.tsv)
    for e in read_tsv(os.path.join(ROOT, 'data', 'upmajeon_tr.tsv')):
        setv(byid[e['id']], e['번역'], '업마전 번역(FONT12 원문: %s)' % e['원문(FONT12)'])
    # ② 표기 규칙
    for cond, old, new, why in TERMS:
        for r in byid.values():
            if r['종류'] in ('REC1', 'RACE') or not re.search(cond, r['원문']): continue
            setv(r, re.sub(old, new, r['번역']), '%s %s→%s' % (why, old.replace(SEG, ''), new))
    # ③ 손 고침
    MANUAL_IDS = set()
    mp = os.path.join(ROOT, 'data', 'tr_manual.tsv')
    if os.path.exists(mp):
        for e in read_tsv(mp):
            r = byid[e['id']]
            old = e['옛']; new = e['새']
            if new == '=원문': new = r['원문']                                    # 원문 그대로(= 미번역)
            MANUAL_IDS.add(e['id'])
            if old == '*': setv(r, new, '손: ' + e['사유']); continue          # 줄 통째로
            if old not in r['번역']: raise SystemExit('손 고침 못 찾음 %s «%s»' % (e['id'], old))
            setv(r, r['번역'].replace(old, new), '손: ' + e['사유'])
    # ④ 글꼴에 없는 반각 부호 → 원문이 쓰는 칸
    for r in byid.values():
        t = r['번역']
        if '·' in t: t = t.replace('·', '・')
        if '%' in t: t = t.replace('%', '％')
        if '"' in t:                                            # 반각 " (0xC3 = 실제 그림 Ⅱ) → 원문처럼 「 」
            parts = t.split('"'); t = parts[0]
            for k, q in enumerate(parts[1:]): t += ('「' if k % 2 == 0 else '」') + q
        setv(r, t, '반각 부호 → 글꼴 칸(·→・ %→％ "→「」)')
    # ④-2 제자리(FIX·REC2) 예산 넘치는 줄만 말 줄이기(하스피 «다듬어») — 규칙을 차례로, 맞으면 멈춤. 띄어쓰기는 안 뺌
    for r in byid.values():
        if r['종류'] not in ('FIX', 'REC2') or not r['번역'] or r['번역'] == r['원문']: continue
        t = r['번역']; n = int(r['바이트'])
        for old, new in FIT_RULES:
            if inplace_bytes(t) <= n: break
            t = re.sub(old, new, t)
        setv(r, t, '제자리 예산 줄임')
    # ④-3 악마 내성 문구(DA_3D·EVENT FIX 16칸) = 창 8칸×2줄, 앞 8칸 / 뒤 8칸으로 찍힘 → 뜻 묶음(…강·흡수·반사·무효 | …약)으로 앞줄을 8칸 채움(하스피 실기 11-28)
    for r in byid.values():
        o = r['원문']
        if not (r['종류'] == 'FIX' and r['파일'] in ('DA_3D.BIN', 'EVENT.BIN') and len(o) >= 12 and re.search('に弱|に強|無効|反射|吸収', o)): continue
        if not r['번역'] or r['번역'] == o or r['id'] in MANUAL_IDS: continue          # 손 배치한 줄은 그대로
        new = resist_layout(r['번역'], int(r['바이트']) // 2 - 1)
        if new is None: print('내성 8칸 못 맞춤', r['id'], r['번역']); continue
        setv(r, new, '내성 문구 8칸×2줄 배치')
    # ④-4 주인공 성·이름 붙음 «{8007}{8006}» → 띄움(하스피 실기 11-28 «하스피하스피씨») — 폭 검사는 공백 1칸 더해 ⑤·check_lines 가 다시 봄
    for r in byid.values():
        if '{8007}{8006}' in (r['번역'] or '') and r['번역'] != r['원문']:
            setv(r, r['번역'].replace('{8007}{8006}', '{8007} {8006}'), '성·이름 띄어쓰기')
    # ⑤ 창 넘침 다시 접기
    allrows = [r for _, _, rs in files for r in rs]
    for r, new, why in rewrap.rewrap_all(allrows):
        setv(r, new, '자동 줄바꿈: ' + why)
    # 쓰기
    os.makedirs(OUT, exist_ok=True)
    for fn, head, rs in files:
        with open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n') as fo:
            fo.write('\t'.join(head) + '\n')
            for r in rs: fo.write('\t'.join(r.get(h, '') for h in head) + '\n')
    with open(LOG, 'w', encoding='utf-8') as fo:
        fo.write('id\t사유\t전\t후\n')
        for x in log: fo.write('\t'.join(x) + '\n')
    from collections import Counter
    c = Counter(w.split(':')[0].split(' ')[0] if ':' in w else w.split(' ')[0] for _, w, _, _ in log)
    print('바꾼 곳 %d' % len(log), dict(c))
    print('→', OUT, '·', LOG)


if __name__ == '__main__':
    main()
