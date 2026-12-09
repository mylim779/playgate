import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.llm import analyze, to_profile
from core.matching import rank

text = " ".join(sys.argv[1:]) or input("요청: ")
empty = {"prefer": {}, "avoid": {}, "must": {}, "must_op": {}, "avoid_warnings": [],
         "must_avoid_warnings": [], "tags": [], "struct": {}, "conditions": []}
parsed = analyze(text, [], empty, 0)
profile = to_profile(parsed)
print("해석된 프로필:")
for k, v in profile.items():
    if v:
        print(f"  {k}: {v}")
print("확인 질문:", f"{parsed.question} {parsed.options}" if parsed.needs_clarification else "없음")

rows = rank(profile)
kept = [r for r in rows if not r["excluded"]]
print(f"\n후보 {len(kept)}개 / 제외 {len(rows) - len(kept)}개")
for i, r in enumerate(kept[:8], 1):
    print(f"{i}. {r['game']}  점수 {r['score']:+.1f}  확인필요 {len(r['must_unknown'])}  미확인 {len(set(r['unknown']))}")
    for pts, t in r["reasons"]:
        print(f"      {pts:+.1f}  {t}")
if not kept:
    for r in rows:
        print(" ", r["game"], "→", r["excluded"])
        