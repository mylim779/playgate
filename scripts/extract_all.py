import json
import subprocess
import sys
from pathlib import Path

py = sys.executable
force = "--force" in sys.argv          # 이미 끝난 게임도 다시 추출
stamp = None                           # --stamp=a,b,c : 이미 새 프롬프트로 끝난 게임에 완료 표시만 남김
for _a in sys.argv:
    if _a.startswith("--stamp="):
        stamp = [x for x in _a.split("=", 1)[1].split(",") if x]

if stamp is not None:
    for a in stamp:
        for folder in ("data/aspects", "data/aspects_recent"):
            p = Path(folder) / f"{a}.json"
            if p.exists():
                data = json.loads(p.read_text(encoding="utf-8"))
                for rv in data:
                    rv["schema"] = "v3"
                p.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
                print("완료 표시:", folder, a, f"({len(data)}건)")
    sys.exit()

ids = sorted(p.stem for p in Path("data/raw").glob("*.json") if not p.stem.endswith("_recent"))


def done(folder, appid):
    p = Path(folder) / f"{appid}.json"
    if not p.exists():
        return False
    data = json.loads(p.read_text(encoding="utf-8"))
    return bool(data) and all(rv.get("schema") == "v3" for rv in data)


for a in ids:
    jobs = [("data/aspects", [a, "80"])]
    if Path(f"data/raw/{a}_recent.json").exists():
        jobs.append(("data/aspects_recent", [a, "20", "recent"]))
    for folder, args in jobs:
        if done(folder, a) and not force:
            print("건너뜀(이미 완료):", folder, a)
            continue
        print(">>>", folder, a)
        if subprocess.run([py, "scripts/extract_aspects.py", *args]).returncode != 0:
            sys.exit(f"\n중단: {a} 추출이 끝나지 않았습니다. 위 메시지를 확인하고 같은 명령을 다시 실행하세요 (끝난 게임은 건너뜁니다).")
print("\n완료. 이어서 python scripts\\classify_games.py 를 실행하세요.")