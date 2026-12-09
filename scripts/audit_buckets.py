import json
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.categories import bucket_of

random.seed(7)
N = int(sys.argv[1]) if len(sys.argv) > 1 else 4
LAYERS = set(sys.argv[2]) if len(sys.argv) > 2 else {"A", "C", "D"}

samples, total = defaultdict(list), 0
for folder in ("data/aspects", "data/aspects_recent"):
    for f in sorted(Path(folder).glob("*.json")):
        for rv in json.loads(f.read_text(encoding="utf-8")):
            for a in rv["aspects"]:
                total += 1
                b = bucket_of(a)
                if b and b[0] in LAYERS:
                    samples[(f.stem, b[1])].append(a)
print(f"요소 {total}개 / 표본 층 {''.join(sorted(LAYERS))}, 항목마다 {N}개")
for (game, key), items in sorted(samples.items()):
    print(f"\n■ {game} / {key} (전체 {len(items)}개)")
    for a in random.sample(items, min(N, len(items))):
        extra = f" 단계={a['strength']}" if a.get("strength") else ""
        print(f'   [{a["polarity"]}{extra}] "{a["expression"][:70]}"')