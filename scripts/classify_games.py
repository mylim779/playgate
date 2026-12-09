import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.categories import ITEMS, bucket_of

GAMES = {"1352080": "스매시레전드", "960170": "DJMAX", "4025700": "두근두근타운"}

LV = ("낮음", "중간", "높음")
MIN_STRENGTH = 3     # 체감 항목: 단계가 적힌 근거가 이보다 적으면 미확인
MAJORITY = 0.65       # 체감 항목: 한 단계가 이 비율 이상이어야 확정 (아니면 의견 갈림)
MIN_TAG = 3            # 호평 태그: 긍정 근거 최소 건수
TAG_SHARE = {"시청각": 0.15, "스토리 호평": 0.20, "콘텐츠": 0.25, "몰입·중독성": 0.30,
             "힐링·편안함": 0.10, "조작감 호평": 0.07}   # 호평 태그: 긍정 언급 리뷰가 전체의 이 비율 이상이어야 있음
DERIVE_FROM_POLARITY = {"입문 장벽", "피로도"}   # 단계가 비어 있으면 긍정=낮음, 부정=높음으로 본다
W_RECENT_D = 1.5       # 주의점: 최신 리뷰 가중치
D_MIN_MENTIONS = 3
D_SEVERE_RATE = 0.15
D_SEVERE_SHARE = 0.60
D_MILD_RATE = 0.05
D_QUIET_REVIEWS = 50   # 전체 리뷰가 이만큼 있는데 언급이 거의 없으면 '없음'으로 본다

def load_reviews(appid):
    out = []
    for folder, src in (("data/aspects", "main"), ("data/aspects_recent", "recent")):
        p = Path(folder) / f"{appid}.json"
        if p.exists():
            for rv in json.loads(p.read_text(encoding="utf-8")):
                rv["src"] = src
                out.append(rv)
    return out


def judge_a(info, items, key):
    """체감 항목: 구절별 단계의 다수결 (입문 장벽·피로도는 단계가 비면 긍정/부정으로 대신함)"""
    use = []
    for x in items:
        if x["unsure"]:
            continue
        lv = x["str"] if x["str"] in LV else ""
        if not lv and key in DERIVE_FROM_POLARITY:
            lv = {"긍정": "낮음", "부정": "높음"}.get(x["pol"], "")
        if lv:
            use.append({**x, "lv": lv})
    n = len(use)
    info["n"] = n
    info["forced"] = True
    if n < MIN_STRENGTH:
        info["reason"] = f"단계가 적힌 근거 {n}건으로 부족"
        return
    cnt = Counter(x["lv"] for x in use)
    dist = " / ".join(f"{k} {cnt[k]}" for k in LV if cnt[k])
    avg = sum({"낮음": 0, "중간": 1, "높음": 2}[x["lv"]] for x in use) / n
    level = "낮음" if avg < 0.7 else ("중간" if avg <= 1.35 else "높음")
    ev = sorted((x for x in use if x["lv"] == level), key=lambda x: -len(x["expr"]))[:3]
    if not ev:                     # 그 단계의 근거가 없으면 가장 긴 근거를 쓴다
        ev = sorted(use, key=lambda x: -len(x["expr"]))[:3]
    info["level"] = level
    info["evidence"] = [x["expr"] for x in ev]
    info["reason"] = f"{dist} (평균 {avg:.2f})"

def judge_c(info, items, revs, n_reviews, key):
    """호평 태그: 긍정으로 언급한 리뷰가 태그별 기준 비율 이상이어야 있음"""
    pos = sorted((x for x in items if x["pol"] == "긍정"), key=lambda x: -len(x["expr"]))
    pos_revs = [r for r in revs if any(x["pol"] == "긍정" for x in r["items"])]
    share = len(pos_revs) / n_reviews if n_reviews else 0
    need = TAG_SHARE.get(key, 0.20)
    info["forced"] = True
    info["share"] = round(share, 3)
    if len(pos) >= MIN_TAG and share >= need:
        info["level"] = "있음"
        info["evidence"] = [x["expr"] for x in pos[:2]]
        info["reason"] = f"긍정 언급 리뷰 {share:.0%}"
    else:
        info["reason"] = f"긍정 언급 리뷰 {share:.0%}로 기준({need:.0%}) 미만"

