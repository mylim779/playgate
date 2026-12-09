import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

# appid -> 게임 이름 (4025700이 두근두근타운이 맞는지 확인해서 고치세요)
GAMES = {"1352080": "스매시레전드", "960170": "DJMAX", "4025700": "두근두근타운"}

# (카테고리, 유형, 키워드): 위에서부터 먼저 맞는 규칙이 적용됨
RULES = [
    ("과금/가격", "서비스", ["과금", "가격", "현질", "가챠", "뽑기", "확률", "dlc", "결제",
                          "할인", "구매", "bm", "유료"]),
    ("기술/안정성", "서비스", ["서버", "렉", "최적화", "버그", "렌더링", "화면비", "로딩",
                           "튕김", "프레임", "이식", "인터페이스", "ui"]),
    ("운영/업데이트", "서비스", ["운영", "업데이트", "패치", "유기", "커뮤니케이션", "관리자",
                            "소통", "고객지원", "이벤트", "기획"]),
    ("접근성/플랫폼", "서비스", ["크로스플랫폼", "접근성", "모바일", "플랫폼", "계정", "연동"]),
    ("밸런스/경쟁", "경험", ["밸런스", "매칭", "랭크", "티어", "실력차", "사기", "레벨 격차"]),
    ("조작/컨트롤", "경험", ["조작", "카메라", "판정", "타격", "전투감각", "컨트롤", "키감", "반응"]),
    ("난이도/진입장벽", "경험", ["난이도", "진입", "뉴비", "고인물", "입문", "어렵"]),
    ("소셜/커뮤니티", "경험", ["매너", "벤 기능", "교류", "유저층", "활성도", "다인", "커뮤니티",
                          "채팅", "친구"]),
    ("시스템/성장", "경험", ["각성", "레벨", "재화", "보상", "트로피", "스펠", "시스템", "룰",
                         "하중", "성장", "자유도"]),
    ("시청각", "경험", ["그래픽", "디자인", "음악", "사운드", "비주얼", "아트", "ost"]),
    ("피로/몰입", "경험", ["중독", "피로", "시간", "몰입", "힐링", "편안", "스트레스",
                       "템포", "가벼운"]),
    ("콘텐츠", "경험", ["컨텐츠", "콘텐츠", "수록곡", "곡", "모드", "건축", "꾸미기", "스토리",
                     "캐릭터", "멀티", "펫", "취미", "스킨", "옷", "패션", "유사성"]),
    ("종합평가", "종합", ["재미", "게임 전반", "전반", "게임성", "추천", "평가", "갓겜", "명작",
                      "완성도"]),
]


def classify(topic: str):
    low = topic.lower()
    for cat, kind, kws in RULES:
        if any(k in low for k in kws):
            return cat, kind
    return "미분류", "미분류"


stat = defaultdict(lambda: {"n": Counter(), "pol": Counter()})
unmapped = Counter()
total = 0

for f in sorted(Path("data/aspects").glob("*.json")):
    game = GAMES.get(f.stem, f.stem)
    for rv in json.loads(f.read_text(encoding="utf-8")):
        for a in rv["aspects"]:
            total += 1
            cat, kind = classify(a["topic"].strip())
            s = stat[(kind, cat)]
            s["n"][game] += 1
            s["pol"][a["polarity"]] += 1
            if cat == "미분류":
                unmapped[a["topic"].strip()] += 1

names = list(GAMES.values())
print(f"요소 {total}개\n")
print(f"{'유형':6}{'카테고리':16}{'합계':>5}  " + "".join(f"{n[:7]:>10}" for n in names) + "    긍/부/중")
print("-" * 85)
for (kind, cat), s in sorted(stat.items(), key=lambda x: -sum(x[1]["n"].values())):
    tot = sum(s["n"].values())
    per = "".join(f"{s['n'][n]:>10}" for n in names)
    p = s["pol"]
    print(f"{kind:6}{cat:16}{tot:>5}  {per}    {p['긍정']}/{p['부정']}/{p['중립']}")

print(f"\n[미분류 상위 30개] 총 {sum(unmapped.values())}건, 고유 {len(unmapped)}개")
for t, n in unmapped.most_common(30):
    print(f"  {n:>3}  {t}")

Path("data/unmapped.csv").write_text(
    "topic,count\n" + "\n".join(f'"{t}",{n}' for t, n in unmapped.most_common()),
    encoding="utf-8-sig",
)
print("\n미분류 전체 목록: data/unmapped.csv")