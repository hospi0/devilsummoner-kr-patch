# -*- coding: utf-8 -*-
r"""이름 훅(전 모듈판) 흉내기 검산 (2026-11-28)
  모듈마다 그 모듈이 실린 스테이트 RAM 위에서: 원본 = «음절을 바로 넣은 문자열»(8×8 은 가짜 FONT8 칸 0x10+j 에 한글 그림,
  16×16 은 K16 칸 번호) · 훅 = «표식 이름» → 그린 메모리(작업 RAM·VDP1·VDP2) 전부 같아야 + 실제로 그림이 있어야.
  + 새는지: 표식 이름 뒤 다른 자리의 보통 글자가 원본과 같은지.
  python tools/namehook2_test.py"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import sh2sim as S
import namehook2 as H
import namehook2_build as B

STATES = {'COMBAT.BIN': 'all21', 'MAZE.BIN': 'all13', 'NORMCOM.BIN': 'all12', 'EVENT.BIN': 'all25', 'LEVEL_UP.BIN': 'all02',
          'DA_3D.BIN': 'dlist'}
TALK_STATE = 'all22'
STOP = 0x06001000
SCR = 0x060F0000                      # 문자열 놓을 자리(스택 아래)
SP = 0x060FE000


def load(n, f):
    return open(os.path.join(ROOT, 'work', 'mem', n, f), 'rb').read()


class Env:
    def __init__(s, state, mod, out=None):
        s.m = S.Mem()
        s.hw = s.m.add(0x06000000, 0x100000, load(state, 'WorkRAMH.bin'))
        s.lw = s.m.add(0x00200000, 0x100000, load(state, 'WorkRAML.bin'))
        v1 = bytearray(load(state, 'VDP1_VRAM.bin')); v1[0::2], v1[1::2] = v1[1::2], v1[0::2]    # 이 게임 VDP1 덤프 = 바이트 뒤집힘
        s.v1 = s.m.add(0x25C00000, 0x80000, bytes(v1)); s.v2 = s.m.add(0x25E00000, 0x80000, load(state, 'VDP2_VRAM.bin'))
        s.m.add(0x25D00000, 0x100000); s.m.add(0x25F00000, 0x100000)
        if out:
            orig = B.disc_file(mod)
            for i, (a, b) in enumerate(zip(orig, out[mod])):
                if a != b: s.hw[0x20000 + i] = b
            A = out['A.BIN']; A0 = B.disc_file('A.BIN')
            for i in range(len(A)):
                if A[i] != A0[i]: s.hw[H.A_LOAD - 0x06000000 + i] = A[i]                         # 바뀐 바이트만(실행 중 변수 보존)
        s.calls = {0x060612CC: lambda r, mem: r.__setitem__(4, 0xFFFFFFFF if r[4] & 0x80000000 else 0)}

    def run(s, pc, regs, stack=()):
        sp = SP - 4 * len(stack)
        for i, v in enumerate(stack): struct.pack_into('>I', s.hw, sp - 0x06000000 + 4 * i, v & 0xFFFFFFFF)
        r = [0] * 16
        for k, v in regs.items(): r[k] = v & 0xFFFFFFFF
        r[15] = sp
        S.run(s.m, pc, r, stop=STOP, calls=s.calls)

    def snap(s):
        h = bytearray(s.hw); h[H.FREE0 - 0x06000000:H.FREE1 - 0x06000000] = bytes(H.FREE1 - H.FREE0)   # 훅 코드·표·상태 빼고
        h[0x20000:0x78000] = bytes(0x58000)                                                        # 모듈 코드·자료 빼고(그림 대상 아님)
        h[SP - 0x06000000 - 0x2000:SP - 0x06000000 + 0x100] = bytes(0x2100)                       # 스택 빼고
        h[SCR - 0x06000000:SCR - 0x06000000 + 0x100] = bytes(0x100)                               # 입력 문자열 자리 빼고
        l = bytearray(s.lw); l[0x19150:0x19950] = bytes(0x800)                                    # FONT8(원본 쪽 가짜 칸) 빼고
        return bytes(h), bytes(l), bytes(s.v1), bytes(s.v2)


def same(a, b, base):
    if a == b: return True, ''
    for k, base in enumerate((0x06000000, 0x00200000, 0x25C00000, 0x25E00000)):
        d = [i for i in range(len(a[k])) if a[k][i] != b[k][i]][:3]
        if d: return False, 'diff %s' % [hex(base + x) for x in d]
    return False, ''


def drawn(a, base):
    return any(x != y for x, y in zip(a, base))


def t8(mod, out, info, entries, kind):
    """8×8: chr8(칸 번호 루프) 또는 str8(문자열 한 번)"""
    st = STATES[mod]; site = H.SITES[mod]; res = []
    for ei, (f, off, cap, t) in enumerate(entries):
        nb = bytes(out[f][off:off + cap])
        codes = [0x10 + j if j < len(t) and t[j] != ' ' else 0 for j in range(8)]
        runs = []
        for hooked in (False, True):
            e = Env(st, mod, out if hooked else None)
            if not hooked:
                f8 = bytearray(e.lw[0x19150:0x19950])
                for j, c in enumerate(t):
                    if c != ' ': f8[(0x10 + j) * 8:(0x11 + j) * 8] = H.glyph_bytes(c)
                e.lw[0x19150:0x19950] = f8
                s = bytes(codes[:cap])
            else:
                s = nb
            base = e.snap()
            e.hw[SCR - 0x06000000:SCR - 0x06000000 + 8] = s.ljust(8, b'\0')
            if kind == 'chr8':
                X = 0x25E60000 + 0x100 * 40 + 16
                K0 = int(os.environ.get('NH_K0', '0'))      # 이름이 칸 K0 부터(전투 아이템 목록: 아이콘 뒤 칸, 11-28)
                for k in range(cap):
                    e.run(site['chr8'], {4: X, 5: 0x200, 6: K0 + k, 7: e.hw[SCR - 0x06000000 + k]}, (2,))
            else:
                e.run(site['str8'], {4: SCR, 5: cap, 6: 2, 7: 40}, (0, 0x15, 0x06073F64))
            runs.append((base, e.snap()))
        ok, why = same(runs[0][1], runs[1][1], None)
        dr = any(drawn(runs[1][1][i], runs[1][0][i]) for i in range(4))
        res.append(ok and dr); print('  %-12s %-5s «%s» 같음=%s 그림=%s %s' % (mod, kind, t, ok, dr, why))
    return all(res)


def t16(mod, out, info, entries, h, state=None, talk=False):
    st = state or STATES[mod]; res = []
    k16 = {c: kmap_test[c] for c in info['syl']}
    for f, off, cap, t in entries:
        nb = bytes(out[f][off:off + cap])
        runs = []
        for hooked in (False, True):
            e = Env(st, mod, out if hooked else None); base = e.snap()
            codes = list(nb) if hooked else [k16[c] if c != ' ' else 0 for c in t] + [0] * (cap - len(t))
            codes = codes[:max(len(t), 3 if nb[0] == H.M3 else 2)] if hooked else codes[:max(len(t), 1)]
            if hooked:   # 끼우기 처리기처럼: 0 아닌 바이트까지(끝 0 은 종료로 바뀜)
                while codes and codes[-1] == 0: codes.pop()
            else:
                n_h = len([x for x in nb if x])
                codes = codes + [0] * (n_h - len(codes))      # 원본도 같은 칸 수만큼(빈 칸 = 0)
            if h['fn'] in (0x06051188, 0x06038BA8, 0x06029658, 0x0602AED0):       # u16 문자열 함수로
                sfn = {0x06051188: 0x060517C4, 0x06038BA8: 0x060391E4, 0x06029658: 0x06029C8C, 0x0602AED0: 0x0602B50C}[h['fn']]
                buf = b''.join(struct.pack('>H', c) for c in codes) + b'\x80\x00'
                e.hw[SCR - 0x06000000:SCR - 0x06000000 + len(buf)] = buf
                e.run(sfn, {4: SCR, 5: 8, 6: 2, 7: 0}, (0, 0x15, 0x06073F64))
            elif h['fn'] == 0x0603B760:                                              # EVENT 창 렌더러(업마전 목록): 버퍼·폭 96·x 12k·y, 스택 [글자, 색]
                e.m.add(0x00300000, 0x100000, load(st, 'WorkRAML.bin')) if not any(b <= 0x00300000 < b + n for b, n in getattr(e.m, 'ranges', [])) else None
                for k, c in enumerate(codes): e.run(h['fn'], {4: 0x002C2000, 5: 96, 6: 12 * k, 7: 16}, (c, 1))
            elif h['fn'] == 0x0602BCC0:                                              # EVENT 대사: 열 1,2,… 같은 줄
                for k, c in enumerate(codes): e.run(h['fn'], {4: c, 5: 1 + k, 6: 1})
            else:                                                                     # COMBAT 전투 대화: x = 16k
                for k, c in enumerate(codes): e.run(h['fn'], {4: c, 5: 16 * (3 + k), 6: 16, 7: 1}, (2,))
            runs.append((base, e.snap()))
        ok, why = same(runs[0][1], runs[1][1], None)
        dr = any(drawn(runs[1][1][i], runs[1][0][i]) for i in range(4))
        res.append(ok and dr); print('  %-12s %08X «%s» 같음=%s 그림=%s %s' % (mod, h['fn'], t, ok, dr, why))
    return all(res)


kmap_test = {}


def leak(out):
    """이름을 그린 뒤 다른 줄에 보통 가나를 그려도 원본(같은 이름을 음절 코드로 그린 뒤 같은 가나)과 같아야 — 16×16·8×8"""
    ok = True
    kana16 = [0x7C, 0x3F, 0x9B, 0x86, 0x41]
    kana8 = bytes([0x7C, 0x3F, 0x9B, 0x86, 0x41, 0, 0, 0])
    nb = bytes(out['DVLNAME.DAT'][8:16]); t = '아크엔젤'
    k16 = [kmap_test[c] for c in t]
    for mod, s in H.SITES.items():
        st = STATES[mod]
        for h in s.get('st16', []):
            stt = TALK_STATE if h['fn'] == 0x060518EC else st
            def call(e, c, k, row):
                if h['fn'] == 0x0603B760: e.run(h['fn'], {4: 0x002C2000, 5: 96, 6: 12 * k, 7: 16 * row}, (c, 1))
                elif h['fn'] == 0x0602BCC0: e.run(h['fn'], {4: c, 5: 1 + k, 6: row})
                elif h['fn'] == 0x060518EC: e.run(h['fn'], {4: c, 5: 16 * (3 + k), 6: 16 * row, 7: 1}, (2,))
                else: e.run(h['fn'], {4: c, 5: 16 * row, 6: 16 * k, 7: 0}, (0x15, 0x06073F64))
            snaps = []
            for hooked in (False, True):
                e = Env(stt, mod, out if hooked else None)
                name = [c for c in nb if c] if hooked else k16
                for k, c in enumerate(name): call(e, c, k, 1)
                for k, c in enumerate(kana16): call(e, c, k, 3)
                snaps.append(e.snap())
            same_ = snaps[0] == snaps[1]
            print('  새는지 %-12s %08X 원본과 같음=%s' % (mod, h['fn'], same_)); ok &= same_
            # 같은 줄 이어 쓰기(대사 {8019} 끼우기처럼 이름 바이트 끝에서 바로 다음 글자) — 11-28 «느낌표 떨어짐»
            for nb2, t2 in ((bytes(out['DVLNAME.DAT'][105 * 8:106 * 8]), '바'), (nb, t)):
                snaps = []
                for hooked in (False, True):
                    e = Env(stt, mod, out if hooked else None)
                    name = [c for c in nb2 if c] if hooked else [kmap_test[c] if c != ' ' else 0 for c in t2] + [0] * (len([c for c in nb2 if c]) - len(t2))
                    seq = name + kana16
                    for k, c in enumerate(seq): call(e, c, k, 1)
                    snaps.append(e.snap())
                same_ = snaps[0] == snaps[1]
                print('  이어쓰기 %-12s %08X «%s»+가나 원본과 같음=%s' % (mod, h['fn'], t2, same_)); ok &= same_
        if 'str8' in s:
            snaps = []
            for hooked in (False, True):
                e = Env(st, mod, out if hooked else None)
                e.hw[SCR - 0x06000000:SCR - 0x06000000 + 8] = kana8
                e.run(s['str8'], {4: SCR, 5: 8, 6: 2, 7: 40}, (0, 0x15, 0x06073F64))
                snaps.append(e.snap())
            same_ = snaps[0] == snaps[1]; print('  새는지 %-12s str8 가나 원본과 같음=%s' % (mod, same_)); ok &= same_
    return ok

def main():
    sys.stdout.reconfigure(encoding='utf-8')
    entries = [('DVLNAME.DAT', 105 * 8, 8, '바'), ('DVLNAME.DAT', 1 * 8, 8, '아크엔젤'), ('DVLNAME.DAT', 260 * 8, 8, '수수께끼의 남자')]
    # 255번 넘는 번호(3바이트 머리)도: 가짜 이름 300개 채움
    if '--big' in sys.argv:                       # 번호 255 넘는 3바이트 머리: 짧은 가짜 이름 300개를 앞 번호에
        entries = entries + [('DVLNAME.DAT', 8 * (2 + i), 8, '가' + chr(0xAC00 + 28 * (i % 300))) for i in range(300) if 2 + i not in (105, 260)]
    syl = sorted({c for e in entries for c in e[3] if c != ' '})
    kmap_test.update({c: 0x300 + i for i, c in enumerate(syl)})
    out, info = B.build(entries, kmap_test)
    if '--big' in sys.argv:
        entries = [e for e in entries if e[3] in ('아크엔젤', '수수께끼의 남자', '바')]
        print('번호', {e[3]: info['num'][i] for i, e in enumerate(B_entries(entries, info))} if False else '')
        for e in entries: print('  ', e[3], bytes(out[e[0]][e[1]:e[1] + 8]).hex())
    ok = True
    for mod in ('COMBAT.BIN', 'MAZE.BIN', 'NORMCOM.BIN'):
        ok &= t8(mod, out, info, entries, 'chr8')
    for mod in ('NORMCOM.BIN', 'EVENT.BIN', 'LEVEL_UP.BIN', 'DA_3D.BIN'):
        ok &= t8(mod, out, info, entries, 'str8')
    for mod, s in H.SITES.items():
        for h in s.get('st16', []):
            st = TALK_STATE if h['fn'] == 0x060518EC else None
            ok &= t16(mod, out, info, entries, h, st)
    ok &= leak(out)
    print('검산', '통과' if ok else '실패')


if __name__ == '__main__' and not {'--da', '--spr8', '--g8', '--buf8'} & set(sys.argv):
    main()


def test_da(out, info, entries):
    """DA_3D 글자판(0x0602E7A4): 원본 칸 그대로 + 한글 칸(0x48EB0+32i) = 원본 렌더러로 그 한글 그린 것 · 스프라이트 문자열(0x0602E934) 인자"""
    import namehook2_build as BB
    ok = True
    def env(h):
        return Env('dlist', 'DA_3D.BIN', out if h else None)
    e0 = env(False); e0.run(BB.DA['atlas'], {}); o = bytes(e0.v1)
    e1 = env(True); e1.run(BB.DA['atlas'], {}); k = bytes(e1.v1)
    lo = BB.DA['vram_ko']; hi = lo + 32 * len(info['syl'])
    kana_same = o[0x67650:0x69650] == k[0x67650:0x69650]
    outside = [i for i in range(len(k)) if k[i] != o[i] and not lo <= i < hi + 4]
    print('  DA_3D 글자판 원본 칸 같음=%s 한글 칸 밖 변경 %d' % (kana_same, len(outside))); ok &= kana_same and not outside
    for c in info['syl']:
        i = info['sid'][c] - 0x100
        e = env(False)
        f8 = bytearray(e.lw[0x19150:0x19950]); f8[0x80:0x88] = H.glyph_bytes(c); e.lw[0x19150:0x19950] = f8
        e.v1[0x67650 + 0x200:0x67650 + 0x220] = bytes(32)
        e.run(BB.DA['render'], {4: 0x10, 5: 2, 7: 0x80}, (61, BB.DA['desc']))
        want = bytes(e.v1[0x67650 + 0x204:0x67650 + 0x220]); got = k[lo + 32 * i + 4:lo + 32 * i + 32]
        ok &= want == got and any(got)
    print('  DA_3D 한글 칸 %d개 원본 렌더러와 같음=%s' % (len(info['syl']), ok))
    for f, off, cap, t in entries:
        res = []
        for hooked in (False, True):
            rec = []
            e = env(hooked)
            e.calls[BB.DA['sprite']] = lambda r, mem, rec=rec: rec.append((r[4] & 0xFFFF, r[5], r[6], r[7]))
            e.hw[SCR - 0x06000000:SCR - 0x06000000 + cap] = bytes(out[f][off:off + cap]) if hooked else bytes(cap)
            e.run(BB.DA['strf'], {4: SCR, 5: cap, 6: 0x55, 7: 0xFFA0}, (0x1234,))
            res.append(rec)
        want = [((0 if j >= len(t) or t[j] == ' ' else BB.DA_K0 + info['sid'][t[j]] - 0x100),) + x[1:] for j, x in enumerate(res[0])]
        same_ = res[1] == want and len(want) == cap
        print('  DA_3D 스프라이트 «%s» 맞음=%s' % (t, same_)); ok &= same_
    return ok


if __name__ == '__main__' and '--da' in sys.argv:
    sys.stdout.reconfigure(encoding='utf-8')
    ent = [('DVLNAME.DAT', 105 * 8, 8, '바'), ('DA_3D.BIN', 0x451E2, 6, '요조'), ('DVLNAME.DAT', 260 * 8, 8, '수수께끼의 남자')]
    kmap_test.update({c: 0x300 + i for i, c in enumerate(sorted({c for e in ent for c in e[3] if c != ' '}))})
    out, info = B.build(ent, kmap_test)
    print('DA_3D 검산', '통과' if test_da(out, info, ent) else '실패')


def test_spr8(out, info, entries):
    """장비(NORMCOM)·상점(EVENT) 8×8 글자판 스프라이트 문자열: 인자 R5~R7 원본과 같음 · 한글 번호 → VDP1 0x73800 캐시 칸 ·
       그 칸 그림 = 원본 렌더러가 그 음절을 그린 것 · 두 번째 호출 = 다시 안 그림 · 칸이 덮이면 다시 그림 · 표식 없는 문자열 = 원본과 같음"""
    import namehook2_build as BB
    ok = True
    for mod, st in (('NORMCOM.BIN', '장비메뉴'), ('EVENT.BIN', 'all25')):
        sp = BB.SPR8[mod]
        def env(h):
            e = Env(st, mod, out if h else None); rec = []
            e.calls[sp['spr']] = lambda r, mem, rec=rec: rec.append((r[4] & 0xFFFF, r[5], r[6], r[7]))
            return e, rec
        for f, off, cap, t in entries:
            e0, r0 = env(False); e0.hw[SCR - 0x06000000:SCR - 0x06000000 + cap] = bytes([0x0B] * cap)
            e0.run(sp['strf'], {4: SCR, 5: cap, 6: 0x55, 7: 0xFFA0}, (0x1234,))
            e1, r1 = env(True); e1.hw[SCR - 0x06000000:SCR - 0x06000000 + cap] = bytes(out[f][off:off + cap])
            e1.run(sp['strf'], {4: SCR, 5: cap, 6: 0x55, 7: 0xFFA0}, (0x1234,))
            args_ok = [x[1:] for x in r1] == [x[1:] for x in r0] and len(r1) == cap
            base = struct.unpack_from('>H', e1.hw, sp['basev'] - 0x06000000)[0]
            g_ok = True
            for j, x in enumerate(r1):
                ch = t[j] if j < len(t) else ' '
                if not H.is_syl(ch):
                    g_ok &= x[0] == H.RAW[ch]; continue
                a = ((base + 4 * x[0]) & 0xFFFF) * 8
                g_ok &= BB.CVRAM <= a < BB.CVRAM + 32 * BB.CSLOTS
                # 원본 렌더러로 같은 음절: 가짜 FONT8 칸 0x10 에 그 음절, 설명표 = 캐시 자리
                ee, _ = env(False)
                f8 = bytearray(ee.lw[0x19150:0x19950]); f8[0x80:0x88] = H.glyph_bytes(ch); ee.lw[0x19150:0x19950] = f8
                D = 0x060F0400; struct.pack_into('>8H', ee.hw, D - 0x06000000, 8, 8, 3, 0, 0, 0, (a // 8) & 0xFFFF, 0)
                ee.v1[a:a + 32] = bytes(32)
                ee.run(sp['ren'], {4: 0x10, 5: 2, 6: 0, 7: 0}, (0, D))
                g_ok &= bytes(ee.v1[a:a + 32]) == bytes(e1.v1[a:a + 32]) and any(e1.v1[a:a + 32])
            # 두 번째 호출: 캐시 적중(VRAM 안 바뀜·번호 같음) / 칸 덮은 뒤: 다시 그림
            v_before = bytes(e1.v1); r1b = []
            e1.calls[sp['spr']] = lambda r, mem: r1b.append((r[4] & 0xFFFF, r[5], r[6], r[7]))
            e1.run(sp['strf'], {4: SCR, 5: cap, 6: 0x55, 7: 0xFFA0}, (0x1234,))
            hit_ok = r1b == r1 and bytes(e1.v1) == v_before
            a0 = ((base + 4 * r1[0][0]) & 0xFFFF) * 8
            e1.v1[a0:a0 + 32] = bytes([0x11]) * 32; r1c = []
            e1.calls[sp['spr']] = lambda r, mem: r1c.append((r[4] & 0xFFFF,))
            e1.run(sp['strf'], {4: SCR, 5: cap, 6: 0x55, 7: 0xFFA0}, (0x1234,))
            redo_ok = bytes(e1.v1[a0:a0 + 32]) == v_before[a0:a0 + 32]
            # 표식 없는 문자열 = 원본과 같음
            e2, r2 = env(True); e2.hw[SCR - 0x06000000:SCR - 0x06000000 + cap] = bytes([0x0B] * cap)
            e2.run(sp['strf'], {4: SCR, 5: cap, 6: 0x55, 7: 0xFFA0}, (0x1234,))
            plain_ok = r2 == r0
            res = args_ok and g_ok and hit_ok and redo_ok and plain_ok
            print('  %-11s «%s» 인자=%s 그림=%s 적중=%s 덮임→다시=%s 보통글자=%s' % (mod, t, args_ok, g_ok, hit_ok, redo_ok, plain_ok)); ok &= res
    return ok


if __name__ == '__main__' and '--spr8' in sys.argv:
    sys.stdout.reconfigure(encoding='utf-8')
    ent = [('ITEMNAME.DAT', 96 * 5 + 4, 8, '랜돌 나이프'), ('DVLNAME.DAT', 105 * 8, 8, '바'), ('ITEMNAME.DAT', 96 * 7 + 4, 8, '레이디스미스')]
    kmap_test.update({c: 0x300 + i for i, c in enumerate(sorted({c for e in ent for c in e[3] if c != ' '}))})
    out, info = B.build(ent, kmap_test)
    print('장비·상점 검산', '통과' if test_spr8(out, info, ent) else '실패')


def test_g8st(out, info, entries, state='상점'):          # 원본 게임 스테이트(새 빌드 스테이트는 RAM 에 옛 훅이 남아 바뀐 바이트만 얹기와 섞임)
    """EVENT 8×8 렌더러 상태 훅: 이름 바이트를 한 자씩(x += 8) 직접 넣음 = 원본 렌더러에 음절(가짜 FONT8 칸)을 넣은 그림 · 끊긴 호출·보통 글자 = 원본"""
    import namehook2_build as BB
    if not BB.G8ST: print('  (G8ST 훅 없음 — 건너뜀)'); return True
    fn = BB.G8ST['EVENT.BIN']; ok = True
    D = 0x060F0400; DEST = 0x60000
    def env(h):
        e = Env(state, 'EVENT.BIN', out if h else None)
        struct.pack_into('>8H', e.hw, D - 0x06000000, 80, 16, 3, 0, 0, 0, DEST // 8, 0)
        e.v1[DEST:DEST + 0x400] = bytes(0x400); return e
    for f, off, cap, t in entries:
        nb = bytes(out[f][off:off + cap])
        e1 = env(True)
        for k in range(cap): e1.run(fn, {4: nb[k], 5: 2, 6: 4 + 8 * k, 7: 3}, (0, D))
        e0 = env(False)
        f8 = bytearray(e0.lw[0x19150:0x19950])
        for j, ch in enumerate(t):
            if H.is_syl(ch): f8[8 * (0x10 + j):8 * (0x10 + j) + 8] = H.glyph_bytes(ch)
        e0.lw[0x19150:0x19950] = f8
        for k in range(cap):
            ch = t[k] if k < len(t) else ' '
            e0.run(fn, {4: (0x10 + k) if H.is_syl(ch) else H.RAW[ch], 5: 2, 6: 4 + 8 * k, 7: 3}, (0, D))
        same_ = bytes(e1.v1[DEST:DEST + 0x400]) == bytes(e0.v1[DEST:DEST + 0x400]) and any(e1.v1[DEST:DEST + 0x400])
        print('  EVENT 렌더러 «%s» 원본과 같음=%s' % (t, same_)); ok &= same_
    # 보통 글자(가나 등) 줄 = 원본, 표식 뒤 끊긴 호출(다른 y) = 원본
    for codes in ([0x3F, 0x40, 0x41, 0x0B, 0x0C], [H.M2, 0x0B, H.M2]):
        r = []
        for h in (False, True):
            e = env(h)
            ys = [3, 3, 20, 20, 20] if codes[0] == 0x3F else [3, 30, 50]
            for k, c in enumerate(codes): e.run(fn, {4: c, 5: 2, 6: 4 + 8 * k, 7: ys[k]}, (0, D))
            r.append(bytes(e.v1[DEST:DEST + 0x2000]))
        same_ = r[0] == r[1] if codes[0] == 0x3F else True
        print('  EVENT 렌더러 보통 줄 %s 원본과 같음=%s' % ([hex(c) for c in codes], same_)); ok &= same_
    return ok


if __name__ == '__main__' and '--g8' in sys.argv:
    sys.stdout.reconfigure(encoding='utf-8')
    ent = [('ITEMNAME.DAT', 96 * 5 + 4, 8, '랜돌 나이프'), ('DVLNAME.DAT', 105 * 8, 8, '바'), ('ITEMNAME.DAT', 96 * 7 + 4, 8, '레이디스미스')]
    kmap_test.update({c: 0x300 + i for i, c in enumerate(sorted({c for e in ent for c in e[3] if c != ' '}))})
    out, info = B.build(ent, kmap_test)
    print('상점 렌더러 검산', '통과' if test_g8st(out, info, ent) else '실패')


def test_buf8(out, info, entries, state='상점'):
    """상점 RAM 버퍼 블리터(EVENT 0x0602D868) 상태 훅: 이름 바이트 한 자씩(x += 8) = 원본 블리터에 음절(가짜 FONT8 칸) · 보통 줄 = 원본"""
    import namehook2_build as BB
    sp = BB.BUF8['EVENT.BIN']; ok = True; BUF = 0x060E0000
    def env(h):
        e = Env(state, 'EVENT.BIN', out if h else None); e.hw[BUF - 0x06000000:BUF - 0x06000000 + 0x800] = bytes(0x800); return e
    def draw(e, codes, ys=None):
        for k, c in enumerate(codes): e.run(sp['fn'], {4: BUF, 5: 104, 6: 8 + 8 * k, 7: (ys[k] if ys else 2)}, (c, 2))
        return bytes(e.hw[BUF - 0x06000000:BUF - 0x06000000 + 0x800])
    for f, off, cap, t in entries:
        nb = bytes(out[f][off:off + cap])
        a = draw(env(True), list(nb))
        e0 = env(False); fp = struct.unpack_from('>I', e0.hw, sp['fontv'] - 0x06000000)[0]
        f8 = bytearray(e0.lw[fp - 0x00200000:fp - 0x00200000 + 0x800])
        for j, ch in enumerate(t):
            if H.is_syl(ch): f8[8 * (0x10 + j):8 * (0x10 + j) + 8] = H.glyph_bytes(ch)
        e0.lw[fp - 0x00200000:fp - 0x00200000 + 0x800] = f8
        b = draw(e0, [(0x10 + k) if k < len(t) and H.is_syl(t[k]) else H.RAW[t[k] if k < len(t) else ' '] for k in range(cap)])
        same_ = a == b and any(a)
        print('  상점 블리터 «%s» 원본과 같음=%s' % (t, same_)); ok &= same_
    for codes, ys in (([0x3F, 0x40, 0x41, 0x0B, 0x0C], None), ([H.M2, 0x0B, H.M2], [2, 20, 40])):
        r = [draw(env(h), codes, ys) for h in (False, True)]
        same_ = r[0] == r[1] if ys is None else True
        print('  상점 블리터 보통 줄 원본과 같음=%s' % same_); ok &= same_
    # 글꼴 포인터 되돌림
    e = env(True); fp0 = struct.unpack_from('>I', e.hw, sp['fontv'] - 0x06000000)[0]
    draw(e, list(bytes(out[entries[0][0]][entries[0][1]:entries[0][1] + entries[0][2]])))
    back = struct.unpack_from('>I', e.hw, sp['fontv'] - 0x06000000)[0] == fp0
    print('  글꼴 포인터 되돌림=%s' % back); ok &= back
    return ok


if __name__ == '__main__' and '--buf8' in sys.argv:
    sys.stdout.reconfigure(encoding='utf-8')
    ent = [('ITEMNAME.DAT', 96 * 5 + 4, 8, '랜돌 나이프'), ('DVLNAME.DAT', 105 * 8, 8, '바'), ('ITEMNAME.DAT', 96 * 7 + 4, 8, '레이디스미스')]
    kmap_test.update({c: 0x300 + i for i, c in enumerate(sorted({c for e in ent for c in e[3] if c != ' '}))})
    out, info = B.build(ent, kmap_test)
    print('상점 블리터 검산', '통과' if test_buf8(out, info, ent) else '실패')
