# -*- coding: utf-8 -*-
r"""1바이트 이름(악마·아이템·마법·종족) 한글 훅 — 전 모듈판 (2026-11-28, 하스피 «남은 이름훅 전부 만들고 빌더까지»)
  이름 칸 바이트: 머리 [M2][n+1] (n < 255) 또는 [M3][1+n//255][1+n%255], 뒤에 음절 수까지 M2 채움, 나머지 0.
    M2·M3 = 0xF2·0xF3(ヂ·ヅ — FONT8 빈 칸, 번역 결과 16×16 텍스트 사용 0). ⚠️옛 0xC1·0xC2(抖·扣)는 실제로 ʍ(MAG)·«10» 기호라 상점 환전 화면이 깨졌음.
    짧은(≤2음절) 이름부터 번호를 줘서 머리 2바이트로 — 1음절 이름만 뒤에 한 칸 빔.
  표(A.BIN 0 구역 0x06005000~0x0600B000): KIDX[n] u16(KSYL 안 위치) · KSYL = [음절 수][음절 s…](u16, s = 0x100+음절번호, 공백 0)
                                         KF8[s] 8×8 1bpp(8 B) · K16[s] u16 FONT16 칸(빌더 kmap).
  훅 종류(모듈마다 사본):
    chr8   (COMBAT·MAZE·NORMCOM, 글자 함수 = 칸 번호 R6 0→7) : 상태 훅 — 머리 끝 칸에서 앞 칸들 한꺼번에, 이후 자기 칸.
    glyph8 (위 셋의 8×8 그리기)                                 : FONT8 주소 분기(번호 ≥ 0x100 → KF8)
    str8   (EVENT·NORMCOM·LEVEL_UP·DA_3D, 바이트 문자열 R5 개수) : 머리 훅 — 표식이면 음절을 글자 함수로 직접(x += 8)
    glyph8e(위 넷의 8×8 그리기)                                  : FONT8 주소 분기
    st16   (16×16: EVENT·NORMCOM·LEVEL_UP·DA_3D 글자 그리기 · EVENT 대사 0x0602BCC0 · COMBAT 전투 대화 0x060518EC)
           : 상태 훅 — 표식(u16 0x00F2/0x00F3)부터 같은 줄·일정 간격으로 오는 호출을 이름 칸으로 보고 K16 코드로 다시 그림.
    DA_3D 글자판(0x0602E7A4)·스프라이트 문자열(0x0602E934)은 namehook_da 방식(한글 판 VDP1 0x48EB0~).
  python tools/namehook2.py  → 흉내기 검산(스테이트 RAM 위에서 원본 = «음절 코드를 바로 넣은 문자열» vs 훅 = «표식 이름»)
"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import sh2asm, han8gdm, han7gdm

A_LOAD = 0x06004000
FREE0, FREE1 = 0x06005000, 0x0600AF00          # 0x0600AF00~ = 이름 입력 주소 기본값 토막(name_entry)
ST0 = 0x06005000            # 상태 칸(훅마다 48 B)
CODE0 = 0x06005400          # 토막
FONT8_RAM = 0x00219150
M2, M3 = 0xF2, 0xF3         # 표식 (11-28 0xC1·0xC2 에서 옮김: 0xC1 = ʍ(MAG 기호) — 상점 환전 화면이 코드로 찍어 «신»으로 깨짐)
HEAD12 = bytes.fromhex('2f862f962fa62fb62fc62fd6')
JMP12 = bytes.fromhex('d001402b00090009')
L = 0x06020000

# 모듈별 자리(적재 0x06020000) — work/check/func_copies.json 과 같은 값(검사는 build 에서 바이트로)
SITES = {
    'COMBAT.BIN': dict(chr8=0x06046BD0, glyph8=0x06046FE8,
                       st16=[dict(fn=0x060518EC, pos='r5', line='r6', nst=1)]),
    'MAZE.BIN': dict(chr8=0x0603E5E0, glyph8=0x0603EA28),
    'NORMCOM.BIN': dict(chr8=0x06027A08, glyph8=0x06027E20, str8=0x06039250, glyph8e=0x06038DA0,
                        st16=[dict(fn=0x06038BA8, pos='r6', line='r5', nst=2)]),
    'EVENT.BIN': dict(str8=0x06051830, glyph8e=0x06051380,
                      st16=[dict(fn=0x06051188, pos='r6', line='r5', nst=2), dict(fn=0x0602BCC0, pos='r5', line='r6', nst=0),
                            dict(fn=0x0603B760, pos='r6', line='r7', nst=2, code='s0')]),   # 창 렌더러(업마전 목록 등 51곳, 11-28 실기 «ヂ0»)
    'LEVEL_UP.BIN': dict(str8=0x06029CF8, glyph8e=0x06029850, st16=[dict(fn=0x06029658, pos='r6', line='r5', nst=2)]),
    'DA_3D.BIN': dict(str8=0x0602B578, glyph8e=0x0602B0C8, st16=[dict(fn=0x0602AED0, pos='r6', line='r5', nst=2)]),
}


def disc_file(name):
    return bytearray(open(os.path.join(ROOT, 'work', 'disc1', name), 'rb').read())


def glyph_bytes(ch):
    g = han7gdm.glyph(ch)          # 7줄 높이(맨 아래 줄 비움 — 그림자가 칸 밖으로 넘쳐 얼룩, 11-28 하스피 «줄여»)
    return bytes(sum(0x80 >> x for x in range(8) if g[y][x]) for y in range(8))


# ───────── 표 ─────────
def plan(entries):
    """entries = [(파일, 위치, 칸 수, 한글)] → 번호 순서(짧은 이름 먼저) · 음절 목록"""
    first = {}                                                       # 같은 한글 이름은 번호 하나 공유(11-29 COMBAT 아이템 사본 268 → A.BIN 빈 구역 넘침)
    for i, e in enumerate(entries): first.setdefault(e[3], i)
    order = sorted(set(first.values()), key=lambda i: (len(entries[i][3].replace(' ', '')) > 2, i))
    un = {i: n for n, i in enumerate(order)}
    num = {i: un[first[e[3]]] for i, e in enumerate(entries)}
    syl = sorted({c for e in entries for c in e[3] if is_syl(c)})
    return num, syl


def name_bytes(n, text, cap):
    hdr = bytes([M2, n + 1]) if n < 255 else bytes([M3, 1 + n // 255, 1 + n % 255])
    k = len(text)
    b = (hdr + bytes([M2]) * max(0, k - len(hdr))).ljust(cap, b'\0')
    assert len(b) == cap, (text, cap)
    return b


RAW = {' ': 0, '：': 0xAF, '・': 0xAE, '’': 0xB2}      # 이름 칸에 그대로 찍을 원래 글자(FONT8·FONT16 같은 번호, < 0x100)
RAW.update({c: 0x01 + i for i, c in enumerate('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz')})   # 2026-11-28 영숫자 0x01~0x3E(원문 이름 SPAS12·M16A2·가르강튀아Q 그대로) — 가나 칸 0x3F~ 는 이름 음절이라 안 씀


def is_syl(c): return '가' <= c <= '힣' or 'ㄱ' <= c <= 'ㅣ'


def tables(entries, kmap):
    num, syl = plan(entries)
    sid = {c: 0x100 + i for i, c in enumerate(syl)}
    kf8 = b''.join(glyph_bytes(c) for c in syl)
    k16 = b''.join(struct.pack('>H', kmap[c]) for c in syl)
    kidx = [None] * (max(num.values()) + 1 if num else 0); ksyl = []
    for i, e in enumerate(entries):
        if kidx[num[i]] is not None: continue
        kidx[num[i]] = len(ksyl)
        ksyl += [len(e[3])] + [sid[c] if is_syl(c) else RAW[c] for c in e[3]]
    return num, syl, kf8, k16, kidx, ksyl


# ───────── 토막(조립문) ─────────
DRAW_SYL = r'''
    ; 음절 j(r6) → r4 = 코드(없으면 0). 쓰는 레지스터 r0~r3. 입력 r1 = 상태
    mov.w @(4,r1),r0
    extu.w r0,r0
    add r0,r0
    mov.l #%(KIDX)d,r2
    mov.w @(r0,r2),r3
    extu.w r3,r3
    add r3,r3
    mov.l #%(KSYL)d,r2
    add r3,r2
    mov.w @r2,r3
    extu.w r3,r3
    mov #0,r4
    cmp/hs r3,r6
    bt %(L)s_z
    mov r6,r0
    add #1,r0
    add r0,r0
    mov.w @(r0,r2),r4
    extu.w r4,r4
%(L)s_z:
'''


def stub_chr8(site, base, kidx, ksyl):
    """COMBAT 식 글자 함수(칸 번호 R6, R7 = 바이트, R4·R5 좌표, 스택 1) 상태 훅"""
    return sh2asm.assemble((r'''
        mov.l #%(ST)d,r1
        mov.b @r1,r0
        tst r0,r0
        bt chk
        mov.l @(8,r1),r2
        cmp/eq r2,r4
        bf chk
        mov.l @(12,r1),r2
        cmp/eq r2,r5
        bf chk
        mov.b @(1,r1),r0
        extu.b r0,r0
        cmp/hi r0,r6
        bf chk
        bra nz2
        sub r0,r6
    chk:
        mov #%(M2S)d,r2
        extu.b r2,r2
        cmp/eq r2,r7
        bt on2
        add #1,r2
        cmp/eq r2,r7
        bt on3
    off:
        mov #0,r0
        mov.b r0,@r1
        bra orig
        nop
    on2:
        mov #2,r0
        bra on
        nop
    on3:
        mov #3,r0
    on:
        mov.b r0,@(2,r1)
        mov r6,r0
        mov.b r0,@(1,r1)
        mov.l r4,@(8,r1)
        mov.l r5,@(12,r1)
        mov.l @r15,r2
        mov.l r2,@(32,r1)
        mov #1,r0
        mov.b r0,@r1
        rts
        nop
    nz2:
        mov.b @(2,r1),r0
        extu.b r0,r2
        cmp/hs r2,r6
        bt body
        mov r6,r0
        cmp/eq #1,r0
        bf hb2
        mov r2,r0
        cmp/eq #2,r0
        bf hi1
        mov r7,r0
        add #-1,r0
        mov.w r0,@(4,r1)
        bra hdone
        nop
    hi1:
        mov r7,r0
        mov.b r0,@(3,r1)
        rts
        nop
    hb2:
        mov.b @(3,r1),r0
        extu.b r0,r0
        add #-1,r0
        mov r0,r3
        shll8 r3
        sub r0,r3
        add r7,r3
        add #-1,r3
        mov r3,r0
        mov.w r0,@(4,r1)
    hdone:
        sts.l pr,@-r15
        mov.l r8,@-r15
        mov.l r9,@-r15
        mov r6,r9
        mov #0,r8
    hl:
        bsr dk
        mov r8,r6
        cmp/eq r9,r8
        bt hx
        bra hl
        add #1,r8
    hx:
        mov.l @r15+,r9
        mov.l @r15+,r8
        lds.l @r15+,pr
        rts
        nop
    body:
        sts.l pr,@-r15
        mov.l r8,@-r15
        mov r6,r8
        bsr dk
        nop
        mov r8,r0
        cmp/eq #7,r0
        bf bx
        mov.l #%(ST)d,r1
        mov #0,r0
        mov.b r0,@r1
    bx:
        mov.l @r15+,r8
        lds.l @r15+,pr
        rts
        nop
    dk:
        sts.l pr,@-r15
        mov.l r6,@-r15
        mov.l #%(ST)d,r1
    ''' + DRAW_SYL % dict(KIDX=kidx, KSYL=ksyl, L='dk') + r'''
        mov r4,r7
        mov.l @r15+,r6
        mov.l #%(ST)d,r1
        mov.b @(1,r1),r0
        extu.b r0,r0
        add r0,r6
        mov.l @(8,r1),r4
        mov.l @(12,r1),r5
        mov r5,r2
        add r2,r2
        add r2,r4
        mov.l @(32,r1),r0
        mov.l r0,@-r15
        mov.l #%(GLYPH)d,r0
        jsr @r0
        nop
        add #4,r15
        lds.l @r15+,pr
        rts
        nop
    orig:
        mov.l r8,@-r15
        mov.l r9,@-r15
        mov.l r10,@-r15
        mov.l r11,@-r15
        mov.l r12,@-r15
        mov.l r13,@-r15
        mov.l #%(BACK)d,r0
        jmp @r0
        nop
    ''') % dict(ST=site['st'], M2S=M2 - 256, GLYPH=site['glyph8'], BACK=site['chr8'] + 12), base)


def stub_font_c(base, kf8):
    """COMBAT 식 8×8 그리기: mov.l lit,r1 → 이 토막 ; jsr @r1 ; nop.  입력 R7 번호·R2 = 번호×8, 출력 R9"""
    return sh2asm.assemble((r'''
        mov #1,r0
        shll8 r0
        cmp/hs r0,r7
        bt k
        mov.l #%(F8)d,r9
        rts
        add r2,r9
    k:
        mov.l #%(KF)d,r9
        rts
        add r2,r9
    ''') % dict(F8=FONT8_RAM, KF=kf8 - 0x800), base)


def stub_font_e(base, kf8):
    """EVENT 식 8×8 그리기: (add r4,r4 ; add r4,r8) → jsr @r8 ; nop, 리터럴 → 이 토막. 입력 R4 = 번호×4, 출력 R8"""
    return sh2asm.assemble((r'''
        add r4,r4
        mov.l #2048,r1
        cmp/hs r1,r4
        bt k
        mov.l #%(F8)d,r8
        rts
        add r4,r8
    k:
        mov.l #%(KF)d,r8
        rts
        add r4,r8
    ''') % dict(F8=FONT8_RAM, KF=kf8 - 0x800), base)


def stub_str8(site, base, kidx, ksyl):
    """EVENT 식 바이트 문자열(R4 문자열, R5 개수, R6, R7 = x, 스택 3) 머리 훅: 표식이면 음절을 8×8 글자 함수로 직접(x += 8)"""
    return sh2asm.assemble((r'''
        mov.b @r4,r0
        extu.b r0,r0
        mov #%(M2S)d,r2
        extu.b r2,r2
        cmp/eq r2,r0
        bt yes2
        add #1,r2
        cmp/eq r2,r0
        bf orig
        mov.b @(1,r4),r0
        extu.b r0,r0
        add #-1,r0
        mov r0,r2
        shll8 r2
        sub r0,r2
        mov.b @(2,r4),r0
        extu.b r0,r0
        add r2,r0
        bra yes
        add #-1,r0
    yes2:
        mov.b @(1,r4),r0
        extu.b r0,r0
        add #-1,r0
    yes:
        mov.l #%(ST)d,r1
        mov.l r6,@(20,r1)
        mov.l r7,@(24,r1)
        mov.l r5,@(28,r1)
        mov.l @r15,r2
        mov.l r2,@(32,r1)
        mov.l @(4,r15),r2
        mov.l r2,@(36,r1)
        mov.l @(8,r15),r2
        mov.l r2,@(40,r1)
    cset:
        mov.w r0,@(4,r1)
        sts.l pr,@-r15
        mov.l r8,@-r15
        mov #0,r8
    lp:
        mov.l #%(ST)d,r1
        mov.l @(28,r1),r0
        cmp/hs r0,r8
        bt done
        mov r8,r6
    ''' + DRAW_SYL % dict(KIDX=kidx, KSYL=ksyl, L='s8') + r'''
        mov.l #%(ST)d,r1
        mov.l @(20,r1),r5
        mov.l @(24,r1),r6
        mov r8,r0
        shll2 r0
        add r0,r0
        add r0,r6
        mov.l @(32,r1),r7
        mov.l @(40,r1),r0
        mov.l r0,@-r15
        mov.l @(36,r1),r0
        mov.l r0,@-r15
        mov.l #%(GLYPH)d,r0
        jsr @r0
        nop
        add #8,r15
        bra lp
        add #1,r8
    done:
        mov.l @r15+,r8
        lds.l @r15+,pr
        rts
        nop
    orig:
        mov.l r8,@-r15
        mov.l r9,@-r15
        mov.l r10,@-r15
        mov.l r11,@-r15
        mov.l r12,@-r15
        mov.l r13,@-r15
        mov.l #%(BACK)d,r0
        jmp @r0
        nop
    ''') % dict(ST=site['st'], M2S=M2 - 256, GLYPH=site['glyph8e'], BACK=site['str8'] + 12), base)


def stub_st16(h, base, kidx, ksyl, k16):
    """16×16 상태 훅. h = dict(fn, pos, line, nst, st). 표식 u16 → 이후 같은 줄·일정 간격 호출을 이름 칸 k 로 보고 K16 코드로 그림"""
    P, LN = h['pos'], h['line']
    S0 = h.get('code') == 's0'      # 글자 번호가 스택[0](EVENT 창 렌더러 0x0603B760: R4 버퍼·R5 폭·R6 x·R7 y) — R4 는 ST+40(이번 호출)·ST+44(표식 때)
    pushes = ''.join(('        mov.l r4,@-r15\n' if S0 and i == 0 else '        mov.l @(%d,r1),r0\n        mov.l r0,@-r15\n' % (32 + 4 * i))
                     for i in reversed(range(h['nst']))) + ('        mov.l @(44,r1),r4\n' if S0 else '')
    saves = ''.join('        mov.l @(%d,r15),r2\n        mov.l r2,@(%d,r1)\n' % (4 * i, 32 + 4 * i) for i in range(h['nst']))
    entry = '        mov.l r4,@(40,r1)\n        mov.l @r15,r4\n' if S0 else ''
    restore = '        mov.l @(40,r1),r4\n' if S0 else ''
    keepbuf = '        mov.l @(40,r1),r2\n        mov.l r2,@(44,r1)\n' if S0 else ''
    return sh2asm.assemble((r'''
        mov.l #%(ST)d,r1
''' + entry + r'''
        mov.b @r1,r0
        tst r0,r0
        bf cont
    mk:
        mov r4,r0
        extu.w r0,r0
        mov #%(M2S)d,r2
        extu.b r2,r2
        cmp/eq r2,r0
        bt on2
        add #1,r2
        cmp/eq r2,r0
        bt on3
    orig:
''' + restore + r'''
        mov.l #%(TR)d,r0
        jmp @r0
        nop
    off:
        mov #0,r0
        mov.b r0,@r1
        bra mk
        nop
    on2:
        mov #2,r0
        bra on
        nop
    on3:
        mov #3,r0
    on:
        mov.b r0,@(2,r1)
        mov #1,r0
        mov.b r0,@(1,r1)
        mov.l %(P)s,@(8,r1)
        mov.l %(LN)s,@(12,r1)
        mov.l r5,@(20,r1)
        mov.l r6,@(24,r1)
        mov.l r7,@(28,r1)
''' + keepbuf + saves + r'''
        mov #1,r0
        mov.b r0,@r1
        rts
        nop
    cont:
        mov.l @(12,r1),r2
        cmp/eq r2,%(LN)s
        bf off
        mov.b @(1,r1),r0
        extu.b r0,r3
        cmp/eq #1,r0
        bf nk1
        mov.l @(8,r1),r2
        mov %(P)s,r0
        sub r2,r0
        tst r0,r0
        bt off
        mov.l r0,@(16,r1)
        bra chk
        nop
    nk1:
        mov.l @(16,r1),r2
        mul.l r3,r2
        sts macl,r2
        mov.l @(8,r1),r0
        add r0,r2
        cmp/eq %(P)s,r2
        bf off
    chk:
        mov.b @(2,r1),r0
        extu.b r0,r2
        cmp/hs r2,r3
        bt body
        mov r3,r0
        cmp/eq #1,r0
        bf hb2
        mov r2,r0
        cmp/eq #2,r0
        bf hi1
        mov r4,r0
        extu.w r0,r0
        add #-1,r0
        mov.w r0,@(4,r1)
        bra hdone
        nop
    hi1:
        mov r4,r0
        mov.b r0,@(3,r1)
        bra inc
        nop
    hb2:
        mov.b @(3,r1),r0
        extu.b r0,r0
        add #-1,r0
        mov r0,r2
        shll8 r2
        sub r0,r2
        mov r4,r0
        extu.w r0,r0
        add r0,r2
        add #-1,r2
        mov r2,r0
        mov.w r0,@(4,r1)
    hdone:
        sts.l pr,@-r15
        mov.l r8,@-r15
        mov.l r9,@-r15
        mov r3,r9
        mov #0,r8
    hl:
        bsr dk
        mov r8,r6
        cmp/eq r9,r8
        bt hx
        bra hl
        add #1,r8
    hx:
        mov.l @r15+,r9
        mov.l @r15+,r8
        lds.l @r15+,pr
    inc:
        ; 11-28: 이름 칸은 «머리 바이트 수·음절 수 중 큰 쪽»까지만 먹고 끝 — 대사 끼우기({8019} 등)는 이름 바이트 끝(0)에서
        ;         멈추므로, 고정 8칸으로 먹으면 뒤 «!! 나와라»가 빈칸으로 먹혔음(실기 «느낌표 떨어짐»)
        mov.l #%(ST)d,r1
        mov.b @(1,r1),r0
        extu.b r0,r0
        add #1,r0
        mov.b r0,@(1,r1)
        mov r0,r3
        mov.w @(4,r1),r0
        extu.w r0,r0
        add r0,r0
        mov.l #%(KIDX)d,r2
        mov.w @(r0,r2),r2
        extu.w r2,r2
        add r2,r2
        mov.l #%(KSYL)d,r0
        add r0,r2
        mov.w @r2,r2
        extu.w r2,r2
        mov.b @(2,r1),r0
        extu.b r0,r0
        cmp/hs r0,r2
        bt ie1
        mov r0,r2
    ie1:
        cmp/hs r2,r3
        bf ie2
        mov #0,r0
        mov.b r0,@r1
    ie2:
        rts
        nop
    body:
        sts.l pr,@-r15
        mov.l r8,@-r15
        mov r3,r8
        bsr dk
        mov r3,r6
        mov r8,r0
        cmp/eq #7,r0
        bf bx
        mov.l #%(ST)d,r1
        mov #0,r0
        mov.b r0,@r1
    bx:
        mov.l @r15+,r8
        lds.l @r15+,pr
        bra inc
        nop
    dk:
        sts.l pr,@-r15
        mov.l r6,@-r15
        mov.l #%(ST)d,r1
    ''' + DRAW_SYL % dict(KIDX=kidx, KSYL=ksyl, L='dk') + r'''
        mov #1,r0
        shll8 r0
        cmp/hs r0,r4
        bf dz
        mov.l #%(K16M)d,r2
        mov r4,r0
        add r0,r0
        mov.w @(r0,r2),r4
        extu.w r4,r4
    dz:
        mov.l @r15+,r3
        mov.l #%(ST)d,r1
        mov.l @(20,r1),r5
        mov.l @(24,r1),r6
        mov.l @(28,r1),r7
        mov.l @(16,r1),r2
        mul.l r3,r2
        sts macl,r2
        mov.l @(8,r1),r0
        add r2,r0
        mov r0,%(P)s
        mov.l @(12,r1),%(LN)s
''' + pushes + r'''
        mov.l #%(TR)d,r0
        jsr @r0
        nop
        add #%(POP)d,r15
        lds.l @r15+,pr
        rts
        nop
    ''') % dict(ST=h['st'], M2S=M2 - 256, P=P, LN=LN, KIDX=kidx, KSYL=ksyl, K16M=k16 - 0x200, TR=h['tramp'],
               POP=4 * h['nst']), base)


def tramp(fn, base):
    """원래 함수 머리(mov.l r8..r13,@-r15) 대신 실행 → fn+12 로 점프"""
    return sh2asm.assemble(('''
        mov.l r8,@-r15
        mov.l r9,@-r15
        mov.l r10,@-r15
        mov.l r11,@-r15
        mov.l r12,@-r15
        mov.l r13,@-r15
        mov.l #%d,r0
        jmp @r0
        nop
    ''') % (fn + 12), base)
