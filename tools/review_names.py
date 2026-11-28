# -*- coding: utf-8 -*-
r"""고유명사·용어 표기 전수 조사(읽기 전용, 2026-11-28)
  python tools/review_names.py [폴더] → work/review/검수_이름.tsv · 검수_화자.tsv · 검수_이름표.tsv
  ① 화자 이름(줄 머리 «XX：») 원문 → 번역 머리 변형 집계
  ② 이름 표(REC1 악마·아이템·마법, 종족): 그 원문 이름이 대사·설명에 나오면 번역에 이름 표 표기가 있나
  ③ 가타카나 낱말(3자+)·한자 고유명사 후보: 원문에 그 낱말이 있는 줄의 번역에서 가장 특이한 한글 조각(=표기) 다수결 →
     다수 표기가 없는 줄 보고(다른 표기 후보 함께)
  ④ 음역 규칙: ツ→쓰(츠여야), 어두 무기음(카타카나 カ·タ·キ… → 가·다·기) 후보"""
import glob, os, re, sys, math
from collections import Counter, defaultdict
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import build as B

FOLDER = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'my files', '번역')
OUTD = os.path.join(ROOT, 'work', 'review'); os.makedirs(OUTD, exist_ok=True)
KATA = re.compile(r'[ァ-ヺー・]{3,}')
KANJI = re.compile(r'[一-鿿ヶ々]{2,}')
HAN = re.compile(r'[가-힣]+')


def clean(t): return B.TOK.sub('', t)