def judge_d(info, revs, total_w, n_reviews, allow_quiet=True):
    """주의점: 부정 언급 리뷰 비율.

    리뷰가 충분히 많은데 아무도 그 항목을 말하지 않는 것도 근거다.
    '불만이 적다'와 '화제가 안 된다'를 모두 없음으로 본다. (무료 게임의 과금은 제외)
    """
    mention = len(revs)
    neg_revs = [r for r in revs if any(x["pol"] == "부정" for x in r["items"])]
    neg_w = sum(r["w"] for r in neg_revs)
    mention_w = sum(r["w"] for r in revs)
    rate = neg_w / total_w if total_w else 0
    share = neg_w / mention_w if mention_w else 0
    info["neg_rate"] = round(rate, 3)
    info["forced"] = True
    if mention < D_MIN_MENTIONS:
        if allow_quiet and n_reviews >= D_QUIET_REVIEWS:
            info["level"] = "없음"
            info["reason"] = f"리뷰 {n_reviews}건 중 언급 {mention}건으로 거의 거론되지 않음"
        else:
            info["reason"] = f"언급 리뷰 {mention}건으로 부족"
        return
    if rate >= D_SEVERE_RATE and share >= D_SEVERE_SHARE:
        level = "심각"
    elif rate >= D_MILD_RATE:
        level = "경미"
    else:
        level = "없음"
    negs = sorted((x for r in neg_revs for x in r["items"] if x["pol"] == "부정"),
                  key=lambda x: -len(x["expr"]))[:3]
    info["level"] = level
    info["evidence"] = [x["expr"] for x in negs] if level != "없음" else []
    info["reason"] = f"부정 언급 리뷰 {rate:.0%}, 언급 중 부정 {share:.0%}"

def judge_game(appid):
    mp = Path(f"data/meta/{appid}.json")
    meta = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {}
    name = GAMES.get(appid) or meta.get("name", appid)
    free = meta.get("is_free") is True or any(
        w in str(meta.get("price", "")).lower() for w in ("무료", "free"))
    reviews = load_reviews(appid)
    n_recent = sum(1 for r in reviews if r["src"] == "recent")
    print(f"  {name}: 리뷰 {len(reviews)}건 (도움순 {len(reviews) - n_recent} + 최신 {n_recent})")

    flat, per_review, total_w = defaultdict(list), defaultdict(list), 0.0
    for rv in reviews:
        w = W_RECENT_D if rv["src"] == "recent" else 1.0
        total_w += w
        seen = defaultdict(list)
        for a in rv["aspects"]:
            b = bucket_of(a)
            if not b:
                continue
            item = {"pol": a["polarity"], "expr": a["expression"], "str": a.get("strength", ""),
                    "unsure": a.get("unsure", False)}
            seen[b].append(item)
            flat[b].append(item)
        for b, its in seen.items():
            per_review[b].append({"w": w, "items": its})

    result = {}
    for layer, key in ITEMS:
        items = flat.get((layer, key), [])
        pol = Counter(x["pol"] for x in items)
        info = {"layer": layer, "n": len(items),
                "pol": {"긍정": pol["긍정"], "부정": pol["부정"], "중립": pol["중립"]},
                "level": "미확인", "evidence": [], "reason": "", "forced": False, "neg_rate": None}
        result[key] = info
        if layer == "A":
            judge_a(info, items, key)
        elif layer == "C":
            judge_c(info, items, per_review.get((layer, key), []), len(reviews), key)
        elif layer == "D":
            judge_d(info, per_review.get((layer, key), []), total_w, len(reviews),
                    allow_quiet=not (free and key == "과금·가격"))
        else:   # S: 구조·비중은 data/structure.csv에서 채운다
            info["forced"] = True
            info["reason"] = "구조 입력 대기"

    Path("data/profiles").mkdir(parents=True, exist_ok=True)
    Path(f"data/profiles/{appid}.json").write_text(
        json.dumps({"appid": appid, "game": name, "items": result}, ensure_ascii=False, indent=1), encoding="utf-8")
    return name, result


targets = [sys.argv[1]] if len(sys.argv) > 1 else [f.stem for f in sorted(Path("data/aspects").glob("*.json"))]
all_results = {}
for appid in targets:
    name, res = judge_game(appid)
    all_results[name] = res

games = list(all_results)
print("\n" + f"{'층':3}{'항목':14}" + "".join(f"{g[:8]:>16}" for g in games))
print("-" * (17 + 16 * len(games)))
for layer, key in ITEMS:
    if layer == "S":
        continue
    row = f"{layer:3}{key:14}"
    for g in games:
        i = all_results[g][key]
        tail = f"{i['neg_rate']:.0%}" if i["neg_rate"] is not None else (f"{i['share']:.0%}" if i.get("share") is not None else str(i["n"]))
        row += f"{i['level'] + '(' + tail + ')':>16}"
    print(row)
print("\n(A·C층 괄호 = 근거 건수 / D층 괄호 = 부정 언급 리뷰 비율. 구조·비중 항목은 CSV에서 채워집니다)")

print("\n[체감 5개 항목의 단계 분포]")
for g in games:
    print(f"\n■ {g}")
    for layer, key in ITEMS:
        if layer == "A":
            i = all_results[g][key]
            print(f"  {key:10} {i['level']:4} {i['reason']}")