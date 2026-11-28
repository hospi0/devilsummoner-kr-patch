# -*- coding: utf-8 -*-
r"""이름 훅 PoC 빌드 (2026-11-28) — 같은 크기 제자리 덮어쓰기.
  PoC(하스피 «요걸 바꿔줘» = 데빌 리스트): 이름 105번 バー → 바 · 종족 17번 ヨウチョウ → 요조
  + 한글 타이틀 로고 TESTLOGO.COF · 뉴스 자막 BGDATA/START2.CPK (2026-11-28)
  훅: COMBAT(전투 파티 칸) + DA_3D(데빌 리스트·애널라이저 작은 글자). 다른 모듈 화면의 이 이름은 아직 깨져 보임.
  python tools/build_poc.py                → 흉내기 검산 + 바뀔 바이트 요약(디스크 안 씀)
  python tools/build_poc.py --write        → work/build/track1.bin (D: 원본 복사 → 섹터 고쳐 쓰기·ECC) + 다시 읽어 대조
  python tools/build_poc.py --install      → (--write 뒤) F: 원래 폴더 트랙 1 덮어쓰기   ⛔하스피 허락 받고
"""
import hashlib, os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import namehook as N
import namehook_da as D
from iso import Disc, ROMS
from cdrom_ecc import recalc_sector

ENTRIES = D.ENTRIES_POC
EXTRA = {'/TESTLOGO.COF': 'work/kr/TESTLOGO.COF',          # 한글 타이틀 로고(tools/logo_kr.py → 문양 맞춤 358×244 −5,−15 배치, 352×240 u32)
         '/BGDATA/START2.CPK': 'work/kr/START2.CPK'}       # 새 게임 시작 TV 뉴스 자막(tools/moviesub.py, 12px)
OUT = os.path.join(ROOT, 'work', 'build', 'track1.bin')
F_BIN = r'F:\hospi\roms\ss roms\Shin Megami Tensei - Devil Summoner (Japan) (Rev B)\Shin Megami Tensei - Devil Summoner (Japan) (Rev B) (Track 1).bin'


def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''): h.update(b)
    return h.hexdigest()


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ok = N.test({e[1] // 8: e[3] for e in ENTRIES if e[0] == 'DVLNAME.DAT'}) and D.test_da3d(ENTRIES)
    if not ok: raise SystemExit('검산 실패 — 빌드 안 함')
    out, info = D.build2(ENTRIES)
    disc = Disc(1); new = {}
    for p, f in EXTRA.items(): out[p] = bytearray(open(os.path.join(ROOT, f), 'rb').read())
    for f, b in out.items():
        o = disc.read(f if f.startswith('/') else '/' + f); assert len(o) == len(b), f
        diff = [i for i in range(len(b)) if o[i] != b[i]]
        if diff: new[f if f.startswith('/') else '/' + f] = bytes(b); print('%-14s 바뀐 바이트 %5d (0x%X~0x%X)' % (f, len(diff), diff[0], diff[-1]))
    if '--write' not in sys.argv and '--install' not in sys.argv: return
    if '--write' in sys.argv:
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        shutil.copyfile(ROMS[1], OUT)
        loc = {p: (l, s) for p, l, s in disc.files}
        with open(OUT, 'r+b') as f:
            for p, b in new.items():
                lba, size = loc[p]
                for k in range((size + 2047) // 2048):
                    f.seek((lba + k) * 2352); sec = bytearray(f.read(2352))
                    chunk = b[k * 2048:(k + 1) * 2048]; sec[16:16 + len(chunk)] = chunk
                    f.seek((lba + k) * 2352); f.write(recalc_sector(bytes(sec)))
        ROMS[1] = OUT; d2 = Disc(1)
        for p, b in new.items(): assert d2.read(p) == b, '다시 읽기 다름 ' + p
        print('빌드', OUT, md5(OUT))
    if '--install' in sys.argv:
        shutil.copyfile(OUT, F_BIN)
        print('설치', F_BIN, md5(F_BIN))


if __name__ == '__main__':
    main()