def segs(t):
    """{8001}{8002}{8003} 로 나눈 조각"""
    return [s for s in re.split(r'\{80(?:01|02|03)\}', t)]


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    R = [r for r in B._rows(sorted(glob.glob(os.path.join(FOLDER, '*.tsv')))) if r['번역'].strip() and r['번역'] != r['원문']]
    prose = [r for r in R if r['종류'] in ('EVE', 'MDT', 'FIX', 'REC2')]
    # ① 화자
    sp = defaultdict(Counter); spx = defaultdict(list)
    for r in prose:
        a = [s.split('：')[0] for s in segs(r['원문']) if '：' in s and len(s.split('：')[0]) <= 10]
        b = [s.split('：')[0] for s in segs(r['번역']) if '：' in s and len(s.split('：')[0]) <= 12]
        if len(a) == len(b):
            for x, y in zip(a, b): sp[x][y] += 1; spx[(x, y)].append(r['id'])
        elif a:
            sp['(머리 수 다름)'][r['id']] += 1
    with open(os.path.join(OUTD, '검수_화자.tsv'), 'w', encoding='utf-8') as fo:
        fo.write('원문 화자\t번역 표기(횟수)\t갈림\t소수 표기 id\n')
        for x, c in sorted(sp.items(), key=lambda kv: -sum(kv[1].values())):
            top = c.most_common()
            minor = ' '.join('%s:%s' % (y, ','.join(spx[(x, y)][:6])) for y, n in top[1:])
            fo.write('%s\t%s\t%s\t%s\n' % (x, ' / '.join('%s(%d)' % t for t in top), 'O' if len(top) > 1 else '', minor))
    nsp = sum(1 for x, c in sp.items() if len(c) > 1 and x != '(머리 수 다름)')
    print('화자 이름 %d 종 · 표기 갈림 %d' % (len(sp), nsp))
    # ② 이름 표
    table = {}
    for r in R:
        if r['종류'] in ('REC1', 'RACE') and len(r['원문']) >= 2: table.setdefault(r['원문'], (r['번역'], r['종류'], r['파일']))
    out2 = []
    for nm, (ko, kind, f) in sorted(table.items(), key=lambda kv: -len(kv[0])):
        if len(nm) < 3 and not re.search(r'[一-鿿]', nm): continue
        hits = [r for r in prose if nm in clean(r['원문'])]
        if not hits: continue
        miss = [r for r in hits if ko.replace(' ', '') not in clean(r['번역']).replace(' ', '').replace('　', '')]
        if miss: out2.append((nm, ko, f, len(hits), len(miss), miss))
    with open(os.path.join(OUTD, '검수_이름표.tsv'), 'w', encoding='utf-8') as fo:
        fo.write('원문 이름\t이름 표 번역\t표\t나온 줄\t표기 없는 줄\tid\t원문\t번역\n')
        for nm, ko, f, n, m, miss in out2:
            for r in miss: fo.write('%s\t%s\t%s\t%d\t%d\t%s\t%s\t%s\n' % (nm, ko, f, n, m, r['id'], r['원문'], r['번역']))
    print('이름 표 이름 중 대사·설명에서 표기 다른 이름 %d 종 / 줄 %d' % (len(out2), sum(x[4] for x in out2)))
    # ③ 낱말 표기 다수결
    cand = Counter()
    for r in prose:
        t = clean(r['원문'])
        for m in set(KATA.findall(t)): cand[m.strip('・')] += 1
        for m in set(KANJI.findall(t)): cand[m] += 1
    df = Counter()
    for r in prose:
        for g in set(grams(clean(r['번역']))): df[g] += 1
    N = len(prose)
    res = []
    for term, n in cand.items():
        if n < 3 or len(term) < 2: continue
        hits = [r for r in prose if term in clean(r['원문'])]
        tf = Counter()
        for r in hits:
            for g in set(grams(clean(r['번역']))): tf[g] += 1
        best = None
        for g, k in tf.items():
            if k < max(2, 0.4 * len(hits)): continue
            # 특이성: 이 낱말 줄 안 빈도 / 전체 빈도
            spec = k / df[g]
            sc = k / len(hits) * spec * (1 + 0.15 * len(g))
            if spec >= 0.5 and (best is None or sc > best[0]): best = (sc, g, k, spec)
        if not best: continue
        _, g, k, spec = best
        miss = [r for r in hits if g not in clean(r['번역'])]
        if not miss or k < 0.5 * len(hits): continue
        # 빠진 줄에서 쓰인 다른 표기 후보(그 줄들에서 흔하고 특이한 조각)
        alt = Counter()
        for r in miss:
            for gg in set(grams(clean(r['번역']))):
                if df[gg] <= 3 * len(miss) + 3 and len(gg) >= 2: alt[gg] += 1
        res.append((term, g, len(hits), len(miss), ', '.join('%s(%d)' % a for a in alt.most_common(5)), miss))
    res.sort(key=lambda x: -x[2])
    with open(os.path.join(OUTD, '검수_이름.tsv'), 'w', encoding='utf-8') as fo:
        fo.write('원문 낱말\t다수 표기\t나온 줄\t다수 표기 없는 줄\t그 줄들 표기 후보\tid\t원문\t번역\n')
        for term, g, n, m, alt, miss in res:
            for r in miss: fo.write('%s\t%s\t%d\t%d\t%s\t%s\t%s\t%s\n' % (term, g, n, m, alt, r['id'], r['원문'], r['번역']))
    print('낱말 표기 다수결: 갈린 낱말 %d 종 / 줄 %d' % (len(res), sum(x[3] for x in res)))
    # ④ ツ→쓰
    tsu = []
    for r in R:
        if 'ツ' in r['원문'] or 'つ' in r['원문'] and r['종류'] in ('REC1',):
            if '쓰' in r['번역'] and r['종류'] in ('REC1', 'RACE'): tsu.append(r)
    for r in prose:
        for m in KATA.findall(clean(r['원문'])):
            if 'ツ' in m.replace('ッ', '') and '쓰' in r['번역']: tsu.append(r); break
    with open(os.path.join(OUTD, '검수_음역.tsv'), 'w', encoding='utf-8') as fo:
        fo.write('문제\tid\t원문\t번역\n')
        for r in tsu: fo.write('ツ→쓰(규칙 츠)\t%s\t%s\t%s\n' % (r['id'], r['원문'], r['번역']))
    print('ツ→쓰 후보 %d' % len(tsu))


def grams(t):
    out = []
    for w in HAN.findall(t):
        for n in range(2, min(7, len(w)) + 1):
            for i in range(len(w) - n + 1): out.append(w[i:i + n])
    return out


if __name__ == '__main__':
    main()
