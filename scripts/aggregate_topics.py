import json
from collections import Counter, defaultdict
from pathlib import Path

files = sorted(Path("data/aspects").glob("*.json"))
if not files:
    raise SystemExit("data/aspects 폴더에 추출 결과가 없습니다.")

total = Counter()                       # 전체 주제 빈도
by_game = defaultdict(Counter)          # 게임별 주제 빈도
polar = defaultdict(Counter)            # 주제별 긍정/부정/중립
examples = defaultdict(list)            # 주제별 대표 표현
axes = Counter()                        # 경험 축 빈도

for f in files:
    data = json.loads(f.read_text(encoding="utf-8"))
    for rv in data:
        for a in rv["aspects"]:
            t = a["topic"].strip()
            total[t] += 1
            by_game[f.stem][t] += 1
            polar[t][a["polarity"]] += 1
            axes[a.get("axis", "해당없음")] += 1
            if len(examples[t]) < 3:
                examples[t].append(a["expression"])

print(f"게임 {len(files)}개 / 고유 주제 {len(total)}개 / 요소 {sum(total.values())}개\n")

print("[경험 축 분포]")
for ax, n in axes.most_common():
    print(f"  {ax:10} {n}")

print(f"\n{'주제':22} {'횟수':>4}  긍정/부정/중립  게임 분포")
print("-" * 75)
for t, n in total.most_common(40):
    p = polar[t]
    dist = " ".join(f"{g}:{by_game[g][t]}" for g in by_game if by_game[g][t])
    print(f"{t[:20]:22} {n:>4}  {p['긍정']:>3}/{p['부정']:>3}/{p['중립']:>3}   {dist}")

# 전체 결과는 CSV로도 저장 (표현 사전 작업용)
Path("data/topics.csv").write_text(
    "topic,count,positive,negative,neutral,examples\n"
    + "\n".join(
        f'"{t}",{n},{polar[t]["긍정"]},{polar[t]["부정"]},{polar[t]["중립"]},"{" | ".join(examples[t]).replace(chr(34), chr(39))}"'
        for t, n in total.most_common()
    ),
    encoding="utf-8-sig",
)
print("\n전체 목록 저장: data/topics.csv (엑셀로 열 수 있음)")