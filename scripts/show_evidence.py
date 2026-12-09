import json
import sys
from pathlib import Path

appid, item = sys.argv[1], sys.argv[2]
d = json.loads(Path(f"data/profiles/{appid}.json").read_text(encoding="utf-8"))
i = d["items"][item]
print(d["game"], "/", item, "=", i["level"], f"(근거 {i['n']}건)")
print("이유:", i["reason"])
for e in i["evidence"]:
    print(' -', e)
    