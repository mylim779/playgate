import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.matching import load_profiles

games = load_profiles()
names = [g["game"][:9] for g in games]
print(f"{'층':3}{'항목':14}" + "".join(f"{n:>13}" for n in names))
print("-" * (17 + 13 * len(games)))
for key in games[0]["items"]:
    layer = games[0]["items"][key]["layer"]
    row = f"{layer:3}{key:14}"
    for g in games:
        i = g["items"][key]
        tail = f"{i['neg_rate']:.0%}" if i.get("neg_rate") is not None else ("구조" if i.get("source") else (f"{i['share']:.0%}" if i.get("share") is not None else str(i["n"])))
        row += f"{i['level'] + '(' + tail + ')':>13}"
    print(row)