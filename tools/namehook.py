# -*- coding: utf-8 -*-
r"""1바이트 이름(악마·아이템·마법) 한글 훅 (2026-11-28, 하스피 (B)안 «ㄱㄱ»)
  이름 8B 칸 = [0xC9 표식][hi][lo][0xC9 채움 … 음절 수만큼][0 …]   표 번호 n = (hi−1)×255 + (lo−1) (0 바이트 안 생기게)
    · 0xC9(＜) = 이름 표 3개·이름 입력판 어디에도 없는 칸. 채움 바이트 수 = 음절 수(길이 재는 코드 대비), 최소 3.
  글자 함수(모듈마다 사본 1개, 칸 번호 R6 = 0→7 차례로 불림) 상태 훅:
    칸 0 이 0xC9 → 한글 모드(아무것도 안 그림) · 칸 1 = hi · 칸 2 = lo → 0~2칸 한꺼번에 · 칸 3~7 = 자기 칸.
    그릴 글자 = KTAB[n×8 + 칸] (u16, 0 = 빈칸 FONT8 0번, 0x100+g = 한글 8×8 글꼴 g번).
  그리기 함수: FONT8 주소 리터럴 → 분기 토막(번호 ≥ 0x100 이면 KFONT).
  코드·상태·글꼴·표 = A.BIN(상주, 0x06004000) 안 0 구역 0x06004BF0~0x0600B0E0(파일·스테이트 30장 모두 0, 참조 0) 중 0x06005000~0x0600B000.
  python tools/namehook.py         → 흉내기 검산(전투 결과 스테이트로 COMBAT 이름 그리기 원본/훅 비교)
"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import sh2asm, han8gdm

A_LOAD = 0x06004000
FREE0, FREE1 = 0x06005000, 0x0600B000
KST = 0x06005000            # 상태 16B: +0 모드 b · +1 hi b · +2 번호 w · +4 x · +8 y · +12 스택 인자
KCODE = 0x06005010          # 모듈 토막들
KFONT = 0x06005400          # 한글 8×8 1bpp, g번 = KFONT + g×8
MARK = 0xC9
FONT8_RAM = 0x00219150

# 모듈별 자리(적재 0x06020000 기준 RAM 주소)
MODS = {
    'COMBAT.BIN': dict(load=0x06020000, chr=0x06046BD0, glyph=0x06046FE8, flit=0x060470F0, fjsr=0x0604702C),
}


def enc_idx(n):
    return bytes([1 + n // 255, 1 + n % 255])


def name_bytes(n, text):
    k = len(text)
    assert k <= 8, text
    return (bytes([MARK]) + enc_idx(n) + bytes([MARK]) * max(0, k - 3)).ljust(8, b'\0')


def stub_chr(m, base):
    """글자 함수 머리를 바꿀 토막. 원래 머리 = mov.l r8..r13,@-r15 6개(12B)"""
    return sh2asm.assemble('''
        mov.l #%(KST)d,r1
        mov r6,r0
        tst r0,r0
        bf nz
        mov #%(MARK_S)d,r2
        extu.b r2,r2
        cmp/eq r2,r7
        bf off
        mov.l r4,@(4,r1)
        mov.l r5,@(8,r1)
        mov #1,r0
        mov.b r0,@r1
        rts
        nop
    off:
        mov #0,r0
        mov.b r0,@r1
        bra orig
        nop
    nz:
        mov.b @r1,r0
        tst r0,r0
        bt orig
        mov.l @(4,r1),r2
        cmp/eq r2,r4
        bf off
        mov.l @(8,r1),r2
        cmp/eq r2,r5
        bf off
        mov r6,r0
        cmp/eq #1,r0
        bf n1
        mov r7,r0
        mov.b r0,@(1,r1)
        rts
        nop
    n1:
        sts.l pr,@-r15
        mov.l r8,@-r15
        mov.l @(8,r15),r2
        mov.l r2,@(12,r1)
        cmp/eq #2,r0
        bf one
        mov.b @(1,r1),r0
        extu.b r0,r0
        add #-1,r0
        mov r0,r3
        shll8 r3
        sub r0,r3
        add r7,r3
        add #-1,r3
        mov r3,r0
        mov.w r0,@(2,r1)
        mov #0,r8
    lp:
        bsr dk
        mov r8,r6
        add #1,r8
        mov r8,r0
        cmp/eq #3,r0
        bf lp
        nop
        bra done
        nop
    one:
        mov r6,r8
        bsr dk
        nop
        mov r8,r0
        cmp/eq #7,r0
        bf done
        mov.l #%(KST)d,r1
        mov #0,r0
        mov.b r0,@r1
    done:
        mov.l @r15+,r8
        lds.l @r15+,pr
        rts
        nop
    dk:
        sts.l pr,@-r15
        mov.l #%(KST)d,r1
        mov.w @(2,r1),r0
        extu.w r0,r0
        shll2 r0
        shll2 r0
        add r6,r0
        add r6,r0
        mov.l #%(KTAB)d,r2
        add r2,r0
        mov.w @r0,r7
        extu.w r7,r7
        mov.l @(4,r1),r4
        mov.l @(8,r1),r5
        mov r5,r2
        add r2,r2
        add r2,r4
        mov.l @(12,r1),r0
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
    ''' % dict(KST=KST, MARK_S=MARK - 256, KTAB=m['ktab'], GLYPH=m['glyph'], BACK=m['chr'] + 12), base)


def stub_font(m, base):
    """그리기 함수 0x..702A: mov.l lit,r1 → (토막 주소) ; jsr @r1 ; nop.  입력 R7 번호·R2 = 번호×8, 출력 R9"""
    return sh2asm.assemble('''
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
    ''' % dict(F8=FONT8_RAM, KF=KFONT - 0x800), base)


def glyph_bytes(ch):
    g = han8gdm.glyph(ch)
    return bytes(sum(0x80 >> x for x in range(8) if g[y][x]) for y in range(8))


def build(names):
    """names = {DVLNAME 칸 번호(0부터): 한글} → (A.BIN 바뀐 것, COMBAT 바뀐 것, DVLNAME 바뀐 것, 정보)"""
    A = bytearray(open(os.path.join(ROOT, 'work', 'disc1', 'A.BIN'), 'rb').read())
    C = bytearray(open(os.path.join(ROOT, 'work', 'disc1', 'COMBAT.BIN'), 'rb').read())
    D = bytearray(open(os.path.join(ROOT, 'work', 'disc1', 'DVLNAME.DAT'), 'rb').read())
    assert A[FREE0 - A_LOAD:FREE1 - A_LOAD] == bytes(FREE1 - FREE0), 'A.BIN 빈 구역이 0 이 아님'
    syl = sorted({c for t in names.values() for c in t if c != ' '})
    gid = {c: i for i, c in enumerate(syl)}
    font = b''.join(glyph_bytes(c) for c in syl)
    ktab_at = (KFONT + len(font) + 15) & ~15
    tab = bytearray()
    for n, (slot, t) in enumerate(sorted(names.items())):
        cells = [0 if c == ' ' else 0x100 + gid[c] for c in t] + [0] * (8 - len(t))
        tab += struct.pack('>8H', *cells)
        o = slot * 8; D[o:o + 8] = name_bytes(n, t)
    assert ktab_at + len(tab) <= FREE1, '빈 구역 넘침'
    code = b''; at = KCODE
    for name, m in MODS.items():
        m = dict(m, ktab=ktab_at)
        sc_at = at; sc = stub_chr(m, at); at = (at + len(sc) + 3) & ~3; code += sc.ljust(at - sc_at, b'\0')
        sf_at = at; sf = stub_font(m, at); at = (at + len(sf) + 3) & ~3; code += sf.ljust(at - sf_at, b'\0')
        L = m['load']
        o = m['chr'] - L                                     # 머리: mov.l @(1,pc),r0 ; jmp @r0 ; nop ; nop ; .long 토막
        assert C[o:o + 12] == bytes.fromhex('2f862f962fa62fb62fc62fd6'), name
        C[o:o + 12] = bytes.fromhex('d001402b00090009') + struct.pack('>I', sc_at)
        o = m['flit'] - L; assert struct.unpack_from('>I', C, o)[0] == FONT8_RAM
        struct.pack_into('>I', C, o, sf_at)
        o = m['fjsr'] - L; assert C[o:o + 4] == bytes.fromhex('6923391c')
        C[o:o + 4] = bytes.fromhex('410b0009')
    assert KCODE + len(code) <= KFONT, '코드가 글꼴 자리 침범'
    a = KCODE - A_LOAD; A[a:a + len(code)] = code
    a = KFONT - A_LOAD; A[a:a + len(font)] = font
    a = ktab_at - A_LOAD; A[a:a + len(tab)] = tab
    return A, C, D, dict(syl=len(syl), ktab=ktab_at, code=len(code), end=ktab_at + len(tab))


def test(names, state='all21'):
    """전투 결과 스테이트 RAM 으로: 원본(가짜 FONT8 에 한글 그림을 넣고 이름 바이트 = 그 칸) vs 훅 → 그린 메모리 같아야"""
    import sh2sim as S
    A, C, D, info = build(names)
    mem_dir = os.path.join(ROOT, 'work', 'mem', state)
    H0 = open(os.path.join(mem_dir, 'WorkRAMH.bin'), 'rb').read(); L0 = open(os.path.join(mem_dir, 'WorkRAML.bin'), 'rb').read()
    V0 = open(os.path.join(mem_dir, 'VDP2_VRAM.bin'), 'rb').read()
    C0 = open(os.path.join(ROOT, 'work', 'disc1', 'COMBAT.BIN'), 'rb').read()
    STOP = 0x06001000; ok = True
    for slot, t in sorted(names.items()):
        res = []
        for hooked in (False, True):
            m = S.Mem(); hw = m.add(0x06000000, 0x100000, H0); lw = m.add(0x00200000, 0x100000, L0)
            vr = m.add(0x25E00000, 0x80000, V0); m.add(0x25F00000, 0x100000); m.add(0x25D00000, 0x100000)
            if hooked:
                hw[A_LOAD - 0x06000000:A_LOAD - 0x06000000 + len(A)] = A
                hw[0x20000:0x20000 + len(C)] = C
                nb = bytes(D[slot * 8:slot * 8 + 8])
            else:
                hw[0x20000:0x20000 + len(C0)] = C0
                f8 = bytearray(lw[0x19150:0x19950])
                nb = bytearray(8)
                for k, c in enumerate(t):
                    if c != ' ': f8[(0x10 + k) * 8:(0x11 + k) * 8] = glyph_bytes(c); nb[k] = 0x10 + k
                lw[0x19150:0x19950] = f8
            hw[0xF0000:0xF0008] = nb
            F = 0x060FE000; hw[F - 0x06000000:F - 0x06000000 + 4] = struct.pack('>I', 0)
            regs = [0] * 16; regs[4] = 0x060F0000; regs[5] = 0x25E60000 + 0x100 * 40 + 16; regs[6] = 2; regs[15] = F
            sgn = lambda r, mem: r.__setitem__(4, 0xFFFFFFFF if r[4] & 0x80000000 else 0)   # 0x060612CC rotcl r4 ; rts ; subc r4,r4
            r, n = S.run(m, 0x0604CD80, regs, stop=STOP, calls={0x060612CC: sgn})
            res.append((bytes(vr), bytes(hw[0x60000:0xFFFFF]), bytes(lw), n))
        same = res[0][0] == res[1][0]
        changed = sum(a != b for a, b in zip(V0, res[1][0]))
        print('칸 %3d %-10s VRAM 같음=%s 바뀐 바이트 %d (명령 %d/%d)' % (slot, t, same, changed, res[0][3], res[1][3]))
        ok &= same and changed > 0
    # 새는지: 한글 이름 다음에 (가) 다른 자리 5번 칸 'A' 한 글자 (나) 원래 가나 이름 «ううくく» — 원본과 같아야
    for what in ('single', 'kana'):
        res = []
        for hooked in (False, True):
            m = S.Mem(); hw = m.add(0x06000000, 0x100000, H0); lw = m.add(0x00200000, 0x100000, L0)
            vr = m.add(0x25E00000, 0x80000, V0); m.add(0x25F00000, 0x100000); m.add(0x25D00000, 0x100000)
            if hooked:
                hw[A_LOAD - 0x06000000:A_LOAD - 0x06000000 + len(A)] = A; hw[0x20000:0x20000 + len(C)] = C
            else:
                hw[0x20000:0x20000 + len(C0)] = C0
            sgn = lambda r, mem: r.__setitem__(4, 0xFFFFFFFF if r[4] & 0x80000000 else 0)
            F = 0x060FE000; X = 0x25E60000 + 0x100 * 40 + 16
            if hooked:                                         # 먼저 한글 이름을 그려 상태를 남김(앞 7칸만 = 길이 7 루프 흉내)
                slot = sorted(names)[-1]; hw[0xF0000:0xF0008] = bytes(D[slot * 8:slot * 8 + 8])
                for k in range(7):
                    regs = [0] * 16; regs[4] = X; regs[5] = 0x200; regs[6] = k; regs[7] = hw[0xF0000 + k]; regs[15] = F
                    S.run(m, 0x06046BD0, regs, stop=STOP, calls={0x060612CC: sgn})
            if what == 'single':
                regs = [0] * 16; regs[4] = X + 0x100 * 20; regs[5] = 0x200; regs[6] = 5; regs[7] = 0x0B; regs[15] = F
                S.run(m, 0x06046BD0, regs, stop=STOP, calls={0x060612CC: sgn})
            else:
                hw[0xF0000:0xF0008] = bytes.fromhex('4141464600000000')
                regs = [0] * 16; regs[4] = 0x060F0000; regs[5] = X + 0x100 * 20; regs[6] = 2; regs[15] = F
                S.run(m, 0x0604CD80, regs, stop=STOP, calls={0x060612CC: sgn})
            res.append(bytes(vr[0x60000 + 0x100 * 60:0x60000 + 0x100 * 80]))
        same = res[0] == res[1]; drawn = res[0] != V0[0x60000 + 0x100 * 60:0x60000 + 0x100 * 80]
        print('새는지 %-6s 원본과 같음=%s 그림 있음=%s' % (what, same, drawn)); ok &= same and drawn
    print('정보', {k: hex(v) if k != 'syl' else v for k, v in info.items()})
    print('검산', '통과' if ok else '실패')
    return ok


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    test({260: '수수께끼의 남자', 0: '픽시', 1: '아크엔젤'})
