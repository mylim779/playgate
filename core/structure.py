import csv
from pathlib import Path

PATH = Path("data/structure.csv")

W3 = {"없음", "일부", "중심"}
L3 = {"낮음", "중간", "높음"}
ACTIVITIES = {"리듬입력", "액션전투", "플랫포밍", "대전", "덱·빌드", "경영·육성", "퍼즐풀이",
              "서사·선택", "탐험", "건축·꾸미기", "생존·제작", "사격", "레이싱·스포츠", "기타"}
VALID = {
    "협동필수": {"예", "아니오"},
    "중단가능": {"언제든", "저장지점", "불가"},
    "실패손실": {"없음", "바로재도전", "앞구간부터", "이번판처음부터"},
    "실패부담_직접": L3,
    "시간압박": {"없음", "일부", "상시"},
    "조작정밀도": L3,
    "협동조율": L3,
    "진행구조": {"완결형", "런반복형", "판반복형", "지속형"},
}
# CSV 칸 이름 → 판정 항목 이름 (값은 없음/일부/중심)
WEIGHT_COLS = {
    "경쟁비중": "경쟁", "전투비중": "전투·액션", "전략비중": "전략·계획", "서사비중": "서사·스토리",
    "탐험비중": "탐험·발견", "창작비중": "창작·자유도", "퍼즐비중": "퍼즐·문제해결",
    "공포비중": "공포·긴장", "재플레이비중": "재플레이",
}
for _c in WEIGHT_COLS:
    VALID[_c] = W3
# 값이 낮음/중간/높음인 구조 칸 → 판정 항목 이름
LEVEL_COLS = {"조작정밀도": "조작 정밀도", "협동조율": "협동 조율"}
W_LEVEL = {"없음": "낮음", "일부": "중간", "중심": "높음"}
MODES = {"솔로", "협동", "PvP", "PvE", "온라인교류"}
FAIL_MAP = {"없음": "낮음", "바로재도전": "낮음", "앞구간부터": "중간", "이번판처음부터": "높음"}
PRESSURE_MAP = {"없음": "낮음", "일부": "중간", "상시": "높음"}


def _read_rows():
    if not PATH.exists():
        return []
    for enc in ("utf-8-sig", "cp949"):
        try:
            with open(PATH, encoding=enc, newline="") as f:
                return list(csv.DictReader(f))
        except UnicodeDecodeError:
            continue
    raise SystemExit("data/structure.csv의 인코딩을 읽을 수 없습니다. 'CSV UTF-8'로 다시 저장하세요.")


def _minutes(text):
    t = (text or "").strip().replace("분", "")
    if not t:
        return None
    parts = [p for p in t.replace("-", "~").split("~") if p.strip()]
    try:
        return max(float(p) for p in parts)
    except ValueError:
        return None


def parse_row(r):
    warn = []

    def pick(col):
        v = (r.get(col) or "").strip()
        if not v:
            return None
        if v not in VALID[col]:
            warn.append(f"{col}='{v}' (허용: {'/'.join(sorted(VALID[col]))})")
            return None
        return v

    modes = {m.strip() for m in (r.get("모드") or "").replace(",", ";").split(";") if m.strip()}
    bad = modes - MODES
    if bad:
        warn.append(f"모드 허용값 아님: {sorted(bad)}")
        modes -= bad

    acts = [a.strip() for a in (r.get("주요활동") or "").replace(",", ";").split(";") if a.strip()]
    bad_a = [a for a in acts if a not in ACTIVITIES]
    if bad_a:
        warn.append(f"주요활동 허용값 아님: {bad_a} (허용: {'/'.join(sorted(ACTIVITIES))})")
    acts = [a for a in acts if a in ACTIVITIES]
    if len(acts) > 3:
        warn.append("주요활동은 3개까지 권장 (앞의 3개만 사용)")
        acts = acts[:3]

    coop = pick("협동필수")
    raw_min = (r.get("한판길이_분") or "").strip()
    free = raw_min == "자유"
    over = raw_min.endswith("+")
    session = None if free else _minutes(raw_min.rstrip("+"))
    if raw_min and not free and session is None:
        warn.append(f"한판길이_분='{raw_min}' 숫자로 읽을 수 없음")

    fc = (r.get("첫완결_시간") or "").strip()
    endless = fc == "지속"
    fc_hours = None if endless else _minutes(fc)
    if fc and not endless and fc_hours is None:
        warn.append(f"첫완결_시간='{fc}' 숫자(시간) 또는 '지속'만 가능")

    weights = {c: pick(c) for c in WEIGHT_COLS}
    levels = {c: pick(c) for c in LEVEL_COLS}
    return {
        "appid": (r.get("appid") or "").strip(),
        "name": (r.get("게임") or "").strip(),
        "modes": modes,
        "activities": acts,
        "progress": pick("진행구조"),
        "coop_required": None if coop is None else coop == "예",
        "session_min": session,
        "session_free": free,
        "session_over": over,
        "first_clear_hours": fc_hours,
        "endless": endless,
        "stop": pick("중단가능"),
        "loss": pick("실패손실"),
        "fail_direct": pick("실패부담_직접"),
        "pressure": pick("시간압박"),
        "unit": (r.get("플레이단위") or "").strip() or None,
        "weights": {k: v for k, v in weights.items() if v},
        "levels": {k: v for k, v in levels.items() if v},
        "warnings": warn,
    }


