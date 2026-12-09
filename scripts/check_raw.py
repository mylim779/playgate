import json
from pathlib import Path

print(f"{'appid':>9}  {'수집(도움순)':>10}  {'수집(최신)':>9}  비고")
for p in sorted(Path("data/raw").glob("*.json")):
    if p.stem.endswith("_recent"):
        continue
    n = len(json.loads(p.read_text(encoding="utf-8")))
    rp = Path(f"data/raw/{p.stem}_recent.json")
    r = len(json.loads(rp.read_text(encoding="utf-8"))) if rp.exists() else None
    note = []
    if n < 100:
        note.append("한국어 리뷰 100건 미만 → 제외 후보")
    if r is None:
        note.append("최신 리뷰 파일 없음")
    elif r < 20:
        note.append("최신 20건 미만")
    print(f"{p.stem:>9}  {n:>10}  {str(r):>9}  {' / '.join(note)}")