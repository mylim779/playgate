import csv
from pathlib import Path

PATH = Path("data/structure.csv")
# 순서: 전략, 서사, 탐험, 창작, 퍼즐, 공포, 재플레이, 진행구조, 주요활동, 조작정밀도, 협동조율
COLS = ["전략비중", "서사비중", "탐험비중", "창작비중", "퍼즐비중", "공포비중", "재플레이비중",
        "진행구조", "주요활동", "조작정밀도", "협동조율"]
GUESS = {
    "1352080": ["일부", "없음", "없음", "없음", "없음", "없음", "중심", "판반복형", "대전;액션전투", "높음", "중간"],   # 스매시 레전드
    "1426210": ["없음", "중심", "일부", "없음", "일부", "없음", "없음", "완결형", "플랫포밍;퍼즐풀이", "중간", "높음"],  # It Takes Two
    "1562700": ["없음", "중심", "일부", "없음", "없음", "없음", "없음", "완결형", "플랫포밍;액션전투", "높음", ""],     # SANABI
    "1625450": ["일부", "없음", "일부", "일부", "없음", "없음", "중심", "런반복형", "생존·제작;액션전투", "낮음", "중간"],  # Muck
    "2379780": ["중심", "없음", "없음", "없음", "일부", "없음", "중심", "런반복형", "덱·빌드", "낮음", ""],            # Balatro
    "367520": ["없음", "일부", "중심", "없음", "없음", "없음", "일부", "완결형", "탐험;액션전투;플랫포밍", "높음", ""],  # Hollow Knight
    "4025700": ["없음", "일부", "일부", "중심", "없음", "없음", "없음", "지속형", "건축·꾸미기;경영·육성", "낮음", "낮음"],  # 두근두근타운
    "413150": ["일부", "일부", "일부", "일부", "없음", "없음", "일부", "지속형", "경영·육성;탐험", "낮음", "낮음"],      # Stardew Valley
    "960170": ["없음", "없음", "없음", "없음", "없음", "없음", "중심", "판반복형", "리듬입력", "높음", ""],            # DJMAX
}

for enc in ("utf-8-sig", "cp949"):
    try:
        with open(PATH, encoding=enc, newline="") as f:
            rd = csv.DictReader(f)
            fields, rows = rd.fieldnames, list(rd)
        break
    except UnicodeDecodeError:
        continue
if not all(c in fields for c in COLS):
    raise SystemExit("새 칸이 없습니다. python scripts\\init_structure.py 를 먼저 실행하세요.")
n = 0
for r in rows:
    if r["appid"] in GUESS:
        for c, v in zip(COLS, GUESS[r["appid"]]):
            if v and not (r.get(c) or "").strip():
                r[c] = v
                n += 1
with open(PATH, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(rows)
print(f"빈 칸 {n}개를 추정값으로 채웠습니다. data/structure.csv에서 틀린 칸을 고치세요.")