def load_structure():
    out = {}
    for r in _read_rows():
        s = parse_row(r)
        if s["appid"]:
            out[s["appid"]] = s
    return out


def derive(s):
    """구조 입력값을 판정 항목(단계, 이유)으로 바꾼다."""
    out = {}
    modes = s["modes"]
    if modes:
        if "PvP" not in modes:
            out["경쟁"] = ("낮음", "구조 입력: PvP 모드 없음")
        if s["coop_required"] is True:
            out["소셜 의존"] = ("높음", "구조 입력: 협동 필수")
        elif modes <= {"솔로", "PvE"} and "솔로" in modes:
            out["소셜 의존"] = ("낮음", "구조 입력: 솔로 전용")
        elif "협동" in modes and s["coop_required"] is False:
            out["소셜 의존"] = ("중간", "구조 입력: 협동 가능, 필수 아님")
    fail = s["fail_direct"] or FAIL_MAP.get(s["loss"])
    if fail:
        why = "직접 입력" if s["fail_direct"] else f"실패 시 {s['loss']}"
        out["실패 부담"] = (fail, f"구조 입력: {why}")
    m = s["session_min"]
    if s["stop"] == "언제든":
        out["플레이 호흡"] = ("낮음", "구조 입력: 원하는 시점에 끊고 이어 할 수 있음")
    elif m is not None:
        level = "높음" if s["session_over"] else ("낮음" if m <= 20 else "중간" if m <= 60 else "높음")
        out["플레이 호흡"] = (level, f"구조 입력: 한 단위 약 {m:g}분" + (" 이상" if s["session_over"] else ""))
    if s["pressure"]:
        out["시간 압박"] = (PRESSURE_MAP[s["pressure"]], f"구조 입력: 시간 압박 {s['pressure']}")
    for col, key in LEVEL_COLS.items():
        v = s["levels"].get(col)
        if v:
            out[key] = (v, f"구조 입력: {key} {v}")
    for col, key in WEIGHT_COLS.items():     # 경쟁비중은 PvP 규칙보다 우선한다
        v = s["weights"].get(col)
        if v:
            out[key] = (W_LEVEL[v], f"구조 입력: {key} {v}")
    return out


def apply_structure(game):
    s = load_structure().get(str(game["appid"]))
    if not s:
        return game
    game["structure"] = s
    items = game["items"]
    for key, (level, reason) in derive(s).items():
        it = items.get(key)
        if it is None:
            it = items[key] = {"layer": "S", "n": 0, "pol": {}, "level": "미확인", "evidence": [],
                               "reason": "", "forced": True, "neg_rate": None}
        it.update(level=level, reason=reason, source="구조 입력", evidence=[])
    return game


if __name__ == "__main__":
    data = load_structure()
    if not data:
        print("data/structure.csv가 없습니다. python scripts\\init_structure.py 를 먼저 실행하세요.")
    for a, s in data.items():
        d = derive(s)
        print(f"\n{a} {s['name']}  [{s['progress'] or '진행구조 미입력'}] 활동: {', '.join(s['activities']) or '미입력'}")
        for k, (lv, why) in d.items():
            print(f"   {k:10} {lv}  ({why})")
        if not d:
            print("   (파생 값 없음: 입력 칸이 비어 있습니다)")
        for w in s["warnings"]:
            print("   ! 경고:", w)