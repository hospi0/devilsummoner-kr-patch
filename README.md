# 진 여신전생 데빌 서머너 (세가 새턴 일본판 Rev B) 한글 패치

- 원본: `Shin Megami Tensei - Devil Summoner (Japan) (Rev B)` (2트랙, 트랙 1 에만 패치, 트랙 2·cue 그대로)
- 배포 파일은 릴리즈의 zip(xdelta + 적용 bat + readme)을 쓰세요.
- 도구: `tools/tr_fix.py`(받은 번역 검수·자동 수정·창 폭 쪽 나눔) → `tools/build.py`(대사·고정 문자열·글꼴·이름 훅·그림·이름 입력·자막·디스크) → `tools/make_dist.py`(배포 묶음)
- 번역 손 수정 `data/tr_manual.tsv`, 이름 표 `data/tr_names_fix.tsv`, 고정 문자열 `data/fixed_tr.tsv`(생성기 `tools/mk_fixed_tr.py`), 업마전 `data/upmajeon_tr.tsv`, 바 `data/msgr_tr.tsv`, 뉴스 자막 `data/movie_subs.tsv`
- 조사·결정 기록: `docs/00_초기조사.md`
