# -*- coding: utf-8 -*-
r"""번역 줄 폭·줄 수 검사 (2026-11-28, 받은 스샷·스테이트 실측 — docs/00_초기조사.md «창 실측표»)
  글자는 모두 16×16 한 칸(FONT16 고정폭, 한글·영숫자·부호·공백 모두 1칸). {80XX} 제어는 폭 0, 끼우기 코드는 아래 폭.
  창(실측):
    대사창(EVE)        : VDP1 텍스처 320×48 → 한 줄 20칸 · 한 쪽 3줄 ({8001} 줄, {8002} 쪽, {8003} = 쪽 안 키 대기)   원문 21칸+ 0줄(벼랑 20)
    선택지 EVENT·SHOP  : 항목 2개 = 세로 1열 x=8 → 19칸 · 3~4개 = 2열(x=8 / x=168) → 9칸(왼쪽 10칸이면 오른쪽 열과 붙음)
    선택지 전투 대화   : 2×2 (x=16 / x=176) → 9칸
    전투 악마 대사 BTL_SRF : 11칸 × 2줄(원문 벼랑 11: 99줄, 12+ 0줄) · BUTU_SRF : 20칸 × 2줄
    1바이트 이름 REC1 8칸 · 종족 RACE 6칸(이름 훅 한도)
    REC2·FIX(제자리)  : 원문 글자 수 이하(바이트 = 원래 길이)
  끼우기 코드 폭: {8007} 성 3 · {8006} 이름 4(이름 입력판 3+4칸) · {801C} 시 3 · {801B} 구 3
                  {8012}·{801F} 종족 = 종족 번역 최대 길이 · {8010}·{8019} 악마 이름 = 악마 이름 번역 최대 길이
                  {8014}·{8013}·{8015}~{8018} = 아이템·악마 이름 번역 최대 길이(미확정 코드는 8)
  원문 자체가 «이름 최대 길이»로 넘치는 줄(95줄)은 «원문 폭 이하»면 통과(원문과 같은 위험).
  python tools/check_lines.py [tsv 폴더]   (기본 my files/tsv) → 넘침 목록 work/check/줄넘침.tsv
"""
import glob, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
TOK = re.compile(r'\{[0-9A-F]{3,4}\}')
CTRL = re.compile(r'\{8[0-9A-F]{3}\}')


def load(folder):
    rows = []
    for f in sorted(glob.glob(os.path.join(folder, '*.tsv'))):
        ls = open(f, encoding='utf-8').read().splitlines()
        head = ls[0].split('\t')
        for l in ls[1:]:
            p = l.split('\t') + [''] * 8
            r = dict(zip(head, p)); r['_f'] = os.path.basename(f); rows.append(r)
    return rows


def choice_ids():
    out = {}
    p = os.path.join(ROOT, 'work', 'check', 'choice_items.tsv')
    for l in open(p, encoding='utf-8').read().splitlines():
        if l.strip():
            k, f, n, w, t = l.split('\t')[:5]
            out[k] = (f, int(n))
    return out


def ins_widths(rows):
    def mx(pred, fb):
        L = [len(r['번역'] or r['원문']) for r in rows if pred(r)]
        return max(L) if L else fb
    dvl = mx(lambda r: r['파일'] == 'DVLNAME.DAT', 8)
    race = mx(lambda r: r['종류'] == 'RACE', 6)
    item = mx(lambda r: r['파일'] == 'ITEMNAME.DAT' and r['종류'] == 'REC1', 8)
    W = {'{8007}': 3, '{8006}': 4, '{801C}': 3, '{801B}': 3, '{8012}': race, '{801F}': race, '{8010}': dvl, '{8019}': dvl,
         '{8014}': max(item, dvl)}
    for c in ('{8013}', '{8015}', '{8016}', '{8017}', '{8018}'): W[c] = 8
    return W


def width(line, W):
    w = sum(line.count(c) * n for c, n in W.items())
    return w + len(TOK.sub('X', CTRL.sub('', line)))


def pages(t):
    return [p.split('{8001}') for p in t.split('{8002}')]          # {8003} = 쪽 안 키 대기(쪽 넘김 아님, 원문 {8002} 로만 나누면 쪽 ≤ 3줄)


def limits(r, ch):
    f, t = r['파일'], r['종류']
    if t == 'EVE':
        if r['id'] in ch:
            fn, n = ch[r['id']]
            if 'COMBDATA' in fn: return 9, 1, '전투 대화 선택지'
            return (19, 1, '선택지(2개)') if n <= 2 else (9, 1, '선택지(3~4개)')
        return 20, 3, '대사창'
    if f == 'BTL_SRF.MDT': return 11, 2, '전투 악마 대사'
    if f == 'BUTU_SRF.MDT': return 20, 2, '전투 대사(BUTU)'
    if t == 'REC1': return 8, 1, '이름'
    if t == 'RACE': return 6, 1, '종족'
    return None, None, '제자리(원문 길이)'


def check(rows):
    ch = choice_ids(); W = ins_widths(rows); bad = []
    for r in rows:
        ko = r.get('번역', '')
        if not ko: continue
        lim, nl, kind = limits(r, ch)
        if lim is None:                                            # 제자리: 원문 글자 수 이하
            a, b = width(r['원문'], {}), width(ko, {})
            if b > a: bad.append((r, kind, '글자 %d > 원문 %d' % (b, a)))
            continue
        Wr = W if r['종류'] == 'EVE' else {}                        # MDT 의 {8010} = 전투 대사 끝 표시(끼우기 아님)
        ja_w = max(width(l, Wr) for p in pages(r['원문']) for l in p)
        ja_nl = max(len(p) for p in pages(r['원문']))
        for k, p in enumerate(pages(ko)):
            if len(p) > max(nl, ja_nl): bad.append((r, kind, '%d쪽 %d줄 > %d줄' % (k + 1, len(p), nl)))
            for l in p:
                w = width(l, Wr)
                if w > lim and w > ja_w: bad.append((r, kind, '폭 %d > %d칸: %s' % (w, lim, l)))
    return bad, W


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    folder = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'my files', 'tsv')
    rows = load(folder); bad, W = check(rows)
    print('번역 줄', sum(1 for r in rows if r.get('번역')), '· 끼우기 폭', W, '· 넘침', len(bad))
    out = os.path.join(ROOT, 'work', 'check', '줄넘침.tsv')
    with open(out, 'w', encoding='utf-8') as f:
        f.write('id\t파일\t창\t문제\t번역\n')
        for r, kind, why in bad: f.write('%s\t%s\t%s\t%s\t%s\n' % (r['id'], r['_f'], kind, why, r['번역']))
    for r, kind, why in bad[:20]: print(r['id'], kind, why)
