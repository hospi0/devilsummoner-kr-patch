# -*- coding: utf-8 -*-
r"""설정 패드 화면 버튼 이름 한글화 (2026-11-28 하스피 «패드는 정적으로 찾아»)
  CFG_SET.BIN: 글자 묶음 0xA040 = 16×16 1비트(32 B) 칸, 0번 빈칸(1=オ 2=ー … 0x1A=定 … 0x1E=ジ) — 실행 중 빈 판(0x33A28 120×16)에 12px 간격 + 그림자로 찍음
               버튼 이름 0x42B46 = 8칸 고정 슬롯 × 8(글자 번호 u16, 0 = 빈칸)
  찾은 법: 패드 스테이트 VDP1 텍스처에서 빈 판을 빼 글자 화소 → «定» 행 비트로 CFG_SET 검색(0xA388).
  python tools/gfx_pad.py → work/check/미리보기_패드버튼.png · build.py 가 apply() 호출"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
from bdf import Font

G11 = Font(r'C:/claude/utils/font/Galmuri-v2.40.3/Galmuri11.bdf')
ATLAS, NGLYPH = 0xA040, 0x1F                # 0 ~ 0x1E
SLOTS, NSLOT = 0x42B46, 8
LABELS = ['라지 캔슬', '캔슬', '결정', '헬프 표시', '오토 리커버', '커맨드', '오토 맵', '데빌 애널라이즈']   # ラージキャンセル キャンセル 決定 ヘルプ表示 オートリカバー コマンド オートマップ デビルアナライズ


def glyph(ch):
    rows = [0] * 16
    if ch == ' ': return struct.pack('>16H', *rows)
    pts, _ = G11.draw(ch)
    for x, y in pts:
        X, Y = x + 1, y + 1                     # 잉크 y 3~13 → 4~14 행(원본 글자 4~15행), x 1~11
        rows[Y] |= 0x8000 >> X
    return struct.pack('>16H', *rows)


def build(c):
    syl = []                                    # 0번 = 끝 표시(빈칸 아님) → 띄어쓰기는 빈 글자 칸 하나를 따로
    for t in LABELS:
        for ch in t:
            if ch not in syl: syl.append(ch)
    assert len(syl) <= NGLYPH - 1, len(syl)
    c = bytearray(c)
    for i, ch in enumerate(syl, 1): c[ATLAS + 32 * i:ATLAS + 32 * (i + 1)] = glyph(ch)
    for i in range(len(syl) + 1, NGLYPH): c[ATLAS + 32 * i:ATLAS + 32 * (i + 1)] = bytes(32)
    for k, t in enumerate(LABELS):
        assert len(t) <= 8, t
        ids = [syl.index(ch) + 1 for ch in t] + [0] * (8 - len(t))
        c[SLOTS + 16 * k:SLOTS + 16 * (k + 1)] = struct.pack('>8H', *ids)
    return bytes(c)


def apply(get):
    import iso
    src = iso.Disc(1).read('/CFG_SET.BIN'); d = get('CFG_SET.BIN')
    new = build(src)
    d[ATLAS:ATLAS + 32 * NGLYPH] = new[ATLAS:ATLAS + 32 * NGLYPH]
    d[SLOTS:SLOTS + 16 * NSLOT] = new[SLOTS:SLOTS + 16 * NSLOT]
    return NSLOT


if __name__ == '__main__':
    import iso
    from PIL import Image, ImageDraw
    import vdp1cmd as V
    src = iso.Disc(1).read('/CFG_SET.BIN'); new = build(src)
    W, H = 120, 16
    plate = struct.unpack('>%dH' % (W * H), src[0x33A28:0x33A28 + W * H * 2])
    v = V.load(os.path.join(ROOT, 'work', 'mem', '패드'))
    origs = [0x4D200, 0x4E100, 0x4F000, 0x4FF00, 0x50E00, 0x51D00, 0x52C00, 0x53B00]

    def rgbimg(ws):
        im = Image.new('RGB', (W, H)); im.putdata([((p & 31) << 3, ((p >> 5) & 31) << 3, ((p >> 10) & 31) << 3) for p in ws]); return im

    def render(slot):
        ws = list(plate); ids = struct.unpack_from('>8H', new, SLOTS + 16 * slot); x0 = 20
        for gi in ids:
            if gi == 0: break
            rows = struct.unpack_from('>16H', new, ATLAS + 32 * gi)
            for y in range(16):
                for x in range(16):
                    if rows[y] >> (15 - x) & 1:
                        X, Y = x0 + x - 1, y - 2
                        if 0 <= X + 1 < W and 0 <= Y + 1 < H: ws[(Y + 1) * W + X + 1] = 0x8000
            for y in range(16):
                for x in range(16):
                    if rows[y] >> (15 - x) & 1:
                        X, Y = x0 + x - 1, y - 2
                        if 0 <= X < W and 0 <= Y < H: ws[Y * W + X] = 0xFFFF
            x0 += 12
        return rgbimg(ws)
    S = 4; sh = Image.new('RGB', (2 * W * S + 40, 8 * (H * S + 10) + 10), (40, 40, 50))
    for k, a in enumerate(origs):
        o = rgbimg(struct.unpack('>%dH' % (W * H), v[a:a + W * H * 2]))
        sh.paste(o.resize((W * S, H * S), Image.NEAREST), (10, 10 + k * (H * S + 10)))
        sh.paste(render(k).resize((W * S, H * S), Image.NEAREST), (W * S + 30, 10 + k * (H * S + 10)))
    out = os.path.join(ROOT, 'work', 'check', '미리보기_패드버튼.png'); sh.save(out); print(out)
