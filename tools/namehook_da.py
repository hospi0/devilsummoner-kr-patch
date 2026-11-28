# -*- coding: utf-8 -*-
r"""1바이트 이름 한글 훅 — DA_3D(데빌 애널라이저·데빌 리스트) + 전체 조립 build2 (2026-11-28)
  DA_3D 글자 = VDP1 «미리 그린 글자판»:
    0x0602E7A4 가 FONT8 0~0xFF 를 렌더러 0x0602B0C8 로 텍스처 61번(VDP1 0x67650, 칸 32 B)에 그림
      → 함수를 통째로 바꿔 0x100+g(한글 g번)도 이어 그림. 행 R7 = −0x79E8 + 8g → VDP1 0x48EB0 + 32g
        (텍스처 표 0x06063E30 어디에도 없는 0 구역 0x48EA0~0x51360 = 1,061칸, 데빌 리스트·악마 화면 스테이트 모두 0).
    스프라이트 함수 0x0602E7EC 는 판 주소(워드 0xCECA) + 번호×4 를 16비트로 → 한글 g = 번호 0x30C3+g (0xCECA+4k ≡ 0x91D6).
    문자열 함수 0x0602E934(R4 문자열, R5 칸 수, R6, R7, 스택 1) 머리: 첫 바이트 0xC9 → 표 글자를 칸 수만큼 스프라이트(R6 = R7+8k).
    렌더러 0x0602B0C8 글꼴 주소: 번호 ≥ 0x100 → 한글 글꼴(A.BIN).
  python tools/namehook_da.py → COMBAT·DA_3D 흉내기 검산
"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sh2asm
import namehook as N
from namehook import A_LOAD, FREE0, FREE1, KCODE, KFONT, MARK, FONT8_RAM, ROOT, glyph_bytes, name_bytes

DA = dict(load=0x06020000, atlas=0x0602E7A4, strf=0x0602E934, sprite=0x0602E7EC, render=0x0602B0C8,
          desc=0x06063E30, flit=0x0602B188, fjsr=0x0602B0E4, vram_ko=0x48EB0, vram_end=0x51360)
DA_K0 = 0x30C3
HEAD12 = bytes.fromhex('2f862f962fa62fb62fc62fd6')
JMP12 = bytes.fromhex('d001402b00090009')


def stub_da_atlas(n_ko, base):
    return sh2asm.assemble('''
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
    ''' % dict(DESC=DA['desc'], OFF=0x800 + 0x79E8, REN=DA['render'], END=0x100 + n_ko), base)


def stub_da_str(ktab, base):
    return sh2asm.assemble('''
        mov.b @r4,r0
        extu.b r0,r0
        mov #%(MARK_S)d,r1
        extu.b r1,r1
        cmp/eq r1,r0
        bf orig
        mov.l @r15,r3
        sts.l pr,@-r15
        mov.l r8,@-r15
        mov.l r9,@-r15
        mov.l r10,@-r15
        mov.l r11,@-r15
        mov.l r12,@-r15
        mov.l r13,@-r15
        mov r5,r12
        mov r6,r9
        mov r7,r10
        mov r3,r11
        mov.b @(1,r4),r0
        extu.b r0,r0
        add #-1,r0
        mov r0,r1
        shll8 r1
        sub r0,r1
        mov.b @(2,r4),r0
        extu.b r0,r0
        add r0,r1
        add #-1,r1
        shll2 r1
        shll2 r1
        mov.l #%(KTAB)d,r13
        add r1,r13
        mov #0,r8
    lp:
        cmp/hs r12,r8
        bt done
        mov #0,r4
        mov #8,r1
        cmp/hs r1,r8
        bt draw
        mov r8,r0
        add r0,r0
        mov.w @(r0,r13),r4
        extu.w r4,r4
        mov.l #256,r1
        cmp/hs r1,r4
        bf draw
        mov.l #%(KADD)d,r1
        add r1,r4
    draw:
        mov r9,r5
        mov r10,r6
        mov r11,r7
        mov.l #%(SPR)d,r0
        jsr @r0
        nop
        add #8,r10
        exts.w r10,r10
        add #1,r8
        bra lp
        nop
    done:
        mov.l @r15+,r13
        mov.l @r15+,r12
        mov.l @r15+,r11
        mov.l @r15+,r10
        mov.l @r15+,r9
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
    ''' % dict(MARK_S=MARK - 256, KTAB=ktab, KADD=DA_K0 - 0x100, SPR=DA['sprite'], BACK=DA['strf'] + 12), base)


def stub_da_font(base):
    """0x0602B0E4 (add r4,r4 ; add r4,r8) → jsr @r8 ; nop, 리터럴 FONT8 → 이 토막. 입력 R4 = 번호×4, 출력 R8"""
    return sh2asm.assemble('''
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
    ''' % dict(F8=FONT8_RAM, KF=KFONT - 0x800), base)


def disc_file(name):
    return bytearray(open(os.path.join(ROOT, 'work', 'disc1', name), 'rb').read())


def build2(entries):
    """entries = [(파일, 위치, 칸 수, 한글)] → ({파일: 바뀐 바이트}, 정보). 훅: COMBAT(글자 상태 훅) + DA_3D(글자판·문자열)"""
    out = {n: disc_file(n) for n in ('A.BIN', 'COMBAT.BIN', 'DA_3D.BIN')}
    A, C, X = out['A.BIN'], out['COMBAT.BIN'], out['DA_3D.BIN']
    assert A[FREE0 - A_LOAD:FREE1 - A_LOAD] == bytes(FREE1 - FREE0), 'A.BIN 빈 구역이 0 이 아님'
    syl = sorted({c for e in entries for c in e[3] if c != ' '})
    gid = {c: i for i, c in enumerate(syl)}
    assert len(syl) <= (DA['vram_end'] - DA['vram_ko']) // 32, 'DA_3D 한글 판 넘침'
    font = b''.join(glyph_bytes(c) for c in syl)
    ktab_at = (KFONT + len(font) + 15) & ~15
    tab = bytearray()
    for n, (f, off, cap, t) in enumerate(entries):
        assert len(t) <= min(cap, 8), (f, off, t)
        tab += struct.pack('>8H', *([0 if c == ' ' else 0x100 + gid[c] for c in t] + [0] * (8 - len(t))))
        b = out.setdefault(f, disc_file(f)); nb = name_bytes(n, t)[:cap]
        b[off:off + cap] = nb
    assert ktab_at + len(tab) <= FREE1, '빈 구역 넘침'
    code = bytearray()

    def put(fn):
        a0 = KCODE + len(code); blob = fn(a0); code.extend(blob); code.extend(b'\0' * ((-len(code)) % 4)); return a0
    m = dict(N.MODS['COMBAT.BIN'], ktab=ktab_at); L = m['load']
    sc_at = put(lambda a: N.stub_chr(m, a)); sf_at = put(lambda a: N.stub_font(m, a))
    o = m['chr'] - L; assert C[o:o + 12] == HEAD12; C[o:o + 12] = JMP12 + struct.pack('>I', sc_at)
    o = m['flit'] - L; assert struct.unpack_from('>I', C, o)[0] == FONT8_RAM; struct.pack_into('>I', C, o, sf_at)
    o = m['fjsr'] - L; assert C[o:o + 4] == bytes.fromhex('6923391c'); C[o:o + 4] = bytes.fromhex('410b0009')
    L = DA['load']
    a_at = put(lambda a: stub_da_atlas(len(syl), a)); s_at = put(lambda a: stub_da_str(ktab_at, a)); f_at = put(stub_da_font)
    o = DA['atlas'] - L; assert X[o:o + 12] == bytes.fromhex('2f862f962fa64f22e800da0d'); X[o:o + 12] = JMP12 + struct.pack('>I', a_at)
    o = DA['strf'] - L; assert X[o:o + 12] == HEAD12; X[o:o + 12] = JMP12 + struct.pack('>I', s_at)
    o = DA['flit'] - L; assert struct.unpack_from('>I', X, o)[0] == FONT8_RAM; struct.pack_into('>I', X, o, f_at)
    o = DA['fjsr'] - L; assert X[o:o + 4] == bytes.fromhex('344c384c'); X[o:o + 4] = bytes.fromhex('480b0009')
    assert KCODE + len(code) <= KFONT, '코드가 글꼴 자리 침범'
    a = KCODE - A_LOAD; A[a:a + len(code)] = code
    a = KFONT - A_LOAD; A[a:a + len(font)] = font
    a = ktab_at - A_LOAD; A[a:a + len(tab)] = tab
    return out, dict(syl=len(syl), gid=gid, ktab=ktab_at, code=len(code), end=ktab_at + len(tab))


def test_da3d(entries, state='dlist'):
    """(1) 글자판: 원본 0~0xFF 칸 그대로 + 한글 칸 밖 안 건드림 + 한글 g 칸 = 원본 렌더러에 그 한글을 0x10 칸으로 넣어 그린 것
       (2) 문자열: 훅의 스프라이트 호출 = 원본 문자열 함수(0 바이트 문자열)의 호출과 인자·좌표 같고 번호만 0x30C3+g"""
    import sh2sim as S
    out, info = build2(entries)
    d = os.path.join(ROOT, 'work', 'mem', state)
    H0 = open(os.path.join(d, 'WorkRAMH.bin'), 'rb').read(); L0 = open(os.path.join(d, 'WorkRAML.bin'), 'rb').read()
    V1 = open(os.path.join(d, 'VDP1_VRAM.bin'), 'rb').read()
    X0 = disc_file('DA_3D.BIN'); STOP = 0x06001000; ok = True

    def mk(hooked, f8=None):
        m = S.Mem(); hw = m.add(0x06000000, 0x100000, H0); lw = m.add(0x00200000, 0x100000, L0)
        v1 = m.add(0x25C00000, 0x80000, V1); m.add(0x25D00000, 0x100000); m.add(0x25E00000, 0x100000)
        if hooked:                                        # 바뀐 바이트만 얹음(파일 통째로 덮으면 실행 중 채워진 표가 지워짐)
            X = out['DA_3D.BIN']
            for i in range(len(X)):
                if X[i] != X0[i]: hw[0x20000 + i] = X[i]
        if hooked: hw[A_LOAD - 0x06000000:A_LOAD - 0x06000000 + len(out['A.BIN'])] = out['A.BIN']
        if f8: lw[0x19150:0x19950] = f8
        return m, hw, lw, v1
    sgn = lambda r, mem: r.__setitem__(4, 0xFFFFFFFF if r[4] & 0x80000000 else 0)
    calls = {0x060612CC: sgn}
    m, hw, lw, v1 = mk(False); S.run(m, DA['atlas'], [0] * 15 + [0x060FE000], stop=STOP, calls=calls); orig = bytes(v1)
    m, hw, lw, v1 = mk(True); r, n = S.run(m, DA['atlas'], [0] * 15 + [0x060FE000], stop=STOP, calls=calls); hk = bytes(v1)
    same_kana = orig[0x67650:0x69650] == hk[0x67650:0x69650]
    lo, hi = DA['vram_ko'], DA['vram_ko'] + 32 * info['syl']
    outside = [i for i in range(len(hk)) if hk[i] != orig[i] and not lo <= i < hi + 4]   # +4 = 마지막 칸 그림자 번짐(원본 글자판도 다음 칸 첫 줄로 번짐)
    print('  밖 바뀐 곳', [hex(i) for i in outside[:8]])
    print('글자판 원본 칸 같음=%s · 한글 칸 밖 바뀐 바이트 %d (명령 %d)' % (same_kana, len(outside), n))
    ok &= same_kana and not outside
    for c, g in sorted(info['gid'].items(), key=lambda x: x[1]):
        f8 = bytearray(L0[0x19150:0x19950]); f8[0x80:0x88] = glyph_bytes(c)
        m, hw, lw, v1 = mk(False, bytes(f8))
        hw[0xFDFF8:0xFE000] = struct.pack('>II', 61, DA['desc']); v1[0x67650 + 0x200:0x67650 + 0x220] = bytes(32)
        regs = [0] * 16; regs[4] = 0x10; regs[5] = 2; regs[7] = 0x80; regs[15] = 0x060FDFF8
        S.run(m, DA['render'], regs, stop=STOP, calls=calls)
        want = bytes(v1[0x67650 + 0x200:0x67650 + 0x220]); got = hk[lo + 32 * g:lo + 32 * g + 32]
        if g: want, got = want[4:], got[4:]                    # 첫 줄 = 앞 칸 그림자 번짐
        print('  한글 칸 %d %s 같음=%s 잉크=%s' % (g, c, want == got, got != bytes(32)));
        if want != got: print('    want', want.hex(), '| got', got.hex())
    for f, off, cap, t in entries:
        res = []
        for hooked in (False, True):
            rec = []

            def spr(r, mem, rec=rec): rec.append((r[4] & 0xFFFF, r[5], r[6], r[7]))
            m, hw, lw, v1 = mk(hooked)
            hw[0xF0000:0xF0000 + cap] = out[f][off:off + cap] if hooked else bytes(cap)
            hw[0xFDFFC:0xFE000] = struct.pack('>I', 0x1234)
            regs = [0] * 16; regs[4] = 0x060F0000; regs[5] = cap; regs[6] = 0x55; regs[7] = 0xFFA0; regs[15] = 0x060FDFFC
            S.run(m, DA['strf'], regs, stop=STOP, calls={**calls, DA['sprite']: spr})
            res.append(rec)
        want = [((0 if k >= len(t) or t[k] == ' ' else DA_K0 + info['gid'][t[k]]),) + x[1:] for k, x in enumerate(res[0])]
        same = res[1] == want and len(want) == cap
        if not same: print('   원본', res[0], '| 훅', res[1])
        print('문자열 %s@%X «%s» 스프라이트 %d개 맞음=%s' % (f, off, t, len(res[1]), same)); ok &= same
    print('DA_3D 검산', '통과' if ok else '실패')
    return ok


ENTRIES_POC = [('DVLNAME.DAT', 105 * 8, 8, '바'), ('DA_3D.BIN', 0x451E2, 6, '요조')]

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    test_da3d(ENTRIES_POC)
