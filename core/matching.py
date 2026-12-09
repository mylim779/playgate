import json
from pathlib import Path

LEVEL_NUM = {"낮음": 0, "중간": 1, "높음": 2}
PREFER_PTS = {0: 2.0, 1: 0.0, 2: -2.0}   # 단계 차이 0/1/2
AVOID_PTS = -3.0
WARN_PTS = {"심각": -3.0, "경미": -1.0}
TAG_PTS = 1.0
STRUCT_PTS = 2.0
CENTER_PTS = {"높음": 1.5, "중간": 0.5, "낮음": -1.0}   # 요청한 요소가 그 게임의 중심인 정도
STRUCT_LABELS = {"솔로 플레이", "협동 플레이", "협동 중심", "시간 예산",
                 "완결 시간", "진행 방식", "활동", "활동 비중"}

# 활동 → 비중 축. 같은 활동을 가진 게임끼리 '중심인 정도'로 가리기 위해 쓴다.
ACT_AXIS = {
    "퍼즐풀이": "퍼즐·문제해결",
    "액션전투": "전투·액션",
    "사격": "전투·액션",
    "대전": "경쟁",
    "덱·빌드": "전략·계획",
    "경영·육성": "전략·계획",
    "서사·선택": "서사·스토리",
    "탐험": "탐험·발견",
    "건축·꾸미기": "창작·자유도",
    "생존·제작": "창작·자유도",
    "플랫포밍": "조작 정밀도",
}

# 리뷰에 '안 지친다'는 말은 거의 나오지 않는다. 편한 게임일수록 피로를 언급할 이유가 없다.
# 그래서 지칠 이유(시간 압박·실패 부담·경쟁)가 모두 약하면 구조에서 피로도를 판단한다.
FATIGUE_FROM = ("시간 압박", "실패 부담", "경쟁")


def fill_gaps(game):
    """피로도는 리뷰가 아니라 구조에서 판단한다.

    리뷰의 피로 언급은 '스트레스를 받았다'와 '몰입해서 오래 했다'를 구분하지 못한다.
    실제로 리뷰 판정은 20개 중 15개가 '높음'이 되어 변별력이 없었다.
    그래서 지칠 이유(시간 압박·실패 부담·경쟁)로 판단한다.
    """
    items = game["items"]
    f = items.get("피로도")
    if f:
        lv = [items.get(k, {}).get("level") for k in FATIGUE_FROM]
        if all(v in LEVEL_NUM for v in lv):
            s = sum(LEVEL_NUM[v] for v in lv)
            f["level"] = "낮음" if s <= 1 else ("중간" if s <= 3 else "높음")
            f["source"] = "구조 유도"
            f["evidence"] = []   # 리뷰 인용은 판정과 어긋나므로 쓰지 않는다
            f["reason"] = "구조 판단: " + ", ".join(f"{k} {v}" for k, v in zip(FATIGUE_FROM, lv))
    return game

def load_profiles(folder="data/profiles"):
    try:
        from core.meta import enrich
        from core.structure import apply_structure
    except ModuleNotFoundError:
        from meta import enrich
        from structure import apply_structure
    return [fill_gaps(apply_structure(enrich(json.loads(p.read_text(encoding="utf-8")))))
            for p in sorted(Path(folder).glob("*.json"))]


def _level(game, axis):
    return game["items"].get(axis, {}).get("level")


