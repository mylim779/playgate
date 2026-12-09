import json
import sys
import time
from pathlib import Path

import httpx

if len(sys.argv) < 2:
    sys.exit("사용법: python scripts\\collect_meta.py appid [appid ...]")

Path("data/meta").mkdir(parents=True, exist_ok=True)

with httpx.Client(timeout=30, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"}) as c:
    for appid in sys.argv[1:]:
        r = c.get(
            "https://store.steampowered.com/api/appdetails",
            params={"appids": appid, "cc": "kr", "l": "english"},
        )
        try:
            data = r.json()[appid]
        except Exception:
            print(f"{appid}: JSON이 아닙니다 (코드 {r.status_code}, 최종 주소 {r.url})")
            continue
        if not data.get("success"):
            print(f"{appid}: 조회 실패 (상점 정보가 없거나 지역 제한)")
            continue

        d = data["data"]
        langs = d.get("supported_languages") or ""
        price = (d.get("price_overview") or {}).get("final_formatted") or ("무료" if d.get("is_free") else "")
        meta = {
            "appid": appid,
            "name": d.get("name"),
            "header_image": d.get("header_image"),
            "capsule_image": d.get("capsule_image"),
            "type": d.get("type"),
            "genres": [g["description"] for g in d.get("genres", [])],
            "categories": [c2["description"] for c2 in d.get("categories", [])],
            "korean": "korean" in langs.lower(),
            "price": price,
            "platforms": [k for k, v in (d.get("platforms") or {}).items() if v],
        }
        Path(f"data/meta/{appid}.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{appid} {meta['name']} / {meta['price']} / 한국어 {meta['korean']}")
        print(f"   장르: {meta['genres']}")
        print(f"   카테고리: {meta['categories']}")
        time.sleep(1.5)