# -*- coding: utf-8 -*-
r"""이름 입력 한글화 (2026-11-28, 하스피 «이름입력 한글화해줘» · «한자는 숨겨» · «음절은 일단 가기구게고 같은 자모조합으로»)
  이름은 세 형태로 쓰임: KANJI.FON 번호(세이브 화면·대사 동적 칸 0x750~) · FONT16 코드(16×16) · 1바이트(8×8 FONT8, 0x23FFD0)
  → 원래 입력판의 가나 칸 110개(FONT16 코드 0x3F~0xAC ↔ JIS 번호 짝, 입력판 격자·대응표에서 그대로)에 «이름용 음절»을 배정하고
    FONT16·FONT8·KANJI.FON 의 그 칸을 같은 음절 그림으로. 코드↔JIS 짝은 원래 그대로라 게임의 변환 코드는 손 안 댐.
  음절 109 = 자음 19(ㄱㄴㄷㄹㅁㅂㅅㅇㅈㅊㅋㅌㅍㅎㄲㄸㅃㅆㅉ) × ㅏㅣㅜㅔㅗ + 기본 자음 14 × ㅓ.
  입력판: 히라가나판 → 한글1(ㄱ~ㄲ 15묶음), 가타카나판 → 한글2(ㄸㅃㅆㅉ + ㅓ줄). 맨 아래 줄 ー・←→END 그대로, 작은 가나 칸은 빈칸.
  한자판 숨김: 판 번호 0x06045E8E(7 한자·8 히라·9 가타) — 첫 판을 7 로 정하는 5곳 → 8, 탭 이동 9→7 → 8, 8→7 → 9.
  주소 기본값(平崎·朝日 각 2글자) → «히라사키 / 아사히»: 0x06032F20 을 A.BIN 토막(0x0600AF00) 호출로 — 글자마다 JIS 저장 + 동적 칸 복사(0x06030738).
  apply(base) → base 의 NAME.BIN·FONT16.FON·FONT8.FON·KANJI.FON·A.BIN 고침.  python tools/name_entry.py → 미리보기 work/check/이름입력판_미리보기.png"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import sh2asm, han8gdm, han7gdm
from bdf import Font

CHO = 'ㄱㄴㄷㄹㅁㅂㅅㅇㅈㅊㅋㅌㅍㅎㄲㄸㅃㅆㅉ'
CHO_IDX = {c: i for i, c in enumerate('ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ')}
VOW = 'ㅏㅣㅜㅔㅗ'
JUNG_IDX = {c: i for i, c in enumerate('ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ')}
L = 0x06020000
PAGES = {'한글1': (0x207E2, 0x20320), '한글2': (0x20922, 0x20450)}     # FONT16 격자 줄(20워드) · JIS 대응표 줄(19워드)
INIT7 = [0x06030CD8, 0x06030DAC, 0x06031048, 0x060311B2, 0x060330AC]     # «MOV #7,R1» → 8
TAB_97, TAB_87 = 0x06031344, 0x06031414                                  # 9→7 → 8 · 8→7 → 9
KANJI_FN, HIRA_FN, KATA_FN = 0x06030850, 0x060308FC, 0x060309A8          # 판 그리기 함수(판 번호와 따로 불림 — 실기 11-28 «한글1 탭인데 한자판»)
# 영문숫자판(판 10)은 원래 입력 단계 2(코드네임)에서만 — 단계 검사 4곳을 무조건으로(하스피 11-28 «영문 진행»)
#   앞 방향 9→10: 0x06031342 BT/S→BRA, 0x06031372 BT/S→BRA · 뒤 방향 8→10: 0x06031412 BT/S→BRA, 0x06031440 BF/S→NOP(지연 슬롯 MOV #10 은 그대로 실행)
JOB_KANJI = {0x68E: '회', 0xA1B: '사', 0x5D8: '원', 0x6D3: '학', 0xB79: '생', 0x8C9: '공', 0xFDC: '무',   # 会社員 学生 公務員
             0x9F4: '자', 0x603: '영', 0x7DD: '업', 0xFDE: '무', 0xB09: '직'}                              # 自営業 無職
JOB_SPARE = 0x1E7D                                                                                       # KANJI.FON 끝 빈 칸 → «알»
JOB_BAITO = 0x060405E0                                                                                   # NAME.BIN 0x205E0 = バイト 3칸
LETTERS = {chr(0x41 + i): (0x0B + i, 0xDC + i) for i in range(26)}       # A~Z: FONT16 코드 0x0B~ · KANJI.FON 전각 Ａ~(0xDC~) — 원래 영문판 표 값
ALNUM = {0x06031342: ('8d0b', 'a00b'), 0x06031372: ('8d02', 'a002'), 0x06031412: ('8d0b', 'a00b'), 0x06031440: ('8f0d', '0009')}
FN_LIT = {0x06033054: HIRA_FN, 0x06030D78: HIRA_FN, 0x06030E74: HIRA_FN, 0x06031204: HIRA_FN, 0x06031400: HIRA_FN, 0x06031498: KATA_FN}
ADDR_AT, ADDR_END = 0x06032F20, 0x06032F5E
STUB = 0x0600AF00                                                        # A.BIN 빈 구역 끝 256 B(이름 훅 표는 이 앞까지)
COPY = 0x06030738
CITY, WARD = '히라사', '아사히'                                       # 칸 3글자씩(하스피 11-28 «히라사 시 / 아사히 구»)
G14 = Font(r'C:/claude/utils/font/Galmuri-v2.40.3/Galmuri14.bdf')


def syl(c, v):
    return chr(0xAC00 + (CHO_IDX[c] * 21 + JUNG_IDX[v]) * 28)


def syllables():
    out = [syl(c, v) for c in CHO for v in VOW]
    out[out.index('까')] = '스'                                          # 하스피 11-28 «한글1에 까 대신 스»
    out += [syl(c, 'ㅓ') for c in CHO[:14]]
    return out                                                          # 95 + 14 = 109


def glyph16(ch):
    pts, _ = G14.draw(ch); rows = [0] * 16
    for x, y in pts:
        x += 1; y -= 3; assert 0 <= x < 16 and 0 <= y < 16, (ch, x, y); rows[y] |= 0x8000 >> x
    return struct.pack('>16H', *rows)


def glyph8(ch):
    g = han7gdm.glyph(ch)          # 7줄 높이(맨 아래 줄 비움 — 그림자가 칸 밖으로 넘쳐 얼룩, 11-28 하스피 «줄여»)
    return bytes(sum(0x80 >> x for x in range(8) if g[y][x]) for y in range(8))


def pairs(name):
    """원래 입력판의 가나 칸 (코드, JIS) 짝 110개 — 히라 55 · 가타 55 순"""
    out = []
    for fb, jb in PAGES.values():
        for r in range(6):
            for c in range(18):
                code = struct.unpack_from('>H', name, fb + 40 * r + 2 * c)[0]; jis = struct.unpack_from('>H', name, jb + 38 * r + 2 * c)[0]
                if 0x3F <= code <= 0xAC: out.append((code, jis))
    assert len(out) == 110 and sorted(c for c, _ in out) == list(range(0x3F, 0xAD)), len(out)
    return out


def layout():
    """판마다 (줄, 칸) → 음절. 한 줄 = 5칸 묶음 3개(칸 0~4, 6~10, 12~16)"""
    S = syllables(); groups = [S[i:i + 5] for i in range(0, 95, 5)] + [S[95:100], S[100:105], S[105:109]]
    pages = [{}, {}]
    for gi, grp in enumerate(groups):
        p, k = divmod(gi, 15); r, g = divmod(k, 3)
        for j, ch in enumerate(grp): pages[p][(r, 6 * g + j)] = ch
    # 한글2 4·5째 줄 A~Z 는 뺌(하스피 11-28 «이름입력에서 영어 다시 없애버려») — 빈칸
    return pages


def apply(base):
    """base = {파일: bytearray}(없으면 work/disc1 에서) → 고친 것들을 base 에 넣고 (음절→(코드, JIS)) 반환"""
    def get(f):
        if f not in base:
            q = os.path.join(ROOT, 'work', 'disc1', f)
            if os.path.exists(q): base[f] = bytearray(open(q, 'rb').read())
            else:
                import iso; base[f] = bytearray(iso.Disc(1).read('/' + f))
        return base[f]
    N = get('NAME.BIN'); F16 = get('FONT16.FON'); F8 = get('FONT8.FON'); KJ = get('KANJI.FON'); KJ2 = get('MMP/KANJI.FON'); A = get('A.BIN')   # 입력판은 MMP/KANJI.FON 사본으로 그림(실기 11-28)
    pr = pairs(bytes(open(os.path.join(ROOT, 'work', 'disc1', 'NAME.BIN'), 'rb').read()))
    S = syllables(); assign = {ch: pr[i] for i, ch in enumerate(S)}
    for ch, (code, jis) in assign.items():
        g16 = glyph16(ch); F16[32 * code:32 * code + 32] = g16; KJ[32 * jis:32 * jis + 32] = g16; KJ2[32 * jis:32 * jis + 32] = g16; F8[8 * code:8 * code + 8] = glyph8(ch)
    # 입력판: 1~5줄은 새 배치, 6줄은 가나 칸만 비움(ー・←→END 남김)
    lay = layout()
    for p, (fb, jb) in enumerate(PAGES.values()):
        for r in range(6):
            for c in range(18):
                o16, oj = fb + 40 * r + 2 * c, jb + 38 * r + 2 * c
                code = struct.unpack_from('>H', N, o16)[0]
                if r < 5 or 0x3F <= code <= 0xAC or code >= 0xCD:          # 6줄: 가나·탁음(ヴ) 칸 비움
                    ch = lay[p].get((r, c)) if r < 5 else None
                    cj = assign[ch] if ch in assign else LETTERS[ch] if ch else (0, 0)
                    struct.pack_into('>H', N, o16, cj[0]); struct.pack_into('>H', N, oj, cj[1])
    # 한자판 숨김
    for a in INIT7:
        o = a - L; assert N[o] & 0xF0 == 0xE0 and N[o + 1] == 7, hex(a); N[o + 1] = 8
    assert N[TAB_97 - L:TAB_97 - L + 2] == b'\xe1\x07' and N[TAB_87 - L:TAB_87 - L + 2] == b'\xe1\x07'
    N[TAB_97 - L + 1] = 8; N[TAB_87 - L + 1] = 9
    # (ALNUM 은 쓰지 않음 — 이름 단계에서 영문판은 좌표·표가 안 맞아 엉뚱한 JIS·크래시, 실기 11-28 → 한글2 빈 줄에 A~Z)
    for a, fn in FN_LIT.items():
        o = a - L; assert struct.unpack_from('>I', N, o)[0] == KANJI_FN, hex(a); struct.pack_into('>I', N, o, fn)
    # 주소 기본값: 0x06032F20 → 토막 호출
    o = ADDR_AT - L
    assert N[o:o + 4] == bytes.fromhex('915b2911'), N[o:o + 4].hex()
    hook = bytes.fromhex('d002400b0009a01a0009') + b'\0\x09' + struct.pack('>I', STUB)
    N[o:o + len(hook)] = hook
    for k in range(o + len(hook), ADDR_END - L, 2): N[k:k + 2] = b'\x00\x09'
    assert len(CITY) <= 3 and len(WARD) <= 3, '주소 칸은 시 3·구 3 글자({758}{759}{75A}市{75C}{75D}{75E}区)'
    lines = ['sts.l pr,@-r15', 'mov.l r8,@-r15', 'mov.l #%d,r8' % COPY]
    for i, (txt, slot0) in enumerate(((CITY, 0x758), (WARD, 0x75C))):
        for k, ch in enumerate(txt):
            jis = assign[ch][1]
            lines += ['mov.l #%d,r4' % jis, 'mov r4,r0', 'mov.w r0,@(%d,r9)' % (2 * (4 * i + k)), 'mov.l #%d,r5' % (slot0 + k), 'jsr @r8', 'nop']
    lines += ['mov.l @r15+,r8', 'lds.l @r15+,pr', 'rts', 'nop']
    blob = sh2asm.assemble('\n'.join(lines), STUB)
    a0 = STUB - 0x06004000
    assert len(blob) <= 0x100 and A[a0:a0 + len(blob)] == bytes(len(blob)), '토막 자리'
    A[a0:a0 + len(blob)] = blob
    # 직업 판(NAME.BIN 0x20540~, 19워드 줄 · KANJI.FON 번호) — FONT16 추출에 안 잡히는 사본(11-28 실기 «会社員» 원문). 한자 칸은 숨긴 한자판 전용이라
    # 그 칸 그림을 한글로 덮고, バイト(이름 음절 가나 칸)는 표를 [알(빈 칸 0x1E7D), 바(음절 칸), 0] 으로.
    for jis, ch in JOB_KANJI.items():
        assert KJ[32 * jis:32 * jis + 32] == KJ2[32 * jis:32 * jis + 32]
        g = glyph16(ch); KJ[32 * jis:32 * jis + 32] = g; KJ2[32 * jis:32 * jis + 32] = g
    assert not any(KJ[32 * JOB_SPARE:32 * JOB_SPARE + 32]); g = glyph16('알'); KJ[32 * JOB_SPARE:32 * JOB_SPARE + 32] = g; KJ2[32 * JOB_SPARE:32 * JOB_SPARE + 32] = g
    o = JOB_BAITO - L
    assert struct.unpack_from('>3H', N, o) == (0x1A7, 0x17B, 0x19F), struct.unpack_from('>3H', N, o)
    struct.pack_into('>3H', N, o, JOB_SPARE, assign['바'][1], 0)
    return assign


def preview():
    from PIL import Image
    base = {}; assign = apply(base); N = base['NAME.BIN']; F16 = base['FONT16.FON']
    im = Image.new('L', (18 * 18, 2 * 6 * 18 + 10), 0); px = im.load()
    for p, (fb, jb) in enumerate(PAGES.values()):
        for r in range(6):
            for c in range(18):
                code = struct.unpack_from('>H', N, fb + 40 * r + 2 * c)[0]
                for y in range(16):
                    w = F16[32 * code + 2 * y] << 8 | F16[32 * code + 2 * y + 1]
                    for x in range(16):
                        if w >> (15 - x) & 1: px[c * 18 + x, p * (6 * 18 + 10) + r * 18 + y] = 255
    os.makedirs(os.path.join(ROOT, 'work', 'check'), exist_ok=True)
    out = os.path.join(ROOT, 'work', 'check', '이름입력판_미리보기.png'); im.resize((im.width * 3, im.height * 3), Image.NEAREST).save(out)
    print('음절 %d · 미리보기 %s' % (len(assign), out))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    preview()
