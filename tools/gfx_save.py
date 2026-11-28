# -*- coding: utf-8 -*-
r"""로드·세이브 화면 판(本体·カートリッジ) 한글화 (2026-11-28) — LOAD.BIN·SAVE.BIN 안 RGB 104×24
  판: 카트리지(어두운) · 본체(어두운) · 본체(밝은). 글자 자리 = 줄 중앙값에서 크게 벗어난 화소(+1 팽창) → 같은 줄 양옆 바탕으로 직선 메움(가로 결 금속판)
  글자 꼴: 밝은 판 = 흰 글자 + 검은 그림자(+1,+1) · 어두운 판 = 어두운 글자 + 밝은 반사(+1,+1) — 색은 원본 글자에서 뽑음. 한글 Galmuri14.
  python tools/gfx_save.py → work/check/미리보기_세이브판.png (원본|한글) · build.py 가 apply() 호출"""
import os, struct, sys
from collections import Counter
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
from bdf import Font

G14 = Font(r'C:/claude/utils/font/Galmuri-v2.40.3/Galmuri14.bdf')
W, H = 104, 24
PLATES = {   # 이름: (LOAD 위치, SAVE 위치, 한글, 글자 시작 x 목록, 밝은 판?)
    '카트리지': (0x3466C, 0x34970, '카트리지', [14, 35, 56, 77], False),
    '본체어둠': (0x36D6C, 0x37070, '본체', [27, 64], False),
    '본체밝음': (0x380EC, 0x383F0, '본체', [27, 64], True),
}


def lum(p): return (p & 31) + ((p >> 5) & 31) + ((p >> 10) & 31)


def rgb(p): return ((p & 31), (p >> 5) & 31, (p >> 10) & 31)


def pack(r, g, b): return 0x8000 | (int(b) << 10) | (int(g) << 5) | int(r)


def text_mask(ws):
    m = [[False] * W for _ in range(H)]
    for y in range(3, H - 3):
        row = sorted(lum(ws[y * W + x]) for x in range(4, W - 4)); med = row[len(row) // 2]
        for x in range(4, W - 4):
            if abs(lum(ws[y * W + x]) - med) > 14: m[y][x] = True
    out = [r[:] for r in m]
    for y in range(H):
        for x in range(W):
            if m[y][x]:
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if 3 <= y + dy < H - 3 and 4 <= x + dx < W - 4: out[y + dy][x + dx] = True
    return out


def inpaint(ws, m):
    ws = list(ws)
    for y in range(H):
        x = 0
        while x < W:
            if not m[y][x]: x += 1; continue
            a = x - 1; b = x
            while b < W and m[y][b]: b += 1
            ca = rgb(ws[y * W + a]); cb = rgb(ws[y * W + min(b, W - 1)])
            for k in range(x, b):
                t = (k - a) / (b - a)
                ws[y * W + k] = pack(*[ca[i] + (cb[i] - ca[i]) * t + 0.5 for i in range(3)])
            x = b
    return ws


def colors(ws, m, bright):
    c = Counter(ws[y * W + x] for y in range(H) for x in range(W) if m[y][x])
    pts = sorted(c, key=lum)
    dark = [p for p in pts if c[p] >= 2][:3]; light = [p for p in pts if c[p] >= 2][-3:]
    return (light[-1], dark[0]) if bright else (dark[0], light[-1])     # (글자, 그림자/반사)


def draw(ws, text, xs, fg, sh):
    ws = list(ws)
    for ch, x0 in zip(text, xs):
        pts, _ = G14.draw(ch)
        pts = [(x0 + x, y + 2) for x, y in pts]              # Galmuri14 잉크 y 3~16 → 5~18
        for x, y in pts:
            if 0 <= x + 1 < W and 0 <= y + 1 < H: ws[(y + 1) * W + x + 1] = sh
        for x, y in pts: ws[y * W + x] = fg
    return ws


def make(orig, name):
    _, _, text, xs, bright = PLATES[name]
    ws = struct.unpack('>%dH' % (W * H), orig)
    m = text_mask(ws); fg, sh = colors(ws, m, bright)
    return struct.pack('>%dH' % (W * H), *draw(inpaint(ws, m), text, xs, fg, sh))


def apply(get):
    import iso
    n = 0
    for f, col in (('LOAD.BIN', 0), ('SAVE.BIN', 1)):
        src = iso.Disc(1).read('/' + f); d = get(f)
        for name, v in PLATES.items():
            off = v[col]; orig = src[off:off + W * H * 2]
            d[off:off + W * H * 2] = make(orig, name); n += 1
    return n


if __name__ == '__main__':
    import iso
    from PIL import Image, ImageDraw
    src = iso.Disc(1).read('/LOAD.BIN'); S = 5

    def img(b):
        ws = struct.unpack('>%dH' % (W * H), b)
        im = Image.new('RGB', (W, H)); im.putdata([((p & 31) << 3, ((p >> 5) & 31) << 3, ((p >> 10) & 31) << 3) for p in ws])
        return im.resize((W * S, H * S), Image.NEAREST)
    sh = Image.new('RGB', (2 * W * S + 40, len(PLATES) * (H * S + 20) + 20), (40, 40, 50)); dr = ImageDraw.Draw(sh)
    y = 20
    for name, v in PLATES.items():
        o = src[v[0]:v[0] + W * H * 2]
        sh.paste(img(o), (10, y)); sh.paste(img(make(o, name)), (W * S + 30, y)); y += H * S + 20
    out = os.path.join(ROOT, 'work', 'check', '미리보기_세이브판.png'); sh.save(out); print(out)
