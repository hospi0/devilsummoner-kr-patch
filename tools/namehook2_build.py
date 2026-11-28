# -*- coding: utf-8 -*-
r"""이름 훅 조립(2026-11-28) — namehook2 의 토막들을 모듈마다 붙이고 A.BIN 표를 채움 + DA_3D 글자판·스프라이트(새 표식 형식)
  build(entries, kmap) → ({파일: 바뀐 바이트}, 정보)"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sh2asm
from namehook2 import (A_LOAD, FREE0, FREE1, ST0, CODE0, FONT8_RAM, M2, HEAD12, JMP12, L, SITES, DRAW_SYL,
                       disc_file, tables, name_bytes, stub_chr8, stub_font_c, stub_font_e, stub_str8, stub_st16, tramp)

DA = dict(atlas=0x0602E7A4, strf=0x0602E934, sprite=0x0602E7EC, render=0x0602B0C8, desc=0x06063E30,
          vram_ko=0x48EB0, vram_end=0x51360)
DA_K0 = 0x30C3                       # 스프라이트 번호: 0xCECA + 4k (16비트) ≡ 0x91D6(= 0x48EB0/8) → 한글 s(0x100+i) = 0x30C3 + i


def stub_da_atlas(n_ko, base):
    return sh2asm.assemble((r'''
        sts.l pr,@-r15
        mov.l r8,@-r15
        mov #0,r8
    lp:
        mov.l #%(DESC)d,r2
        mov.l r2,@-r15
        mov #61,r2
        mov.l r2,@-r15
        mov r8,r4
        mov #2,r5
        mov #0,r6
        mov r8,r7
        shll2 r7
        add r7,r7
        mov.l #256,r0
        cmp/hs r0,r8
        bf sm
        mov.l #%(OFF)d,r0
        sub r0,r7
    sm:
        mov.l #%(REN)d,r0
        jsr @r0
        nop
        add #8,r15
        add #1,r8
        mov.l #%(END)d,r0
        cmp/hs r0,r8
        bf lp
        mov.l @r15+,r8
        lds.l @r15+,pr
        rts
        nop
    ''') % dict(DESC=DA['desc'], OFF=0x800 + 0x79E8, REN=DA['render'], END=0x100 + n_ko), base)


def stub_da_spr(st, base, kidx, ksyl):
    """0x0602E934(R4 문자열, R5 칸 수, R6, R7, 스택 1) 머리: 표식이면 음절 스프라이트(번호 0x30C3+i), R6 = R7 + 8k"""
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
        mov.w r0,@(4,r1)
        mov.l r6,@(20,r1)
        mov.l r7,@(24,r1)
        mov.l r5,@(28,r1)
        mov.l @r15,r2
        mov.l r2,@(32,r1)
        sts.l pr,@-r15
        mov.l r8,@-r15
        mov #0,r8
    lp:
        mov.l #%(ST)d,r1
        mov.l @(28,r1),r0
        cmp/hs r0,r8
        bt done
        mov r8,r6
    ''' + DRAW_SYL % dict(KIDX=kidx, KSYL=ksyl, L='sp') + r'''
        mov #1,r0
        shll8 r0
        cmp/hs r0,r4
        bf spz
        mov.l #%(KADD)d,r1
        add r1,r4
    spz:
        mov.l #%(ST)d,r1
        mov.l @(20,r1),r5
        mov.l @(24,r1),r6
        mov r8,r0
        shll2 r0
        add r0,r0
        add r0,r6
        tst r8,r8
        bt noext
        exts.w r6,r6
    noext:
        mov.l @(32,r1),r7
        mov.l #%(SPR)d,r0
        jsr @r0
        nop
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
    ''') % dict(ST=st, M2S=M2 - 256, KADD=DA_K0 - 0x100, SPR=DA['sprite'], BACK=DA['strf'] + 12), base)


# ───────── 8×8 글자판 스프라이트 문자열(장비 NORMCOM·상점 EVENT, 2026-11-28 실기 «A5AAAA») ─────────
#   원래: 문자열 함수(R4 문자열, R5 칸 수, R6, R7 = x, 스택 1) → 글자마다 스프라이트 함수(R4 = 번호, R5 = R6, R6 = R7 + 8k, R7 = 스택0)
#   스프라이트 원본 = VDP1 (글자판 시작 워드 @BASEV)*8 + 번호*32 — 256칸 글자판(아틀라스 함수가 그림)
#   한글: 음절을 VDP1 0x73800(NORMCOM 스테이트 8장 모두 빈 자리, 245칸)에 «필요할 때» 그려 두고 재사용
#     캐시 = 칸마다 꼬리표(음절 코드)·합계(VRAM 32 B 합) — 다른 장면이 그 자리를 덮었으면 합계가 달라져 다시 그림
SPR8 = {'NORMCOM.BIN': dict(strf=0x06039C0C, spr=0x06039AC4, ren=0x06038DA0, basev=0x06076004),
        'EVENT.BIN': dict(strf=0x060584E4, spr=0x0605839C, ren=0x06051380, basev=0x060766B4)}
CVRAM, CSLOTS = 0x73800, 245
CRR, CTAG, CSUM = 0x06004C00, 0x06004C04, 0x06004DF0          # A.BIN 0 구역(0x06004BF0~, 참조 0) — 끝 0x06004FDA


def stub_spr8(site, st, base, kidx, ksyl, sof, desc):
    return sh2asm.assemble((r'''
        mov.b @r4,r0
        extu.b r0,r0
        mov #%(M2S)d,r2
        extu.b r2,r2
        cmp/eq r2,r0
        bt yes2
        add #1,r2
        cmp/eq r2,r0
        bt m3
        mov.l r8,@-r15
        mov.l r9,@-r15
        mov.l r10,@-r15
        mov.l r11,@-r15
        mov.l r12,@-r15
        mov.l r13,@-r15
        mov.l #%(BACK)d,r0
        jmp @r0
        nop
    m3:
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
        mov.w r0,@(4,r1)
        mov.l r6,@(20,r1)
        mov.l r7,@(24,r1)
        mov.l r5,@(28,r1)
        mov.l @r15,r2
        mov.l r2,@(32,r1)
        sts.l pr,@-r15
        mov.l r8,@-r15
        mov #0,r8
    lp:
        mov.l #%(ST)d,r1
        mov.l @(28,r1),r0
        cmp/hs r0,r8
        bt done
        mov r8,r6
    ''' + DRAW_SYL % dict(KIDX=kidx, KSYL=ksyl, L='q8') + r'''
        mov #1,r0
        shll8 r0
        cmp/hs r0,r4
        bf raw
        bsr ens
        nop
    raw:
        mov.l #%(ST)d,r1
        mov.l @(20,r1),r5
        mov.l @(24,r1),r6
        mov r8,r0
        shll2 r0
        add r0,r0
        add r0,r6
        tst r8,r8
        bt noext
        exts.w r6,r6
    noext:
        mov.l @(32,r1),r7
        mov.l #%(SPR)d,r0
        jsr @r0
        nop
        bra lp
        add #1,r8
    done:
        mov.l @r15+,r8
        lds.l @r15+,pr
        rts
        nop
    ens:
        sts.l pr,@-r15
        mov.l r8,@-r15
        mov.l r9,@-r15
        mov.l r10,@-r15
        mov r4,r9
        mov.l #%(SOF)d,r1
        add r4,r1
        mov.l #256,r0
        sub r0,r1
        mov.b @r1,r10
        extu.b r10,r10
        mov.l #%(NS)d,r0
        cmp/hs r0,r10
        bt miss
        mov r10,r0
        add r0,r0
        mov.l #%(CTAG)d,r1
        mov.w @(r0,r1),r2
        extu.w r2,r2
        cmp/eq r9,r2
        bf miss
        bsr csum
        nop
        mov r10,r1
        add r1,r1
        mov.l #%(CSUM)d,r2
        add r2,r1
        mov.w @r1,r2
        extu.w r2,r2
        cmp/eq r0,r2
        bt have
        bra rend
        nop
    miss:
        mov.l #%(CRR)d,r1
        mov.w @r1,r10
        extu.w r10,r10
        mov r10,r0
        add #1,r0
        mov.l #%(NS)d,r2
        cmp/hs r2,r0
        bf nw
        mov #0,r0
    nw:
        mov.w r0,@r1
        mov.l #%(SOF)d,r1
        add r9,r1
        mov.l #256,r0
        sub r0,r1
        mov.b r10,@r1
        mov r10,r0
        add r0,r0
        mov.l #%(CTAG)d,r1
        mov.w r9,@(r0,r1)
    rend:
        bsr vad
        nop
        mov #8,r3
        mov #0,r0
    clr:
        mov.l r0,@r1
        dt r3
        bf/s clr
        add #4,r1
        mov.l @r1,r8
        mov.l #%(DESC)d,r0
        mov.l r0,@-r15
        mov #0,r0
        mov.l r0,@-r15
        mov r9,r4
        mov #2,r5
        mov #0,r6
        mov r10,r7
        shll2 r7
        add r7,r7
        mov.l #%(REN)d,r0
        jsr @r0
        nop
        add #8,r15
        bsr vad
        nop
        add #32,r1
        mov.l r8,@r1
        bsr csum
        nop
        mov r10,r1
        add r1,r1
        mov.l #%(CSUM)d,r2
        add r2,r1
        mov.w r0,@r1
    have:
        mov.l #%(BASEV)d,r1
        mov.w @r1,r2
        extu.w r2,r2
        mov r10,r4
        shll2 r4
        mov.l #%(VW)d,r0
        add r0,r4
        sub r2,r4
        extu.w r4,r4
        shlr2 r4
        mov.l @r15+,r10
        mov.l @r15+,r9
        mov.l @r15+,r8
        lds.l @r15+,pr
        rts
        nop
    vad:
        mov r10,r1
        shll2 r1
        shll2 r1
        add r1,r1
        mov.l #%(VADDR)d,r0
        rts
        add r0,r1
    csum:
        sts.l pr,@-r15
        bsr vad
        nop
        lds.l @r15+,pr
        mov #8,r3
        mov #0,r0
    cs:
        mov.l @r1+,r2
        add r2,r0
        dt r3
        bf cs
        mov r0,r2
        shlr16 r2
        add r2,r0
        rts
        extu.w r0,r0
    ''') % dict(ST=st, M2S=M2 - 256, SPR=site['spr'], REN=site['ren'], BASEV=site['basev'], BACK=site['strf'] + 12,
                 SOF=sof, NS=CSLOTS, CTAG=CTAG, CSUM=CSUM, CRR=CRR, DESC=desc, VW=CVRAM // 8, VADDR=0x25C00000 + CVRAM), base)


# ───────── 8×8 렌더러 자체 상태 훅(상점 텍스처 등 «렌더러를 직접 부르는» 경로, 2026-11-28 실기 상점 «AAAAA») ─────────
#   렌더러(R4 코드, R5 색, R6 x, R7 y, 스택 [번호, 설명표])를 같은 설명표·같은 y·x 가 8씩 느는 호출로 따라감:
#   0xC1 → 기억(안 그림) · 다음 바이트 = 이름 번호+1 → 음절 0·1 을 x0·x0+8 에 · 이어지는 0xC1 = 음절 (x−x0)/8
#   0xC2 → 두 바이트 더(번호 = (hi−1)×255 + lo−1) → 음절 0·1·2. 끊기면(다른 줄·다른 표·간격 다름·다른 코드) 원래대로.
G8ST = {}   # 11-28 뺌: 상점은 이 렌더러를 안 씀(진짜 경로 = BUF8) — 쓸데없는 훅 금지(하스피)


def stub_g8st(fn, st, base, kidx, ksyl, tr):
    return sh2asm.assemble((r'''
        mov.l #%(ST)d,r1
        mov.b @r1,r0
        tst r0,r0
        bt idle
        mov.l @(12,r1),r2
        cmp/eq r7,r2
        bf brk
        mov.l @(4,r15),r2
        mov.l @(16,r1),r3
        cmp/eq r2,r3
        bf brk
        mov.l @r15,r2
        mov.l @(24,r1),r3
        cmp/eq r2,r3
        bf brk
        mov.l @(28,r1),r2
        add #8,r2
        cmp/eq r6,r2
        bf brk
        mov.l r6,@(28,r1)
        mov.b @r1,r0
        cmp/eq #1,r0
        bt m1
        cmp/eq #2,r0
        bt m2
        cmp/eq #3,r0
        bt m3
        mov #%(M2S)d,r2
        extu.b r2,r2
        cmp/eq r2,r4
        bf brk
        mov.l @(8,r1),r2
        mov r6,r3
        sub r2,r3
        shlr2 r3
        shlr r3
        mov r3,r0
        bra rng
        mov r3,r2
    brk:
        mov #0,r0
        mov.b r0,@r1
    idle:
        mov #%(M2S)d,r2
        extu.b r2,r2
        cmp/eq r2,r4
        bt s1
        add #1,r2
        cmp/eq r2,r4
        bt s2
        mov.l #%(TR)d,r0
        jmp @r0
        nop
    s1:
        bra sv
        mov #1,r0
    s2:
        mov #2,r0
    sv:
        mov.b r0,@r1
        mov.l r6,@(8,r1)
        mov.l r6,@(28,r1)
        mov.l r7,@(12,r1)
        mov.l r5,@(20,r1)
        mov.l @(4,r15),r2
        mov.l r2,@(16,r1)
        mov.l @r15,r2
        mov.l r2,@(24,r1)
        rts
        nop
    m2:
        mov r4,r0
        mov.b r0,@(3,r1)
        mov #3,r0
        mov.b r0,@r1
        rts
        nop
    m1:
        mov r4,r0
        add #-1,r0
        mov.w r0,@(4,r1)
        mov #0,r0
        bra rngm
        mov #1,r2
    m3:
        mov.b @(3,r1),r0
        extu.b r0,r0
        add #-1,r0
        mov r0,r2
        shll8 r2
        sub r0,r2
        add r4,r2
        add #-1,r2
        mov r2,r0
        mov.w r0,@(4,r1)
        mov #0,r0
        mov #2,r2
    rngm:
        mov r0,r3
        mov #4,r0
        mov.b r0,@r1
        mov r3,r0
    rng:
        ; r0 = 첫 k, r2 = 끝 k
        sts.l pr,@-r15
        mov.l r8,@-r15
        mov.l r9,@-r15
        mov r0,r8
        mov r2,r9
    lp:
        mov.l #%(ST)d,r1
        mov r8,r6
    ''' + DRAW_SYL % dict(KIDX=kidx, KSYL=ksyl, L='g8') + r'''
        mov.l #%(ST)d,r1
        mov.l @(20,r1),r5
        mov.l @(8,r1),r6
        mov r8,r0
        shll2 r0
        add r0,r0
        add r0,r6
        mov.l @(12,r1),r7
        mov.l @(16,r1),r0
        mov.l r0,@-r15
        mov.l @(24,r1),r0
        mov.l r0,@-r15
        mov.l #%(TR)d,r0
        jsr @r0
        nop
        add #8,r15
        cmp/eq r9,r8
        bt done
        bra lp
        add #1,r8
    done:
        mov.l @r15+,r9
        mov.l @r15+,r8
        lds.l @r15+,pr
        rts
        nop
    ''') % dict(ST=st, M2S=M2 - 256, TR=tr), base)


# ───────── RAM 버퍼 블리터 상태 훅(상점 목록 = EVENT 0x0603556A 루프 → 0x0602D868, 2026-11-28) ─────────
#   블리터(R4 버퍼, R5 폭, R6 x, R7 y, 스택 [코드, 색]) → 안쪽 0x0602D734 가 @FONTV(FONT8 포인터) + 코드×8 을 읽음(코드는 1바이트)
#   같은 버퍼·y, x 8씩 증가 호출을 따라 표식 → 음절: @FONTV 를 잠깐 KF8+8i 로 바꾸고 코드 0 으로 안쪽 함수 호출 후 되돌림
BUF8 = {'EVENT.BIN': dict(fn=0x0602D868, inner=0x0602D734, fontv=0x0606259C)}


def stub_buf8(site, st, base, kidx, ksyl, kf8, tr):
    return sh2asm.assemble((r'''
        mov.l @r15,r3
        extu.b r3,r3
        mov.l #%(ST)d,r1
        mov.b @r1,r0
        tst r0,r0
        bt idle
        mov.l @(12,r1),r2
        cmp/eq r7,r2
        bf brk
        mov.l @(16,r1),r2
        cmp/eq r4,r2
        bf brk
        mov.l @(28,r1),r2
        add #8,r2
        cmp/eq r6,r2
        bf brk
        mov.l r6,@(28,r1)
        mov.b @r1,r0
        cmp/eq #1,r0
        bt m1
        cmp/eq #2,r0
        bt m2
        cmp/eq #3,r0
        bt m3
        mov #%(M2S)d,r2
        extu.b r2,r2
        cmp/eq r2,r3
        bf brk
        mov.l @(8,r1),r2
        mov r6,r0
        sub r2,r0
        shlr2 r0
        shlr r0
        bra rng
        mov r0,r2
    brk:
        mov #0,r0
        mov.b r0,@r1
    idle:
        mov #%(M2S)d,r2
        extu.b r2,r2
        cmp/eq r2,r3
        bt s1
        add #1,r2
        cmp/eq r2,r3
        bt s2
        mov.l #%(TR)d,r0
        jmp @r0
        nop
    s1:
        bra sv
        mov #1,r0
    s2:
        mov #2,r0
    sv:
        mov.b r0,@r1
        mov.l r6,@(8,r1)
        mov.l r6,@(28,r1)
        mov.l r7,@(12,r1)
        mov.l r4,@(16,r1)
        mov.l r5,@(20,r1)
        mov.l @(4,r15),r2
        mov.l r2,@(24,r1)
        rts
        nop
    m2:
        mov r3,r0
        mov.b r0,@(3,r1)
        mov #3,r0
        mov.b r0,@r1
        rts
        nop
    m1:
        mov r3,r0
        add #-1,r0
        mov.w r0,@(4,r1)
        mov #0,r0
        bra rngm
        mov #1,r2
    m3:
        mov.b @(3,r1),r0
        extu.b r0,r0
        add #-1,r0
        mov r0,r2
        shll8 r2
        sub r0,r2
        add r3,r2
        add #-1,r2
        mov r2,r0
        mov.w r0,@(4,r1)
        mov #0,r0
        mov #2,r2
    rngm:
        mov r0,r3
        mov #4,r0
        mov.b r0,@r1
        mov r3,r0
    rng:
        sts.l pr,@-r15
        mov.l r8,@-r15
        mov.l r9,@-r15
        mov.l r10,@-r15
        mov r0,r8
        mov r2,r9
        mov.l #%(FONTV)d,r1
        mov.l @r1,r10
    lp:
        mov.l #%(ST)d,r1
        mov r8,r6
    ''' + DRAW_SYL % dict(KIDX=kidx, KSYL=ksyl, L='b8') + r'''
        mov #1,r0
        shll8 r0
        cmp/hs r0,r4
        bf rawc
        sub r0,r4
        shll2 r4
        add r4,r4
        mov.l #%(KF8)d,r0
        add r0,r4
        mov.l #%(FONTV)d,r1
        mov.l r4,@r1
        mov #0,r4
    rawc:
        mov.l #%(ST)d,r1
        mov.l @(24,r1),r0
        mov.l r0,@-r15
        mov.l r4,@-r15
        mov.l @(16,r1),r4
        mov.l @(20,r1),r5
        mov.l @(8,r1),r6
        mov r8,r0
        shll2 r0
        add r0,r0
        add r0,r6
        mov.l @(12,r1),r7
        mov.l #%(INNER)d,r0
        jsr @r0
        nop
        add #8,r15
        mov.l #%(FONTV)d,r1
        mov.l r10,@r1
        cmp/eq r9,r8
        bt done
        bra lp
        add #1,r8
    done:
        mov.l @r15+,r10
        mov.l @r15+,r9
        mov.l @r15+,r8
        lds.l @r15+,pr
        rts
        nop
    ''') % dict(ST=st, M2S=M2 - 256, TR=tr, FONTV=site['fontv'], INNER=site['inner'], KF8=kf8), base)


def build(entries, kmap, base=None):
    """base = {파일: 이미 고친 바이트}(빌더의 텍스트 재작성 결과) — 그 위에 훅을 얹음"""
    base = base or {}
    get = lambda n: bytearray(base[n]) if n in base else disc_file(n)
    out = {n: get(n) for n in ['A.BIN'] + list(SITES)}
    A = out['A.BIN']
    assert A[FREE0 - A_LOAD:FREE1 - A_LOAD] == bytes(FREE1 - FREE0), 'A.BIN 빈 구역이 0 이 아님'
    num, syl, kf8b, k16b, kidx, ksyl = tables(entries, kmap)
    assert len(syl) <= (DA['vram_end'] - DA['vram_ko']) // 32, 'DA_3D 한글 판 넘침(음절 %d)' % len(syl)
    for i, (f, off, cap, t) in enumerate(entries):
        b = out.setdefault(f, get(f)); b[off:off + cap] = name_bytes(num[i], t, cap)

    def layout(code_len):
        kf8 = (CODE0 + code_len + 15) & ~15
        k16 = kf8 + len(kf8b); kx = (k16 + len(k16b) + 3) & ~3; ks = kx + 2 * len(kidx)
        e0 = ks + 2 * len(ksyl); sof = e0; dsc = (sof + len(syl) + 15) & ~15
        return kf8, k16, kx, ks, sof, dsc, dsc + 16
    code_len = 0x1800
    for _ in range(3):
        kf8, k16, kx, ks, sof, dsc, end = layout(code_len)
        code = bytearray(); st_n = [0]; patches = []

        def put(fn):
            a0 = CODE0 + len(code); blob = fn(a0); code.extend(blob); code.extend(b'\0' * ((-len(code)) % 4)); return a0

        def new_st():
            a = ST0 + 48 * st_n[0]; st_n[0] += 1; return a
        for f, s in SITES.items():
            if 'chr8' in s:
                site = dict(s, st=new_st())
                patches.append((f, s['chr8'], 'head', put(lambda b: stub_chr8(site, b, kx, ks))))
                patches.append((f, s['glyph8'], 'fontc', put(lambda b: stub_font_c(b, kf8))))
            if 'str8' in s:
                site = dict(s, st=new_st())
                patches.append((f, s['str8'], 'head', put(lambda b: stub_str8(site, b, kx, ks))))
                patches.append((f, s['glyph8e'], 'fonte', put(lambda b: stub_font_e(b, kf8))))
            for h0 in s.get('st16', []):
                h = dict(h0, st=new_st())
                h['tramp'] = put(lambda b: tramp(h['fn'], b))
                patches.append((f, h['fn'], 'head', put(lambda b: stub_st16(h, b, kx, ks, k16))))
        sda = new_st()
        patches.append(('DA_3D.BIN', DA['atlas'], 'head_atlas', put(lambda b: stub_da_atlas(len(syl), b))))
        patches.append(('DA_3D.BIN', DA['strf'], 'head', put(lambda b: stub_da_spr(sda, b, kx, ks))))
        for f, bs in BUF8.items():
            sb = new_st()
            btr = put(lambda b: tramp(bs['fn'], b))
            patches.append((f, bs['fn'], 'head', put(lambda b: stub_buf8(bs, sb, b, kx, ks, kf8, btr))))
        for f, sp in SPR8.items():
            s8 = new_st()
            patches.append((f, sp['strf'], 'head', put(lambda b: stub_spr8(sp, s8, b, kx, ks, sof, dsc))))
        if len(code) <= code_len: break
        code_len = len(code)
    assert ST0 + 48 * st_n[0] <= CODE0, '상태 칸 넘침'
    assert end <= FREE1, ('A.BIN 빈 구역 넘침', hex(end), '코드 %X 8x8 %X 16x16 %X 색인 %X 음절표 %X 판 %X 항목 %d 음절 %d' % (len(code), len(kf8b), len(k16b), 2 * len(kidx), 2 * len(ksyl), len(syl), len(entries), len(syl)))
    for f, at, kind, a in patches:
        d = out[f]; o = at - L
        if kind == 'head':
            assert d[o:o + 12] == HEAD12, (f, hex(at)); d[o:o + 12] = JMP12 + struct.pack('>I', a)
        elif kind == 'head_atlas':
            assert d[o:o + 12] == bytes.fromhex('2f862f962fa64f22e800da0d'); d[o:o + 12] = JMP12 + struct.pack('>I', a)
        elif kind == 'fontc':
            assert struct.unpack_from('>I', d, o + 0x108)[0] == FONT8_RAM and d[o + 0x44:o + 0x48] == bytes.fromhex('6923391c'), (f, hex(at))
            struct.pack_into('>I', d, o + 0x108, a); d[o + 0x44:o + 0x48] = bytes.fromhex('410b0009')
        elif kind == 'fonte':
            assert struct.unpack_from('>I', d, o + 0xC0)[0] == FONT8_RAM and d[o + 0x1C:o + 0x20] == bytes.fromhex('344c384c'), (f, hex(at))
            struct.pack_into('>I', d, o + 0xC0, a); d[o + 0x1C:o + 0x20] = bytes.fromhex('480b0009')

    def w(addr, blob): A[addr - A_LOAD:addr - A_LOAD + len(blob)] = blob
    w(CODE0, bytes(code)); w(kf8, kf8b); w(k16, k16b)
    w(kx, struct.pack('>%dH' % len(kidx), *kidx)); w(ks, struct.pack('>%dH' % len(ksyl), *ksyl))
    w(sof, bytes([0xFF]) * len(syl))                                                  # 음절 → 캐시 칸(0xFF = 없음)
    w(dsc, struct.pack('>8H', 8, 8, 3, 0, 0, 0, CVRAM // 8, 0))               # 그리기 설명표(폭 8·높이 8·모드 3·VRAM 0x73800)
    assert A[CRR - A_LOAD:CTAG + 2 * CSLOTS - A_LOAD] == bytes(CTAG + 2 * CSLOTS - CRR) and CSUM + 2 * CSLOTS <= FREE0
    return out, dict(num=num, syl=syl, sid={c: 0x100 + i for i, c in enumerate(syl)}, kf8=kf8, k16=k16, kidx=kx, ksyl=ks,
                     end=end, code=len(code), states=st_n[0], patches=patches)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    ent = [('DVLNAME.DAT', 105 * 8, 8, '바'), ('DVLNAME.DAT', 260 * 8, 8, '수수께끼의 남자'), ('DA_3D.BIN', 0x451E2, 6, '요조')]
    km = {c: 0x200 + i for i, c in enumerate(sorted({c for e in ent for c in e[3] if c != ' '}))}
    out, info = build(ent, km)
    print('코드 %d B · 상태 %d · 끝 %X · 패치 %d' % (info['code'], info['states'], info['end'], len(info['patches'])))
    for p in info['patches']: print('  %-12s %08X %-10s → %08X' % p)