def _check_structure(game, profile):
    """구조 조건 판정: (제외 사유, 확인 필요 항목, 점수 근거, 신호등 상태)"""
    req = profile.get("struct") or {}
    excluded, unknown, reasons, states = [], [], [], []
    if not req:
        return excluded, unknown, reasons, states
    st = game.get("structure")
    modes = (st or {}).get("modes") or set()

    def ok(label, text):
        reasons.append((STRUCT_PTS, f"{label}: {text}"))
        states.append({"axis": label, "sig": "G", "text": text})

    def no(label, text):
        excluded.append(f"{label}: {text}")
        states.append({"axis": label, "sig": "R", "text": text})

    def unk(label):
        unknown.append(label)
        states.append({"axis": label, "sig": "W", "text": "아직 근거가 부족해요"})

    def bonus(pts, label, text, sig):
        reasons.append((pts, f"{label}: {text}"))
        states.append({"axis": label, "sig": sig, "text": text})

    if req.get("solo"):
        if not st or not modes:
            unk("솔로 플레이")
        elif st["coop_required"] is True or "솔로" not in modes:
            no("솔로 플레이", "혼자서는 진행할 수 없어요")
        else:
            ok("솔로 플레이", "혼자서도 진행할 수 있어요")

    if req.get("coop"):
        if not st or not modes:
            unk("협동 플레이")
        elif not (modes & {"협동", "온라인교류"}):
            no("협동 플레이", "함께 즐길 수 있는 모드가 없어요")
        else:
            ok("협동 플레이", "함께 즐길 수 있어요")
            # 협동이 곁가지인 게임과 협동이 전제인 게임을 가린다
            if st.get("coop_required") is True:
                bonus(1.5, "협동 중심", "둘이 함께하는 것이 전제인 게임이에요", "G")
            else:
                lv = _level(game, "협동 조율")
                if lv == "높음":
                    bonus(1.0, "협동 중심", "역할을 나눠 호흡을 맞추는 재미가 커요", "G")
                elif lv == "낮음":
                    bonus(-0.5, "협동 중심", "함께 할 수는 있지만 협동이 핵심은 아니에요", "Y")

    n = req.get("time_budget")
    if n:
        if not st:
            unk("시간 예산")
        else:
            stop, m, over = st["stop"], st["session_min"], st["session_over"]
            if m is not None and not over and m <= n:
                ok("시간 예산", f"한 번에 약 {m:g}분이면 마칠 수 있어요")
            elif stop == "언제든" and m is None and not over:
                ok("시간 예산", "정해진 한 판이 없어 원하는 만큼만 하고 끌 수 있어요")
            elif stop == "언제든":
                # 한 판은 길지만 중간에 저장하고 끌 수는 있다. 맞긴 하지만 딱 맞지는 않으므로 노란불.
                bonus(1.0, "시간 예산", "한 판은 길지만 중간에 저장하고 끌 수 있어요", "Y")
            elif stop == "불가" and (over or (m is not None and m > n)):
                no("시간 예산", f"{n}분 안에 끊을 수 없어요")
            else:
                unk("시간 예산")

    fh = req.get("finish_hours")
    if fh:
        if not st:
            unk("완결 시간")
        else:
            pg, h = st.get("progress"), st.get("first_clear_hours")
            if pg == "지속형" or st.get("endless"):
                no("완결 시간", "끝이 없이 계속하는 게임이에요")
            elif pg == "판반복형":
                no("완결 시간", "한 작품을 끝내는 구조가 아니에요")
            elif pg == "완결형" and h is not None:
                if h <= fh:
                    ok("완결 시간", f"엔딩까지 약 {h:g}시간이면 끝낼 수 있어요")
                else:
                    no("완결 시간", f"엔딩까지 약 {h:g}시간 걸려요")
            else:
                unk("완결 시간")

    pr = req.get("progress")
    if pr:
        if not st or not st.get("progress"):
            unk("진행 방식")
        elif st["progress"] == pr:
            ok("진행 방식", f"{pr} 게임이에요")
        else:
            no("진행 방식", f"{st['progress']} 게임이에요")

    acts = req.get("activities")
    if acts:
        if not st or not st.get("activities"):
            unk("활동")
        elif set(acts) & set(st["activities"]):
            ok("활동", "원하는 활동을 즐길 수 있어요")
            # 같은 활동을 가진 게임끼리는 그 활동의 비중으로 가린다
            lvs = [_level(game, ACT_AXIS[a]) for a in acts if a in ACT_AXIS]
            lvs = [v for v in lvs if v in CENTER_PTS]
            if lvs:
                best = max(lvs, key=lambda v: CENTER_PTS[v])
                bonus(CENTER_PTS[best],
                      "활동 비중", f"그 요소가 게임의 중심인 정도가 {best}이에요",
                      {"높음": "G", "중간": "Y", "낮음": "R"}[best])
        else:
            no("활동", "원하는 활동이 중심이 아니에요")
    return excluded, unknown, reasons, states


