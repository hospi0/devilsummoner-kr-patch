# -*- coding: utf-8 -*-
r"""8×8 칸 안 «7줄 높이» 한글 (2026-11-28, 데빌 서머너 하스피 «줄여»)
  원본 FONT8 은 256자 모두 맨 아래 줄(7행)이 비어 있다 — 게임이 글자 오른쪽 아래(+1,+1)에 그림자를 찍고
  8줄 칸만 지우므로, 7행에 잉크가 있으면 그림자가 칸 밖(8행)으로 넘쳐 다음 줄 글자 위 얼룩으로 남는다.
  → hangul8comp(aww) 배치를 7줄(0~6행)로 다시 잡음. 받침 3줄(2줄이면 ㅇ·ㅁ·ㅊ 뭉개짐)은 그대로, 대신 초성·중성을 줄임.
  7열(자간)·7행(그림자 자리)은 늘 비움.  glyph(ch) → 8×8 0/1 행렬(7행 0)."""
import sys
sys.path.append(r'C:\claude\project\aww-kr-patch\tools')
import hangul8comp as hc
import han8gdm                                   # ㅉ 리터럴(hc.LIT_CHO['ㅉ']) 등록

_E = {5: 1, 7: 2}                                # ㅔ → 짧은 획 1개, ㅖ → 2개
_H3 = ['.##.', '####', '.##.']                   # ㅎ 4×3 (받침 있는 세로 모음)
_B3 = ['#..#', '####', '####']                   # ㅂ 4×3


def _lay(ch):
    g = [[0] * 8 for _ in range(8)]
    cho, jung, jong = hc.decompose(ch)
    comp = hc.COMPLEX.get(jung)
    vt = 'M' if comp else hc.VTYPE[jung]
    J = lambda: (hc._lit(g, hc.LIT_JONG7[jong], 0, 4) if jong in hc.LIT_JONG7 else hc._put(g, hc.JONG, jong, (1, 4, 5, 3)))
    if vt == 'V':
        if jong:
            hc._put(g, hc.CHO, cho, (0, 0, 4, 3)); hc._put(g, hc.JUNG, jung, (4, 0, 3, 4)); J()
        else:
            hc._put(g, hc.CHO, cho, (0, 1, 4, 5)); hc._put(g, hc.JUNG, jung, (4, 0, 3, 7))
    elif vt == 'H':
        if jong:
            hc._put(g, hc.CHO, cho, (1, 0, 5, 2)); hc._put(g, hc.JUNG, jung, (0, 2, 7, 2)); J()
        else:
            hc._put(g, hc.CHO, cho, (1, 0, 5, 4)); hc._put(g, hc.JUNG, jung, (0, 4, 7, 3))
    else:
        hj, vj = comp
        if jong:
            hc._put(g, hc.CHO, cho, (0, 0, 4, 2)); hc._put(g, hc.JUNG, vj, (4, 0, 3, 4)); hc._put(g, hc.JUNG, hj, (0, 2, 4, 2)); J()
        else:
            hc._put(g, hc.CHO, cho, (0, 0, 4, 4)); hc._put(g, hc.JUNG, vj, (4, 0, 3, 7)); hc._put(g, hc.JUNG, hj, (0, 4, 4, 3))
    return g


def glyph(ch):
    o = ord(ch) - 0xAC00
    if not 0 <= o < 11172:
        raise ValueError(ch)
    cho, jung, jong = o // 588, (o // 28) % 21, o % 28
    if jung in _E:                                # ㅔ·ㅖ: 자음 3칸 폭 + 3열 짧은 획 + 4·6열 세로획(han8gdm 과 같은 방식, 7줄)
        g = [[0] * 8 for _ in range(8)]
        c, jg = hc.decompose(ch)[0], hc.decompose(ch)[2]
        if jong:
            hc._put(g, hc.CHO, c, (0, 0, 3, 3)); top, bot = 0, 3
            if jg in hc.LIT_JONG7: hc._lit(g, hc.LIT_JONG7[jg], 0, 4)
            else: hc._put(g, hc.JONG, jg, (1, 4, 5, 3))
        else:
            hc._put(g, hc.CHO, c, (0, 1, 3, 5)); top, bot = 0, 6
        for y in range(top, bot + 1):
            g[y][4] = g[y][6] = 1
        mid = (top + bot) // 2
        want = [mid] if _E[jung] == 1 else [top + (bot - top) // 3, top + 2 * (bot - top) // 3 + 1]
        free = [y for y in range(top + 1, bot) if not g[y][2]]
        used = set()
        for w in want:
            cand = [y for y in free if y not in used and all(abs(y - u) > 1 for u in used)]
            y = min(cand, key=lambda y: abs(y - w)) if cand else w
            used.add(y); g[y][3] = 1
    else:
        g = _lay(ch)
        vert = jung in (0, 1, 2, 3, 4, 6, 20)
        if cho == 18 and vert and jong:
            for y in range(3):
                for x in range(4): g[y][x] = 1 if _H3[y][x] == '#' else 0
        if cho == 7 and vert and jong:
            for y in range(3):
                for x in range(4): g[y][x] = 1 if _B3[y][x] == '#' else 0
    for x in range(8): g[7][x] = 0
    for y in range(8): g[y][7] = 0
    return g
