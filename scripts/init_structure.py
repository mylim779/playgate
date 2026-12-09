import csv
import json
import sys
from pathlib import Path

COLS = ["appid", "게임", "모드", "협동필수", "한판길이_분", "중단가능", "실패손실", "실패부담_직접",
        "첫완결_시간", "시간압박", "플레이단위", "진행구조", "주요활동", "조작정밀도", "협동조율",
        "경쟁비중", "전투비중", "전략비중", "서사비중", "탐험비중", "창작비중", "퍼즐비중",
        "공포비중", "재플레이비중", "메모"]
path = Path("data/structure.csv")


def read_rows():
    if not path.exists():
        return []
    for enc in ("utf-8-sig", "cp949"):
        try:
            with open(path, encoding=enc, newline="") as f:
                return list(csv.DictReader(f))
        except UnicodeDecodeError:
            continue
    sys.exit("CSV 인코딩을 읽을 수 없습니다. 'CSV UTF-8'로 저장하세요.")


rows = {r["appid"]: r for r in read_rows()}
added = 0
for p in sorted(Path("data/profiles").glob("*.json")):
    appid = p.stem
    if appid in rows:
        continue
    prof = json.loads(p.read_text(encoding="utf-8"))
    mp = Path(f"data/meta/{appid}.json")
    cats = json.loads(mp.read_text(encoding="utf-8")).get("categories", []) if mp.exists() else []
    low = [c.lower() for c in cats]
    modes = []
    if any("single" in c for c in low):
        modes.append("솔로")
    if any("co-op" in c for c in low):
        modes.append("협동")
    if any("pvp" in c for c in low):
        modes.append("PvP")
    memo = "상점: " + ", ".join(cats[:8])
    if any("multi" in c for c in low) and not any(m in modes for m in ("협동", "PvP")):
        memo += " / Multi-player 태그만 있음: 협동인지 직접 확인"
    row = {c: "" for c in COLS}
    row.update({"appid": appid, "게임": prof.get("game", ""), "모드": ";".join(modes), "메모": memo})
    rows[appid] = row
    added += 1

with open(path, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=COLS)
    w.writeheader()
    for r in rows.values():
        w.writerow({c: r.get(c, "") for c in COLS})
print(f"data/structure.csv: 전체 {len(rows)}개 게임, 새로 추가 {added}개 (새 칸은 비어 있음)")