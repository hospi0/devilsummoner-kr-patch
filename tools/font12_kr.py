# -*- coding: utf-8 -*-
r"""업마전 화면 한글 = FONT12.FON 에 12px 한글(Galmuri11) (2026-11-28)
  업마전은 FONT12.FON(0x000~0x1AF)을 FONT16 버퍼에 덮어쓰고 글자 간격 12px(실측 work/states/업마전_메뉴.png: x 16·28·40…, 메뉴 8칸).
  FONT16 의 한글(Galmuri14, 폭 13)은 12px 간격에서 겹치므로 업마전 문구는 FONT12 안의 칸을 씀:
   · 이름 입력 음절 109(name_entry, 가나 칸 0x3F~0xAC) → FONT12 같은 칸에도 같은 음절(업마전에서 주인공 이름)
   · 업마전 문구 음절: 이름 음절이면 그 칸, 아니면 FREE(탁음 가나 0xCD~0xFF · ✱ 0x11D~0x127 · 한자 0x128~0x1AF)
  build.py: plan() → Enc12 가 씀, write() 가 FONT12.FON 에 그림."""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
from bdf import Font

G11 = Font(r'C:/claude/utils/font/Galmuri-v2.40.3/Galmuri11.bdf')
FREE = [c for c in range(0xCD, 0x100) if c not in (0xF2, 0xF3)] + list(range(0x11D, 0x128)) + list(range(0x128, 0x1B0))   # 0xF2·0xF3 = 이름 훅 표식(업마전 글도 16×16 훅을 지남)
TOP = 3                                       # Galmuri11 한글 잉크 y 3~13 → 칸 0~10행(FONT12 한자 0~11행)


def name_codes():
    import name_entry as N
    nb = os.path.join(ROOT, 'work', 'disc1', 'NAME.BIN')
    if os.path.exists(nb): name = open(nb, 'rb').read()
    else:
        import iso; name = iso.Disc(1).read('/NAME.BIN')
    pr = N.pairs(bytes(name)); S = N.syllables()
    return {ch: pr[i][0] for i, ch in enumerate(S)}


def plan(syls):
    nm = name_codes(); m = {}; free = list(FREE)
    for ch in sorted(syls):
        if ch in nm: m[ch] = nm[ch]; continue
        if not free: raise ValueError('FONT12 칸 부족(업마전 음절 %d)' % len(syls))
        m[ch] = free.pop(0)
    return m, nm


def glyph12(ch):
    pts, _ = G11.draw(ch); rows = [0] * 16
    for x, y in pts:
        y -= TOP
        if not (0 <= x < 12 and 0 <= y < 12): raise ValueError('12px 칸 밖 %s (%d,%d)' % (ch, x, y))
        rows[y] |= 0x8000 >> x
    return struct.pack('>16H', *rows)


def write(f12, m, nm):
    for ch, code in list(nm.items()) + list(m.items()):
        f12[32 * code:32 * code + 32] = glyph12(ch)
