# -*- coding: utf-8 -*-
r"""고유명사 전수 검사(2026-11-28, 공개 전 — 메모리 feedback_name_survey_bare_names: 진설 공개 철회 교훈. 소울 해커즈 판을 옮김)
  기준 표기 = 이 게임 데이터에서 뽑음
    ① 화자 이름 «名前：…» → «이름：…» (가장 많이 쓴 표기)
    ② 이름 표(REC1 악마·아이템·마법 · RACE 종족) 원문 → 번역
    ③ 지도 지명(MAP2D.BIN 한 줄 이름)
  모든 번역 줄(work/tr)에서 «원문에 그 이름이 있는데 번역에 기준 표기가 없는» 줄을 보고(공백 무시 비교).
  python tools/name_survey.py → work/check/이름전수.tsv (이름별 묶음)"""
import os, re, sys, glob, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
TOK = re.compile(r'\{[^}]*\}')
KATA = re.compile(r'^[ァ-ヶー・]+$')


def rows():
    out = []
    for f in sorted(glob.glob(os.path.join(ROOT, 'work', 'tr', '*.tsv'))):
        for l in list(open(f, encoding='utf-8'))[1:]:
            p = l.rstrip('\r\n').split('\t')
            if len(p) > 7 and p[7] and p[7] != p[6]: out.append(p)
    return out


def plain(s): return TOK.sub('', s).replace('　', '').replace(' ', '')


def canon(R):
    """{원문 이름: (기준 번역, 근거)}"""
    D = {}; vote = collections.defaultdict(collections.Counter)
    for p in R:                                                         # ① 화자 «X：»
        for seg_ja, seg_ko in zip(re.split(r'\{800[23]\}', p[6]), re.split(r'\{800[23]\}', p[7])):
            a = re.match(r'^(?:\{[^}]*\})*([^：:{}]{1,10})：', seg_ja); b = re.match(r'^(?:\{[^}]*\})*([^：:{}]{1,12})：', seg_ko)
            if a and b: vote[a.group(1)][b.group(1).strip()] += 1
    for x, c in vote.items(): D[x] = (c.most_common(1)[0][0], '화자')
    for p in R:                                                         # ② 이름 표·③ 지명
        ja, ko = TOK.sub('', p[6]).strip('　 _'), TOK.sub('', p[7]).strip('　 ')
        if not ja or not ko or len(ja) > 12: continue
        if p[2] in ('REC1', 'RACE') or (p[1] == 'MAP2D.BIN' and p[2] == 'FIX'):
            if re.search(r'[ァ-ヶ一-龥]', ja) and not re.search(r'[、。!?…「」！？]', ja) and (len(ja) >= 3 or (len(ja) >= 2 and not KATA.match(ja))):
                D.setdefault(ja, (ko, p[2] if p[2] != 'FIX' else '지명'))
    return D


GENERIC = {'女', '男', '声', '子供', '人間', '少女', '少年', '悪魔', '仲魔', '母', '父', '老人', '女の子', '男の子', 'TV', '？？？', '???', '電話', '看護婦の声', '医師の声'}
_RX = {}


def found(nn, ja):
    if nn not in ja: return False
    if not KATA.match(nn): return True
    rx = _RX.get(nn)
    if rx is None: rx = _RX[nn] = re.compile(r'(?<![ァ-ヶー])' + re.escape(nn) + r'(?![ァ-ヶー])')
    return rx.search(ja) is not None


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    R = rows(); D = canon(R)
    for g in GENERIC: D.pop(g, None)
    for k in [k for k in D if re.search(r'[をにでと/]', k) or len(k) < 2]: D.pop(k)
    names = sorted(D, key=len, reverse=True)
    bad = collections.defaultdict(list)
    for p in R:
        ja, ko = plain(p[6]), plain(p[7])
        hit = set()
        for n in names:
            nn = n.replace('　', '').replace(' ', '')
            if found(nn, ja) and not any(nn in h for h in hit):
                hit.add(nn)
                k = D[n][0].replace(' ', '').replace('　', '')
                if k not in ko: bad[n].append(p)
    out = ['원문이름\t기준표기\t근거\tid\t파일\t원문\t번역']
    tot = 0
    for n in sorted(bad, key=lambda n: -len(bad[n])):
        for p in bad[n]:
            out.append('\t'.join((n, D[n][0], D[n][1], p[0], p[1], p[6], p[7]))); tot += 1
    op = os.path.join(ROOT, 'work', 'check', '이름전수.tsv')
    open(op, 'w', encoding='utf-8').write('\n'.join(out) + '\n')
    print('기준 이름 %d · 걸린 줄 %d · 이름 %d' % (len(D), tot, len(bad)))
    for n in sorted(bad, key=lambda n: -len(bad[n]))[:40]: print('  %-14s → %-12s %4d  (%s)' % (n, D[n][0], len(bad[n]), D[n][1]))
    print('→', op)


if __name__ == '__main__':
    main()
