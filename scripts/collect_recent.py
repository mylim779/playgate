import json
import sys
import time
from pathlib import Path

import httpx

COUNT = 20
URL = "https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/"

if len(sys.argv) < 2:
    sys.exit("사용법: python scripts\\collect_recent.py appid [appid ...]")

with httpx.Client(timeout=30, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"}) as c:
    for appid in sys.argv[1:]:
        raw_path = Path(f"data/raw/{appid}.json")
        known = set()
        if raw_path.exists():
            known = {r["recommendationid"] for r in json.loads(raw_path.read_text(encoding="utf-8"))}

        picked, cursor = [], "*"
        while len(picked) < COUNT:
            payload = {
                "appid": int(appid), "filter": 1, "languages": ["koreana"],
                "num_per_page": 100, "cursor": cursor, "purchase_type": 1,
            }
            r = c.get(URL, params={"input_json": json.dumps(payload)})
            if r.status_code != 200:
                sys.exit(f"실패: 코드 {r.status_code} / {r.text[:150]!r}")
            data = r.json()
            data = data.get("response", data)
            page = data.get("reviews", [])
            if not page:
                break
            for rv in page:
                if rv["recommendationid"] in known or len(rv["review"].strip()) < 5:
                    continue
                picked.append(rv)
                if len(picked) >= COUNT:
                    break
            cursor = data.get("cursor")
            if not cursor:
                break
            time.sleep(1)

        Path("data/raw").mkdir(parents=True, exist_ok=True)
        Path(f"data/raw/{appid}_recent.json").write_text(
            json.dumps(picked, ensure_ascii=False, indent=1), encoding="utf-8")
        hours = sorted(rv.get("author", {}).get("playtime_forever", 0) // 60 for rv in picked)
        mid = hours[len(hours) // 2] if hours else 0
        print(f"{appid}: 최신 리뷰 {len(picked)}건 저장 (플레이 시간 중앙값 {mid}시간)")