def score_game(game, profile):
    items = game["items"]
    score, reasons, unknown = 0.0, [], []
    excluded, must_unknown = [], []
    lights = []   # 요청한 조건 하나당 신호등 하나 (G 맞음, Y 보통, R 안 맞음, W 근거 부족)

    ex2, un2, rs2, st_states = _check_structure(game, profile)
    excluded += ex2
    must_unknown += un2
    for pts, t in rs2:
        score += pts
        reasons.append((pts, t))
    for s in st_states:
        lights.append({"kind": "struct", "axis": s["axis"], "sig": s["sig"], "text": s["text"]})

    must = profile.get("must", {})
    for axis, want in must.items():
        op = profile.get("must_op", {}).get(axis, "같음")
        have = items.get(axis, {}).get("level", "미확인")
        if have not in LEVEL_NUM:
            must_unknown.append(axis)
            lights.append({"kind": "axis", "axis": axis, "sig": "W"})
            continue
        d = LEVEL_NUM[have] - LEVEL_NUM[want]
        passed = (d == 0) if op == "같음" else (d <= 0 if op == "이하" else d >= 0)
        if passed:
            lights.append({"kind": "axis", "axis": axis, "sig": "G"})
        else:
            excluded.append(f"{axis}: 필수 '{want}'{'' if op == '같음' else ' ' + op} / 이 게임 '{have}'")
            lights.append({"kind": "axis", "axis": axis, "sig": "R"})
    for key in profile.get("must_avoid_warnings", []):
        lvl = items.get(key, {}).get("level", "미확인")
        if lvl == "심각":
            excluded.append(f"{key}: 주의점 심각 (필수 회피)")
        elif lvl == "미확인":
            must_unknown.append(key)

    for axis, want in profile.get("prefer", {}).items():
        have = items.get(axis, {}).get("level", "미확인")
        if have not in LEVEL_NUM:
            unknown.append(axis)
            if axis not in must:
                lights.append({"kind": "axis", "axis": axis, "sig": "W"})
            continue
        dist = abs(LEVEL_NUM[have] - LEVEL_NUM[want])
        pts = PREFER_PTS[dist]
        score += pts
        _s = items.get(axis, {}).get("source")
        src = f" ({_s})" if _s else ""
        reasons.append((pts, f"{axis}: 원함 {want} / 이 게임 {have}{src}"))
        if axis not in must:
            lights.append({"kind": "axis", "axis": axis, "sig": {0: "G", 1: "Y", 2: "R"}[dist]})

    for axis, bad in profile.get("avoid", {}).items():
        have = items.get(axis, {}).get("level", "미확인")
        if have not in LEVEL_NUM:
            unknown.append(axis)
            lights.append({"kind": "axis", "axis": axis, "sig": "W"})
            continue
        dist = abs(LEVEL_NUM[have] - LEVEL_NUM[bad])
        if dist == 0:
            score += AVOID_PTS
            reasons.append((AVOID_PTS, f"{axis}: 피하고 싶은 '{bad}'에 해당"))
        lights.append({"kind": "axis", "axis": axis, "sig": {0: "R", 1: "Y", 2: "G"}[dist]})

    for key in profile.get("avoid_warnings", []):
        lvl = items.get(key, {}).get("level", "미확인")
        if lvl in WARN_PTS:
            score += WARN_PTS[lvl]
            reasons.append((WARN_PTS[lvl], f"{key}: 주의점 {lvl}"))
        elif lvl == "미확인":
            unknown.append(key)
        lights.append({"kind": "warn", "axis": key, "sig": {"심각": "R", "경미": "Y", "없음": "G"}.get(lvl, "W")})

    for tag in profile.get("tags", []):
        has = items.get(tag, {}).get("level") == "있음"
        if has:
            score += TAG_PTS
            reasons.append((TAG_PTS, f"{tag}: 있음"))
        lights.append({"kind": "tag", "axis": tag, "sig": "G" if has else "W"})

    cautions = [k for k, v in items.items() if v["layer"] == "D" and v["level"] == "심각"]
    known = sum(1 for v in items.values() if v.get("level") not in (None, "미확인"))
    mismatch = [L["axis"] for L in lights if L["sig"] == "R"]
    green = sum(1 for L in lights if L["sig"] == "G")
    veto = [k for k in profile.get("avoid_warnings", [])
            if items.get(k, {}).get("level") == "심각"]   # 피하고 싶다고 말한 주의점이 심각
    return {
        "score": score, "reasons": reasons, "unknown": unknown, "cautions": cautions,
        "excluded": excluded, "must_unknown": must_unknown, "lights": lights,
        "known": known, "mismatch": mismatch, "green": green, "veto": veto,
    }

def rank(profile, games=None):
    """모든 게임을 적합한 순서로 돌려준다.

    순서: 제외되지 않은 것 → 요청과 반대가 아닌 것 → 필수 조건이 확인된 것 → 점수 →
    미확인이 적은 것 → 맞은 항목이 많은 것 → 주의점이 적은 것 → 근거가 많은 것 → 이름.
    마지막까지 가려서 동점일 때 파일명(appid) 순서로 결정되지 않게 한다.
    """
    games = games or load_profiles()
    rows = []
    for g in games:
        r = score_game(g, profile)
        rows.append({"game": g["game"], "appid": g["appid"], "meta": g.get("meta"),
                     "structure": g.get("structure"), "items": g["items"], **r})
    return sorted(rows, key=lambda r: (
        bool(r["excluded"]),
        r["green"] == 0,
        bool(r["must_unknown"]),
        -round(r["score"], 3),
        len(r["unknown"]),
        -r["green"],
        len(r["cautions"]),
        -r["known"],
        r["game"],
    ))


def recommend(profile, games=None, n=3):
    """추천으로 내보낼 목록. 요청한 조건 중 확인된 일치가 하나도 없는 게임은 넣지 않는다.

    맞는 게임이 2개면 2개, 하나도 없으면 빈 목록을 돌려준다.
    '맞는 게 둘뿐'이라는 사실도 사용자에게 필요한 정보다.
    """
    rows = rank(profile, games)
    return [r for r in rows if not r["excluded"] and not r["veto"] and r["green"]][:n]


if __name__ == "__main__":
    demo = {
        "prefer": {},
        "avoid": {},
        "must": {"난이도": "중간"},
        "must_op": {"난이도": "이하"},
        "avoid_warnings": [],
        "must_avoid_warnings": [],
        "tags": ["힐링·편안함"],
        "struct": {"solo": True},
    }
    for i, r in enumerate(rank(demo), 1):
        tag = "제외" if r["excluded"] else ("반대" if r["mismatch"] else ("확인 필요" if r["must_unknown"] else "통과"))
        print(f"{i}. {r['game']}  [{tag}]  점수 {r['score']:+.1f}  신호등 {''.join(L['sig'] for L in r['lights'])}")
        for e in r["excluded"]:
            print("     제외 사유:", e)