import json
from pathlib import Path

ids = set()
for folder in ("data/raw", "data/aspects", "data/aspects_recent", "data/meta", "data/profiles"):
    for f in Path(folder).glob("*.json"):
        ids.add(f.stem.replace("_recent", ""))

print(f"{'appid':>9}  {'게임 이름':28} raw  추출  최신  상점  판정")
print("-" * 70)
for a in sorted(ids):
    name = "?"
    for p in (Path(f"data/profiles/{a}.json"), Path(f"data/meta/{a}.json")):
        if p.exists():
            name = json.loads(p.read_text(encoding="utf-8")).get("game") or json.loads(p.read_text(encoding="utf-8")).get("name", "?")
            break
    ck = lambda p: "O" if Path(p).exists() else "-"
    print(f"{a:>9}  {name[:28]:28}  {ck(f'data/raw/{a}.json')}    {ck(f'data/aspects/{a}.json')}     {ck(f'data/aspects_recent/{a}.json')}     {ck(f'data/meta/{a}.json')}     {ck(f'data/profiles/{a}.json')}")