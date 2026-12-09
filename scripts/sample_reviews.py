import json
import sys
import time
from pathlib import Path

import httpx

arg = sys.argv[1] if len(sys.argv) > 1 else "Hades"
TARGET = int(sys.argv[2]) if len(sys.argv) > 2 else 300  # 가져올 최대 건수

HEADERS = {"User-Agent": "Mozilla/5.0"}
REVIEWS_URL = "https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/"

with httpx.Client(timeout=30, follow_redirects=True, headers=HEADERS) as c:
    # 1) appid 결정 (숫자면 그대로, 이름이면 검색)
    if arg.isdigit():
        appid, found = int(arg), arg
    else:
        r = c.get(
            "https://store.steampowered.com/api/storesearch/",
            params={"term": arg, "cc": "kr", "l": "koreana"},
        )
        items = r.json().get("items", [])
        if not items:
            sys.exit("검색 결과가 없습니다. 이름을 바꾸거나 appid 숫자로 실행하세요.")
        appid, found = items[0]["id"], items[0]["name"]

    print(f"대상 게임: {found} (appid {appid})")

    # 2) 리뷰를 페이지 단위로 수집
    reviews, cursor, total = [], "*", None
    while len(reviews) < TARGET:
        payload = {
            "appid": appid,
            "filter": 0,                 # 0 = 도움이 된 순 (길고 구체적인 리뷰가 많음)
            "day_range": 0,              # 0 = 기간 제한 없음
            "languages": ["koreana"],
            "num_per_page": 100,
            "cursor": cursor,
            "purchase_type": 1,
            "playtime_min_hours": 5,     # 5시간 이상 플레이한 사람의 리뷰만
        }
        r = c.get(REVIEWS_URL, params={"input_json": json.dumps(payload)})
        if r.status_code == 429:
            sys.exit("요청 한도 초과(429)입니다. 몇 분 뒤 다시 실행하세요.")
        if r.status_code != 200:
            print(f"응답 코드: {r.status_code} / 최종 주소: {r.url}")
            sys.exit(f"실패. 응답 앞부분: {r.text[:150]!r}")

        data = r.json()
        data = data.get("response", data)  # 응답이 response로 감싸진 경우 대응
        total = data.get("total_matching", total)
        page = data.get("reviews", [])
        if not page:
            break
        reviews.extend(page)
        cursor = data.get("cursor")
        if not cursor:
            break
        time.sleep(1)

print(f"한국어 리뷰 전체 {total}건 중 {len(reviews)}건 수집")
print("-" * 40)

Path("data/raw").mkdir(parents=True, exist_ok=True)
Path(f"data/raw/{appid}.json").write_text(
    json.dumps(reviews, ensure_ascii=False, indent=1), encoding="utf-8"
)

for rv in reviews[:25]:
    text = rv["review"].replace("\n", " ")[:120]
    print(f"[{'추천' if rv['voted_up'] else '비추'}] {text}")