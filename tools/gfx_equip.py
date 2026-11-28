# -*- coding: utf-8 -*-
r"""장비 화면 능력치 글자 한글화 (2026-11-28) — 力知魔耐速運 세로 줄 + 剣攻撃·命中·銃攻撃·防御·回避·魔法威力 판
  출처: 장비 화면은 실행 중 VDP1 판(0x7C000 16×98 · 0x7C2C0 56×112, 4bpp)에 «전용 12px 글자 묶음» 18칸을 그린다.
    글자 묶음 = 1비트 16×16 칸(행 u16, 잉크 12×12 왼쪽 위) 18개: NORMCOM.BIN 0x54F78 · EVENT.BIN 0x55628 (RAM 0x06074F78)
      0力 1知 2魔 3耐 4速 5運 6剣 7攻 8撃 9命 10中 11銃 12防 13御 14回 15避 16法 17威
    이름 표 = u16 칸 번호 ×4 ×8줄 + 길이 ×8: NORMCOM.BIN 0x1A004 · EVENT.BIN 0x388DC
      剣攻撃 / 命中 / 銃攻撃 / 命中 / 防御 / 回避 / 魔法威力(2,16,17,0 — 0=力) / 防御
  한글: 칸 18개에 19글자(힘 지 마 내 속 운 + 검 공 격 명 중 총 방 어 회 피 법 위 력)가 필요해 한 칸 모자람
    → 魔法威力 줄을 «마법공격»(2,16,7,8)으로: 아래 줄 «방어»(마법 방어)와 짝, 검공격/명중·총공격/명중 꼴과 같음. 威 칸(17)은 안 씀.
  글꼴 Galmuri11(잉크 y 3~13 → 0~10).
  python tools/gfx_equip.py → work/check/미리보기_장비능력치글자.png (원본|한글 글자판) · build.py 가 apply() 호출"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
from bdf import Font

G11 = Font(r'C:/claude/utils/font/Galmuri-v2.40.3/Galmuri11.bdf')
GLYPH = {'NORMCOM.BIN': 0x54F78, 'EVENT.BIN': 0x55628}
TABLE = {'NORMCOM.BIN': 0x1A004, 'EVENT.BIN': 0x388DC}
N = 18
KO = '힘지마내속운검공격명중총방어회피법위'          # 칸 0~17 (17 위 = 안 쓰지만 威 대신 채워 둠)
ROW6_OLD = (2, 16, 17, 0); ROW6_NEW = (2, 16, 7, 8)   # 魔法威力 → 마법공격


def glyph(ch):
    pts, _ = G11.draw(ch); rows = [0] * 16
    for x, y in pts:
        y -= 3
        assert 0 <= x < 12 and 0 <= y < 12, (ch, x, y)
        rows[y] |= 0x8000 >> x
    return struct.pack('>16H', *rows)


def build():
    return b''.join(glyph(c) for c in KO)


def apply(get):
    import iso
    new = build()
    for f in GLYPH:
        src = iso.Disc(1).read('/' + f)
        d = get(f); g = GLYPH[f]; t = TABLE[f]
        assert bytes(d[g:g + N * 32]) == src[g:g + N * 32], f
        d[g:g + N * 32] = new
        r6 = t + 6 * 8
        assert struct.unpack_from('>4H', d, r6) == ROW6_OLD, f
        struct.pack_into('>4H', d, r6, *ROW6_NEW)
        assert struct.unpack_from('>H', d, t + 64 + 12)[0] == 4, f   # 줄 6 길이 4 그대로
    return len(GLYPH)


if __name__ == '__main__':
    import iso
    from PIL import Image, ImageDraw
    src = iso.Disc(1).read('/NORMCOM.BIN')[GLYPH['NORMCOM.BIN']:GLYPH['NORMCOM.BIN'] + N * 32]
    new = build()
    OLD = '力知魔耐速運剣攻撃命中銃防御回避法威'
    S = 5; C = 16 * S + 12
    sh = Image.new('RGB', (2 * C + 60, N * C + 30), (40, 40, 50)); dr = ImageDraw.Draw(sh)
    dr.text((10, 4), '원본', fill=(255, 255, 0)); dr.text((C + 40, 4), '한글', fill=(255, 255, 0))

    def put(b, g, ox, oy):
        for y in range(16):
            r = struct.unpack_from('>H', b, g * 32 + 2 * y)[0]
            for x in range(16):
                if r >> (15 - x) & 1: dr.rectangle([ox + x * S, oy + y * S, ox + x * S + S - 1, oy + y * S + S - 1], fill=(255, 255, 255))
    for g in range(N):
        y = 24 + g * C
        dr.rectangle([10, y, 10 + 12 * S, y + 12 * S], outline=(80, 80, 100)); dr.rectangle([C + 40, y, C + 40 + 12 * S, y + 12 * S], outline=(80, 80, 100))
        put(src, g, 10, y); put(new, g, C + 40, y)
        dr.text((10 + 13 * S, y), '%d' % g, fill=(255, 120, 120))
    out = os.path.join(ROOT, 'work', 'check', '미리보기_장비능력치글자.png'); sh.save(out); print(out)
