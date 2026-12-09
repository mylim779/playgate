import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.categories import AXES
from core.matching import load_profiles, rank

LV = ("낮음", "중간", "높음")


def ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    out, i = [0.0] * len(xs), 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return out


def spearman(a, b):
    ra, rb = ranks(a), ranks(b)
    n = len(a)
    ma, mb = sum(ra) / n, sum(rb) / n
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return num / den if den else 0.0


def rec_rate(appid):
    votes = []
    for folder in ("data/aspects", "data/aspects_recent"):
        p = Path(folder) / f"{appid}.json"
        if p.exists():
            votes += [bool(r["voted_up"]) for r in json.loads(p.read_text(encoding="utf-8"))]
    return sum(votes) / len(votes) if votes else 0.0


games = load_profiles()
total = {g["appid"]: 0.0 for g in games}
n_prof = 0
for ax in AXES:            # 요청 하나가 축 하나만 원하는 가상 프로필 (태그는 일부러 제외)
    for lv in LV:
        for i, r in enumerate(rank({"prefer": {ax: lv}}, games), 1):
            total[r["appid"]] += i
        n_prof += 1

rows = []
for g in games:
    it = g["items"].values()
    rows.append({
        "name": g["game"][:16], "rec": rec_rate(g["appid"]), "rank": total[g["appid"]] / n_prof,
        "tags": sum(1 for x in it if x["layer"] == "C" and x["level"] == "있음"),
        "unk": sum(1 for x in it if x["layer"] in ("A", "S") and x["level"] == "미확인"),
        "sev": sum(1 for x in it if x["layer"] == "D" and x["level"] == "심각"),
    })
rows.sort(key=lambda r: -r["rec"])
print(f"{'게임':18}{'추천율':>7}{'평균순위':>9}{'태그수':>7}{'미확인':>7}{'심각':>6}")
for r in rows:
    print(f"{r['name']:18}{r['rec']:>7.0%}{r['rank']:>9.1f}{r['tags']:>7}{r['unk']:>7}{r['sev']:>6}")

rec = [r["rec"] for r in rows]
print(f"\n[순위 상관] 가상 프로필 {n_prof}개 기준, 게임 {len(rows)}개")
print(f"  추천율 vs 평균순위: {spearman(rec, [r['rank'] for r in rows]):+.2f}  (음수일수록 호평 게임이 위로 감)")
print(f"  추천율 vs 호평 태그 수: {spearman(rec, [r['tags'] for r in rows]):+.2f}")
print(f"  추천율 vs 미확인 수: {spearman(rec, [r['unk'] for r in rows]):+.2f}")
print("  게임 20개 기준으로 절댓값 약 0.45 이상이면 우연으로 보기 어렵습니다 (제 계산 기준).")