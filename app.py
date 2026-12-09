from concurrent.futures import ThreadPoolExecutor
import base64
import json
import os
from collections import Counter
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="플레이게이트", page_icon="🎮", layout="wide",
                   initial_sidebar_state="expanded")

# Streamlit Cloud는 비밀값을 st.secrets로 준다.
# core.llm이 임포트 시점에 API 키를 읽으므로 그보다 먼저 환경변수로 옮긴다.
if not os.getenv("ANTHROPIC_API_KEY"):
    try:
        os.environ["ANTHROPIC_API_KEY"] = st.secrets["ANTHROPIC_API_KEY"]
    except Exception:
        pass

CLOUD = os.getenv("PG_CLOUD") == "1"      # 공개 배포: 즐겨찾기·취향을 디스크에 저장하지 않는다
NO_RAG = os.getenv("PG_NO_RAG") == "1"    # 메모리가 부족할 때만 켜는 비상 스위치

from core.explain import explain
from core.llm import analyze, to_profile
from core.matching import load_profiles, rank


def rag_search(query, appid, k=3):
    """리뷰 인용 검색. 임포트를 함수 안에 두어, 끄면 PyTorch를 아예 올리지 않는다."""
    if NO_RAG:
        return []
    from core.retrieval import search
    return search(query, appid, k=k)

LOGO, MARK = Path("assets/logo.png"), Path("assets/mark.png")
FAV_PATH, TASTE_PATH = Path("data/favorites.json"), Path("data/taste.json")
MAX_ASK = 2
EMPTY = {"prefer": {}, "avoid": {}, "must": {}, "must_op": {}, "avoid_warnings": [], "must_avoid_warnings": [],
         "tags": [], "struct": {}, "conditions": []}
STARTERS = [("💼", "퇴근 후 가볍게", "퇴근하고 가볍게 즐길 게임 추천해줘"),
            ("🌿", "혼자 즐기는 힐링", "혼자서 힐링되는 게임 추천해줘"),
            ("👥", "친구랑 짧게 한 판", "친구랑 짧게 한 판 할 수 있는 게임 추천해줘")]

AXIS10 = [
    ("소셜 의존", "솔로/멀티", {"낮음": "혼자서도 가능", "중간": "함께하면 더 좋음", "높음": "함께해야 즐거움"}),
    ("경쟁", "경쟁", {"낮음": "없음", "중간": "일부 있음", "높음": "중심"}),
    ("전투·액션", "전투", {"낮음": "없음", "중간": "일부 있음", "높음": "중심"}),
    ("난이도", "난이도", {"낮음": "쉬움", "중간": "적당함", "높음": "어려움"}),
    ("플레이 호흡", "한 판 길이", {"낮음": "짧게 끊어 즐김", "중간": "30분~1시간", "높음": "긴 시간 필요"}),
    ("성장·반복", "반복", {"낮음": "적음", "중간": "보통", "높음": "많음"}),
    ("전략·계획", "머리 쓰기", {"낮음": "즉흥적", "중간": "가벼운 선택", "높음": "전략이 중요"}),
    ("조작 정밀도", "컨트롤", {"낮음": "편함", "중간": "적당한 숙련", "높음": "손놀림이 중요"}),
    ("피로도", "피로도", {"낮음": "편안함", "중간": "집중이 필요", "높음": "지칠 수 있음"}),
    ("서사·스토리", "서사·스토리", {"낮음": "거의 없음", "중간": "있음", "높음": "중심"}),
]
STRUCT_TO_AXIS = {"솔로 플레이": "소셜 의존", "협동 플레이": "소셜 의존", "시간 예산": "플레이 호흡"}
SHORT = {"과금·가격": "과금 부담", "운영·업데이트": "운영", "기술·안정성": "기술 안정성",
         "접근성·플랫폼": "플랫폼", "조작 편의": "조작 편의", "유저 매너": "유저 매너",
         "밸런스·공정성": "밸런스", "시청각": "그래픽·음악", "스토리 호평": "스토리 호평",
         "콘텐츠": "즐길 거리", "몰입·중독성": "몰입·중독성", "힐링·편안함": "힐링",
         "조작감 호평": "조작감", "입문 장벽": "시작하기", "협동 조율": "협동 호흡",
         "시간 압박": "급한 판단", "실패 부담": "실패 부담", "탐험·발견": "탐험",
         "창작·자유도": "꾸미기·창작", "퍼즐·문제해결": "퍼즐", "공포·긴장": "공포·긴장",
         "재플레이": "다시 하기", "완결 시간": "완결 시간", "진행 방식": "진행 방식", "활동": "활동",
         "솔로 플레이": "혼자 플레이", "협동 플레이": "함께 플레이", "시간 예산": "한 판 길이",
         "협동 중심": "협동 비중", "활동 비중": "활동 비중",
         "소셜 의존": "솔로/멀티", "경쟁": "경쟁", "전투·액션": "전투", "난이도": "난이도",
         "플레이 호흡": "한 판 길이", "성장·반복": "반복", "전략·계획": "머리 쓰기",
         "조작 정밀도": "컨트롤", "피로도": "피로도", "서사·스토리": "서사·스토리"}
TASTE_WORD = {
    "경쟁": ("경쟁이 많은 게임", "경쟁 요소"), "전투·액션": ("전투가 많은 게임", "전투·액션"),
    "난이도": ("어려운 게임", "어려운 난이도"), "성장·반복": ("성장·반복이 많은 게임", "반복 작업"),
    "피로도": ("몰입해서 지치는 게임", "지치는 게임"), "소셜 의존": ("함께하는 게임", "함께해야 하는 게임"),
    "전략·계획": ("머리 쓰는 게임", "머리 쓰는 게임"), "조작 정밀도": ("손놀림이 중요한 게임", "손놀림이 어려운 게임"),
    "서사·스토리": ("이야기 중심 게임", "이야기 중심 게임"), "플레이 호흡": ("길게 즐기는 게임", "오래 붙잡는 게임"),
    "입문 장벽": ("진입장벽 있는 게임", "진입장벽"), "공포·긴장": ("공포 게임", "공포 요소"),
    "퍼즐·문제해결": ("퍼즐 게임", "퍼즐"), "탐험·발견": ("탐험 게임", "탐험"),
    "창작·자유도": ("꾸미기·창작 게임", "꾸미기·창작"), "재플레이": ("반복해서 즐기는 게임", "반복 플레이"),
    "시간 압박": ("급하게 판단하는 게임", "시간 압박"), "실패 부담": ("실패 부담이 큰 게임", "실패 부담"),
    "협동 조율": ("호흡 맞추는 협동", "호흡 맞추는 협동"),
}
EMO = {"G": "🟢", "Y": "🟡", "R": "🔴", "W": "⚪", "N": "⚫"}
STRUCT_KEY = {"솔로 플레이": "solo", "협동 플레이": "coop", "시간 예산": "time_budget",
              "완결 시간": "finish_hours", "진행 방식": "progress", "활동": "activities"}
# 부수 판정의 신호등은 그것을 만든 원래 조건 이름으로 되돌려 '빼고 보기'에 쓴다
MISMATCH_PARENT = {"활동 비중": "활동", "협동 중심": "협동 플레이"}

st.markdown("""<style>
header[data-testid="stHeader"]{background:transparent}
header[data-testid="stHeader"] [data-testid="stToolbar"]{display:none}
.stApp{background:#F6F3FE}
section[data-testid="stSidebar"]{background:#F0EBFC;border-right:1px solid #E6DEF9}
section[data-testid="stSidebar"] .block-container{padding-top:2rem}
section[data-testid="stSidebar"] button:not([kind="primary"]):not([kind="secondary"]):not([kind="tertiary"]){display:none !important}

/* Streamlit 자체 접기 동작은 무력화한다. 접고 펴는 것은 아래 토글 버튼이 전담한다.
   (폭은 건드리지 않는다. 건드리면 사이드바 안 글자 배치가 무너진다) */
@media (min-width:761px){
 section[data-testid="stSidebar"]{display:flex !important;visibility:visible !important;
  opacity:1 !important;transform:none !important;margin-left:0 !important}
}

.block-container{padding-top:1rem;max-width:1180px}
div[data-testid="stChatMessage"]{background:transparent;padding:0}
h1,h2,h3,h4{color:#241F47}

#sbt + div button{background:transparent !important;border:none !important;
 color:#8C88A6 !important;box-shadow:none !important;font-size:17px !important;
 padding:2px 0 !important;min-height:0 !important}
#sbt + div button:hover{color:#5B3FE8 !important;background:#E6DEF9 !important}

div[data-testid="stHorizontalBlock"]:has(#pgnav){background:#EAE3FA;border-radius:999px;
 padding:7px;gap:2px;width:fit-content;position:sticky;top:0;z-index:999;
 box-shadow:0 1px 3px rgba(91,63,232,0.07)}
div[data-testid="stHorizontalBlock"]:has(#pgnav){align-items:center}
div[data-testid="stHorizontalBlock"]:has(#pgnav) div[data-testid="stColumn"]{width:auto !important;
 flex:0 0 auto !important;min-width:0 !important}
#pgnav{height:0;margin:0;padding:0;overflow:hidden}
div[data-testid="stHorizontalBlock"]:has(#pgnav) div[data-testid="stColumn"]
 > div > div[data-testid="stVerticalBlock"]{gap:0 !important}
div[data-testid="stHorizontalBlock"]:has(#pgnav) button{border-radius:999px !important;
 border:none !important;background:transparent !important;color:#6B6786 !important;
 font-weight:600 !important;padding:9px 26px !important;box-shadow:none !important;white-space:nowrap !important}
div[data-testid="stHorizontalBlock"]:has(#pgnav) button:hover{background:#E0D6F7 !important;color:#4A35B8 !important}
div[data-testid="stHorizontalBlock"]:has(#pgnav) button[kind="primary"]{background:#fff !important;
 color:#5B3FE8 !important;box-shadow:0 2px 6px rgba(91,63,232,0.15) !important}

#recent + div{background:#fff;border:1px solid #E6DEF9;border-radius:14px;padding:14px 16px}
#recent + div button{text-align:left !important;justify-content:flex-start !important;
 border:none !important;background:transparent !important;color:#6B6786 !important;
 padding:6px 2px !important;font-weight:400 !important;box-shadow:none !important}
#recent + div button:hover{color:#5B3FE8 !important;background:transparent !important}

#starter + div button{background:#fff !important;border:1px solid #E6DEF9 !important;
 border-radius:14px !important;padding:20px 10px !important;color:#241F47 !important;
 font-weight:600 !important;font-size:15px !important;box-shadow:none !important}
#starter + div button:hover{border-color:#B9A5F5 !important;color:#5B3FE8 !important}

.pg-hero{background:linear-gradient(115deg,#EDE6FD 0%,#E8E0FC 50%,#F1EBFE 100%);
 border-radius:22px;padding:34px 38px;margin-bottom:26px;position:relative;overflow:hidden;min-height:210px}
.pg-hero .tag{display:inline-block;background:#5B3FE8;color:#fff;font-size:13px;font-weight:700;
 padding:7px 16px;border-radius:999px;margin-bottom:16px}
.pg-hero h2{font-size:34px;font-weight:800;color:#241F47;margin:0 0 10px;line-height:1.35}
.pg-hero p{font-size:15px;color:#6B6786;margin:0}
.pg-hero .logo{position:absolute;right:110px;bottom:4px;width:165px;opacity:0.95}
.pg-hero .arch{position:absolute;right:120px;bottom:0;width:150px;height:150px;
 border-radius:76px 76px 0 0;border:26px solid #9B7DF2;border-bottom:none}
.pg-hero .hill{position:absolute;right:0;bottom:0;width:430px;height:95px;
 background:rgba(255,255,255,0.5);border-radius:215px 215px 0 0}
.pg-hero .s1{position:absolute;right:300px;top:40px;color:#8B6BF0;font-size:34px}
.pg-hero .s2{position:absolute;right:58px;top:96px;color:#A68AF4;font-size:24px}
.pg-sec{font-size:21px;font-weight:800;color:#241F47;margin:6px 0 14px}

.pg-chips{display:flex;flex-wrap:wrap;gap:9px;margin:0 0 18px}
.pg-chips b{background:#EDE7FB;color:#4A35B8;font-size:14px;font-weight:500;
 padding:9px 18px;border-radius:999px}
.pg-chips .no{background:#FBE7E7;color:#B33A3A}
.pg-chips .taste{background:#E4F3EA;color:#2F7A52}

div[data-testid="stVerticalBlockBorderWrapper"]{background:#fff;border-radius:18px;
 border:1px solid #EDE7F9}
div[data-testid="stImage"] img{border-radius:12px}
.pg-desc{background:#F7F5FE;border:1px solid #EDE7F9;border-radius:12px;padding:13px 15px;
 font-size:14px;line-height:1.7;color:#3A3558;margin:4px 0 14px}
.pg-steam{display:block;text-align:center;background:#1b2838;color:#c7d5e0 !important;text-decoration:none;
 padding:11px 0;border-radius:11px;font-size:14px;font-weight:500;margin-top:10px}
.pg-steam:hover{background:#2a475e;color:#fff !important}
.pg-req{background:#FAF9FE;border-radius:12px;padding:12px 15px;margin:2px 0 6px}
.pg-row{display:flex;gap:8px;align-items:center;margin:5px 0;font-size:14px;line-height:1.5}
.pg-k{min-width:92px;flex:none}
.pg-legend{font-size:12px;color:#8C88A6;margin:9px 0 0}
.pg-tchip{background:#EDE7FB;color:#4A35B8;padding:11px 16px;border-radius:11px;font-size:14px}
.pg-tchip.no{background:#FBE7E7;color:#B33A3A}

.pg-me{display:flex;justify-content:flex-end;margin:10px 0}
.pg-me span{background:#5B3FE8;color:#fff;padding:11px 16px;border-radius:18px 18px 5px 18px;
 font-size:15px;max-width:70%;line-height:1.55}
.pg-bot .b{background:#fff;color:#241F47;padding:11px 16px;border-radius:18px 18px 18px 5px;
 font-size:15px;max-width:78%;line-height:1.6;border:1px solid #EDE7F9;display:inline-block}
</style>""", unsafe_allow_html=True)

# 접었을 때만 적용한다. 완전히 숨기지 않고 56px 띠로 남겨서 펼치기 버튼이 항상 보이게 한다.
SIDEBAR_FOLDED = """<style>
section[data-testid="stSidebar"]{width:56px !important;min-width:56px !important;max-width:56px !important}
section[data-testid="stSidebar"] .block-container{padding:14px 6px !important}
</style>"""


def _load(path, default):
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return default
    return default


def _save(path, data):
    if CLOUD:        # 공개 배포에서는 파일이 모든 접속자에게 공유되므로 저장하지 않는다
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _norm_taste(t):
    """예전에 문자열로만 저장된 취향도 읽을 수 있게 맞춘다."""
    out = {"like": [], "dislike": []}
    for k in out:
        for x in (t or {}).get(k, []):
            out[k].append(x if isinstance(x, dict) else {"label": str(x), "effect": {}})
    return out


def hero(tag, title, sub):
    if MARK.exists():
        b64 = base64.b64encode(MARK.read_bytes()).decode()
        art = (f'<div class="hill"></div><img class="logo" src="data:image/png;base64,{b64}">'
               f'<span class="s1">✦</span><span class="s2">✦</span>')
    else:
        art = ('<div class="hill"></div><div class="arch"></div>'
               '<span class="s1">✦</span><span class="s2">✦</span>')
    st.markdown(f'<div class="pg-hero">{art}'
                f'<span class="tag">{tag}</span><h2>{title}</h2><p>{sub}</p></div>',
                unsafe_allow_html=True)


def reset():
    st.session_state.messages = []
    st.session_state.profile = dict(EMPTY)
    st.session_state.asked = 0
    st.session_state.options = []
    st.session_state.results = None
    st.session_state.asked_topics = set()
    st.session_state.answering = False
    st.session_state.last_query = ""
    st.session_state.taste_offer = []
    st.session_state.eff_profile = None
    st.session_state.page = "chat"


def init():
    if "messages" not in st.session_state:
        reset()
        st.session_state.history = []
        st.session_state.favorites = set() if CLOUD else set(_load(FAV_PATH, []))
        st.session_state.taste = ({"like": [], "dislike": []} if CLOUD
                                  else _norm_taste(_load(TASTE_PATH, {})))
    if "sb_open" not in st.session_state:
        st.session_state.sb_open = True


def picks_of(rows, n=None):
    """추천으로 내보낼 후보. 요청한 조건 중 확인된 일치가 없는 게임은 넣지 않는다."""
    out = [r for r in rows if not r["excluded"] and not r["veto"] and r["green"]]
    return out[:n] if n else out


def apply_taste(profile, taste):
    """등록된 취향을 프로필에 얹는다.

    이번 요청이 항상 우선이므로, 요청에 이미 들어 있는 축은 건드리지 않는다.
    필터가 아니라 가중치로 작동해 후보가 사라지지 않게 한다.
    """
    p = {k: (dict(v) if isinstance(v, dict) else list(v) if isinstance(v, list) else v)
         for k, v in profile.items()}
    for item in list(taste.get("like", [])) + list(taste.get("dislike", [])):
        eff = item.get("effect") or {}
        for ax, lv in (eff.get("prefer") or {}).items():
            if ax not in p["prefer"] and ax not in p["must"] and ax not in p["avoid"]:
                p["prefer"][ax] = lv
        for t in eff.get("tags") or []:
            if t not in p["tags"]:
                p["tags"].append(t)
        for w in eff.get("warnings") or []:
            if w not in p["avoid_warnings"]:
                p["avoid_warnings"].append(w)
    return p


def run_search(profile, query=""):
    if st.session_state.get("use_taste", True):
        profile = apply_taste(profile, st.session_state.taste)
    st.session_state.eff_profile = profile
    ranked = rank(profile)
    top = picks_of(ranked, 3)

    def _exp(r):
        try:
            return explain(r, profile)
        except Exception:
            return None

    # 카드 설명 3개는 서로 독립이라 동시에 만든다. 하나씩 기다리면 LLM 호출 시간이 그대로 쌓인다.
    with ThreadPoolExecutor(max_workers=3) as ex:
        exps = list(ex.map(_exp, top))
    for r, e in zip(top, exps):
        r["explain"] = e
        if query:
            try:
                r["rag"] = rag_search(query, r["appid"], k=3)
            except Exception:
                r["rag"] = []
    st.session_state.results = ranked


def _dedup(items, exclude=()):
    out, seen = [], set(exclude)
    for x in items:
        if not x["label"] or x["label"] in seen:
            continue
        seen.add(x["label"])
        out.append(x)
    return out


def taste_candidates(profile):
    """이번 요청에서 취향으로 등록할 만한 항목.

    화면에 보일 문구(label)와 나중에 매칭에 쓸 축(effect)을 함께 만든다.
    문구만 저장하면 되돌릴 수가 없어서 추천에 반영할 수 없다.
    """
    like, dislike = [], []

    def put(axis, level, avoid=False):
        hi, lo = TASTE_WORD.get(axis, (SHORT.get(axis, axis), SHORT.get(axis, axis)))
        if avoid:
            if level == "높음":
                dislike.append({"label": hi, "effect": {"prefer": {axis: "낮음"}}})
            else:
                like.append({"label": lo, "effect": {"prefer": {axis: "높음"}}})
        elif level == "높음":
            like.append({"label": hi, "effect": {"prefer": {axis: "높음"}}})
        elif level == "낮음":
            dislike.append({"label": lo, "effect": {"prefer": {axis: "낮음"}}})

    for a, l in list(profile["must"].items()) + list(profile["prefer"].items()):
        put(a, l)
    for a, l in profile["avoid"].items():
        put(a, l, avoid=True)
    for t in profile["tags"]:
        like.append({"label": SHORT.get(t, t), "effect": {"tags": [t]}})
    for w in profile["avoid_warnings"]:
        dislike.append({"label": SHORT.get(w, w), "effect": {"warnings": [w]}})
    for k, v in profile["struct"].items():
        if k == "solo":
            dislike.append({"label": "함께해야 하는 게임", "effect": {"prefer": {"소셜 의존": "낮음"}}})
        elif k == "coop":
            like.append({"label": "함께하는 게임", "effect": {"prefer": {"소셜 의존": "높음"}}})
        elif k == "time_budget":
            like.append({"label": f"한 번에 {v}분 안에 끝나는 게임",
                         "effect": {"prefer": {"플레이 호흡": "낮음"}}})
        elif k == "finish_hours":
            like.append({"label": f"{v}시간 안에 끝나는 게임", "effect": {}})
        elif k == "activities":
            like.append({"label": "활동 " + "·".join(v), "effect": {}})

    seen = {x["label"] for x in st.session_state.taste["like"] + st.session_state.taste["dislike"]}
    like = _dedup(like, seen)
    dislike = _dedup(dislike, seen | {x["label"] for x in like})
    return like, dislike


def build_rows(r):
    lights = {L["axis"]: L for L in r["lights"]}
    mapped = {STRUCT_TO_AXIS[L["axis"]]: L for L in r["lights"]
              if L["kind"] == "struct" and L["axis"] in STRUCT_TO_AXIS}
    main, other, used = [], [], set()
    for key, name, texts in AXIS10:
        L = lights.get(key) or mapped.get(key)
        level = r.get("items", {}).get(key, {}).get("level")
        if L:
            used.add(L["axis"])
            main.append({"sig": L["sig"], "name": name, "desc": ""})
        else:
            other.append({"sig": "N" if level in texts else "W", "name": name,
                          "desc": texts.get(level, "근거 부족")})
    extra = [{"sig": L["sig"], "name": SHORT.get(L["axis"], L["axis"]), "desc": ""}
             for L in r["lights"] if L["axis"] not in used]
    return main + extra, other


def rows_html(rows, strong):
    w = "600" if strong else "400"
    op = "" if strong else "opacity:0.5;"
    out = []
    for x in rows:
        tail = (f'<span style="font-weight:{w}">{x["desc"]}</span>' if x["desc"] else "")
        out.append(f'<div class="pg-row" style="{op}"><span>{EMO[x["sig"]]}</span>'
                   f'<span class="pg-k" style="font-weight:{w}">{x["name"]}</span>{tail}</div>')
    return "".join(out)


def detail(r):
    hits = r.get("rag") or []
    if hits:
        st.markdown("**실제 리뷰**")
        for _s, expr, _t, pol in hits:
            st.markdown(f"{'👍' if pol == '긍정' else '👎' if pol == '부정' else '💬'} {expr}")
        st.write("")
    lines = []
    for key, name, _ in AXIS10:
        ev = r.get("items", {}).get(key, {}).get("evidence", [])[:1]
        if ev:
            lines.append(f"**{name}** {ev[0]}")
    for t in lines[:4]:
        st.markdown(t)
    if lines:
        st.write("")
    m, s = r.get("meta"), r.get("structure")
    bits = []
    if m:
        bits = [m.get("price") or "가격 정보 없음"] + (m.get("genres") or [])[:3]
    if s and s.get("modes"):
        bits.append("·".join(sorted(s["modes"])))
    if bits:
        st.caption(" · ".join(str(b) for b in bits))
    ex = r.get("explain")
    if (ex and ex.caution) or r["cautions"]:
        st.markdown("**⚠️ 주의점**")
        st.markdown((ex.caution if ex and ex.caution else
                     "리뷰에서 " + ", ".join(SHORT.get(c, c) for c in r["cautions"]) + " 관련 불만이 많았어요."))
    if r["must_unknown"]:
        st.caption("확인이 더 필요한 조건: " + ", ".join(SHORT.get(x, x) for x in r["must_unknown"]))


def fav_button(appid, key):
    fav = appid in st.session_state.favorites
    try:
        clicked = st.button("★" if fav else "☆", key=key, help="내 취향에 담기", type="tertiary")
    except Exception:
        clicked = st.button("★" if fav else "☆", key=key, help="내 취향에 담기")
    if clicked:
        st.session_state.favorites ^= {appid}
        _save(FAV_PATH, sorted(st.session_state.favorites))
        st.rerun()


def card(i, r, prefix="rec"):
    main, other = build_rows(r)
    asked = len(r["lights"])
    good = sum(1 for L in r["lights"] if L["sig"] == "G")
    ratio = good / asked if asked else 0
    bar = "#4CAF50" if ratio >= 0.8 else ("#E0A020" if ratio >= 0.5 else "#E24B4A")
    appid = str(r["appid"])

    with st.container(border=True):
        img = (r.get("meta") or {}).get("header_image")
        if img:
            try:
                st.image(img, use_container_width=True)
            except TypeError:
                st.image(img, use_column_width=True)
        c1, c2 = st.columns([6, 1])
        c1.markdown(f"#### {r['game']}")
        with c2:
            fav_button(appid, f"{prefix}_fav_{appid}")
        if asked:
            st.markdown(
                f'<div style="display:flex;align-items:center;gap:9px;margin:2px 0 12px">'
                f'<div style="flex:1;height:8px;border-radius:5px;background:#EEEAF8;overflow:hidden">'
                f'<div style="width:{ratio * 100:.0f}%;height:100%;background:{bar};border-radius:5px"></div></div>'
                f'<span style="font-size:12px;color:#8C88A6;white-space:nowrap">{good}/{asked} 충족</span>'
                f'</div>', unsafe_allow_html=True)
        ex = r.get("explain")
        if ex and ex.reason:
            st.markdown(f'<div class="pg-desc">{ex.reason}</div>', unsafe_allow_html=True)
        st.markdown("**요구사항**")
        st.markdown(f'<div class="pg-req">{rows_html(main, True)}'
                    f'<div class="pg-legend">🟢 일치　🟡 보통　🔴 불일치　⚪ 근거 부족</div></div>',
                    unsafe_allow_html=True)
        with st.expander("기타 특징"):
            st.markdown('<div class="pg-legend">⚫ 참고 (요청하지 않은 항목)</div>', unsafe_allow_html=True)
            st.markdown(rows_html(other, False), unsafe_allow_html=True)
        with st.expander("자세히 보기"):
            detail(r)
        st.markdown(f'<a class="pg-steam" href="https://store.steampowered.com/app/{appid}" '
                    f'target="_blank">Steam 스토어에서 보기</a>', unsafe_allow_html=True)


def conditions_chips(p, base=None):
    """조건 칩. base(이번 요청)에 없고 p에만 있는 항목은 등록된 취향에서 온 것이라 다르게 칠한다."""
    base = base or p
    want, avoid, taste = [], [], []

    def tag(axis):
        return axis not in base["prefer"] and axis not in base["must"] and axis not in base["avoid"]

    for k, v in p["struct"].items():
        want.append({"solo": "혼자서 가능", "coop": "함께 가능"}.get(k)
                    or (f"한 번에 {v}분" if k == "time_budget" else
                        f"엔딩까지 {v}시간 이내" if k == "finish_hours" else
                        f"{v} 진행" if k == "progress" else "활동 " + "·".join(v)))
    for a, l in list(p["must"].items()) + [(a, l) for a, l in p["prefer"].items() if a not in p["must"]]:
        txt = f"{SHORT.get(a, a)} {l}" if l != "낮음" else SHORT.get(a, a)
        (taste if tag(a) else (want if l != "낮음" else avoid)).append(txt)
    for t in p["tags"]:
        (taste if t not in base["tags"] else want).append(SHORT.get(t, t))
    avoid += [f"{SHORT.get(a, a)} {l}" for a, l in p["avoid"].items()]
    for w in p["avoid_warnings"]:
        (taste if w not in base["avoid_warnings"] else avoid).append(SHORT.get(w, w))
    html = "".join(f"<b>{x}</b>" for x in dict.fromkeys(want))
    html += "".join(f'<b class="no">{x} 피하기</b>' for x in dict.fromkeys(avoid))
    html += "".join(f'<b class="taste">♡ {x}</b>' for x in dict.fromkeys(taste))
    return f'<div class="pg-chips">{html}</div>' if html else ""


def drop_condition(profile, label):
    p = {k: (dict(v) if isinstance(v, dict) else list(v) if isinstance(v, list) else v) for k, v in profile.items()}
    label = MISMATCH_PARENT.get(label, label)
    if label in STRUCT_KEY:
        p["struct"].pop(STRUCT_KEY[label], None)
        return p
    if label in p["must"]:
        lv = p["must"].pop(label)
        p["must_op"].pop(label, None)
        if p["prefer"].get(label) == lv:
            del p["prefer"][label]
        return p
    if label in p["must_avoid_warnings"]:
        p["must_avoid_warnings"].remove(label)
        if label in p["avoid_warnings"]:
            p["avoid_warnings"].remove(label)
        return p
    # 선호 축·태그·주의점도 뺄 수 있게 한다 (요청과 반대로 걸러진 조건이 여기 들어온다)
    p["prefer"].pop(label, None)
    p["avoid"].pop(label, None)
    if label in p["avoid_warnings"]:
        p["avoid_warnings"].remove(label)
    if label in p["tags"]:
        p["tags"].remove(label)
    return p


def blocking_labels(r):
    """이 게임이 후보에서 빠진 이유가 된 조건 이름들."""
    labs = {e.split(":")[0].strip() for e in r["excluded"]}
    labs |= {MISMATCH_PARENT.get(a, a) for a in r["mismatch"]} | set(r["veto"])
    return labs


init()

if not st.session_state.sb_open:
    st.markdown(SIDEBAR_FOLDED, unsafe_allow_html=True)

if st.session_state.get("pending_drop"):
    _label = st.session_state.pop("pending_drop")
    try:
        st.session_state.profile = drop_condition(st.session_state.profile, _label)
        with st.spinner("다시 찾는 중..."):
            run_search(st.session_state.profile, st.session_state.get("last_query", ""))
    except Exception as e:
        st.session_state.messages.append({"role": "assistant", "content": f"오류가 발생했어요: {e}"})

if st.session_state.get("pending_hist") is not None:
    h = st.session_state.pop("pending_hist")
    st.session_state.profile = h["profile"]
    st.session_state.last_query = h["query"]
    with st.spinner("다시 찾는 중..."):
        run_search(h["profile"], h["query"])
    st.session_state.page = "rec"
    st.rerun()

with st.sidebar:
    # 접기·펼치기 토글. 접어도 이 버튼이 들어 있는 56px 띠는 남는다.
    st.markdown('<div id="sbt"></div>', unsafe_allow_html=True)
    with st.container():
        if st.button("«" if st.session_state.sb_open else "»", key="sb_toggle",
                     use_container_width=True, help="사이드바 접기 / 펼치기"):
            st.session_state.sb_open = not st.session_state.sb_open
            st.rerun()

    if st.session_state.sb_open:
        if LOGO.exists():
            st.image(str(LOGO), use_container_width=True)
        else:
            st.markdown("### 플레이게이트")
        st.write("")
        if st.button("＋  새로운 탐색", use_container_width=True, type="primary"):
            hist, fav, taste = st.session_state.history, st.session_state.favorites, st.session_state.taste
            reset()
            st.session_state.history, st.session_state.favorites, st.session_state.taste = hist, fav, taste
            st.rerun()
        _n = len(st.session_state.taste["like"]) + len(st.session_state.taste["dislike"])
        _use = st.checkbox(f"내 취향 반영 ({_n})", value=True, key="use_taste",
                           help="등록한 좋아하는·피하고 싶은 요소를 추천 점수에 함께 반영합니다")
        if st.session_state.get("_use_prev") not in (None, _use) and st.session_state.get("results") is not None:
            st.session_state._use_prev = _use
            with st.spinner("다시 찾는 중..."):
                run_search(st.session_state.profile, st.session_state.get("last_query", ""))
            st.rerun()
        st.session_state._use_prev = _use
        st.write("")
        st.markdown('<div id="recent"></div>', unsafe_allow_html=True)
        with st.container():
            st.markdown("<div style='text-align:center;font-weight:700;color:#241F47;"
                        "padding-bottom:4px'>최근 탐색</div>", unsafe_allow_html=True)
            if st.session_state.history:
                for i, h in enumerate(reversed(st.session_state.history[-10:])):
                    if st.button(h["query"][:20], key=f"hist_{i}", use_container_width=True):
                        st.session_state.pending_hist = h
                        st.rerun()
            else:
                st.caption("아직 없어요")

with st.container():
    nav = st.columns([1, 1, 1, 5])
    nav[3].markdown('<div id="pgnav"></div>', unsafe_allow_html=True)
    PAGES = [("chat", "🎮 게임 탐색"), ("rec", "✦ 추천 게임"), ("fav", "♡ 내 취향")]
    for col, (key, label) in zip(nav, PAGES):
        if col.button(label, key=f"nav_{key}", use_container_width=True,
                      type=("primary" if st.session_state.page == key else "secondary")):
            st.session_state.page = key
            st.rerun()

if st.session_state.page == "chat":
    avatar = str(MARK) if MARK.exists() else None
    if not st.session_state.messages:
        hero("AI 게임 탐색", "게임 취향을<br>자유롭게 적어주세요!",
             "장르를 몰라도 괜찮아요. 원하는 플레이를 말해 주세요.")
        st.markdown('<div class="pg-sec">✦ 이렇게 시작해 보세요</div>', unsafe_allow_html=True)
        st.markdown('<div id="starter"></div>', unsafe_allow_html=True)
        with st.container():
            cols = st.columns(3)
            for col, (icon, label, query) in zip(cols, STARTERS):
                if col.button(f"{icon}　{label}", key=f"st_{label}", use_container_width=True):
                    st.session_state.pending = query
                    st.rerun()
        st.write("")
    else:
        for m in st.session_state.messages:
            if m["role"] == "user":
                st.markdown(f'<div class="pg-me"><span>{m["content"]}</span></div>', unsafe_allow_html=True)
            else:
                c = st.columns([1, 18])
                with c[0]:
                    if avatar:
                        st.image(avatar, width=32)
                    else:
                        st.markdown("🎮")
                c[1].markdown(f'<div class="pg-bot"><div class="b">{m["content"]}</div></div>',
                              unsafe_allow_html=True)

    if st.session_state.options:
        cols = st.columns(len(st.session_state.options))
        for i, (col, opt) in enumerate(zip(cols, st.session_state.options)):
            if col.button(opt, key=f"opt_{len(st.session_state.messages)}_{i}", use_container_width=True):
                st.session_state.pending = opt
                st.rerun()

    if st.session_state.taste_offer:
        likes, dislikes = st.session_state.taste_offer
        lmap = {x["label"]: x for x in likes}
        dmap = {x["label"]: x for x in dislikes}
        with st.container(border=True):
            st.markdown("**이번 조건을 내 취향으로 등록할까요?**")
            picked_l = st.multiselect("좋아하는 요소", list(lmap), default=list(lmap), key="tl")
            picked_d = st.multiselect("피하고 싶은 요소", list(dmap), default=list(dmap), key="td")
            a, b = st.columns(2)
            if a.button("등록하고 추천 보기", type="primary", use_container_width=True):
                t = st.session_state.taste
                have_l = {x["label"] for x in t["like"]}
                have_d = {x["label"] for x in t["dislike"]}
                t["like"] += [lmap[x] for x in picked_l if x not in have_l]
                t["dislike"] += [dmap[x] for x in picked_d if x not in have_d]
                _save(TASTE_PATH, t)
                st.session_state.taste_offer = []
                st.session_state.page = "rec"
                st.rerun()
            if b.button("건너뛰고 추천 보기", use_container_width=True):
                st.session_state.taste_offer = []
                st.session_state.page = "rec"
                st.rerun()

    text = st.chat_input("원하는 게임이나 답변을 입력해 주세요")
    if text is None and st.session_state.get("pending"):
        text = st.session_state.pop("pending")

    if text:
        history = list(st.session_state.messages)
        st.session_state.messages.append({"role": "user", "content": text})
        st.session_state.options = []
        go_rec = False
        try:
            with st.spinner("해석 중..."):
                parsed = analyze(text, history, st.session_state.profile, st.session_state.asked,
                                 st.session_state.get("asked_topics", set()),
                                 st.session_state.get("answering", False))
            st.session_state.answering = False
            if getattr(parsed, "reset_profile", False):
                st.session_state.asked = 0
            profile = to_profile(parsed)
            st.session_state.profile = profile
            has_condition = any(profile[k] for k in
                                ("prefer", "avoid", "must", "avoid_warnings", "must_avoid_warnings", "tags", "struct"))

            if parsed.needs_clarification and st.session_state.asked < MAX_ASK:
                st.session_state.asked += 1
                st.session_state.answering = True
                if getattr(parsed, "topic", ""):
                    st.session_state.setdefault("asked_topics", set()).add(parsed.topic)
                st.session_state.options = parsed.options
                st.session_state.results = None
                reply = parsed.question
            elif not has_condition:
                st.session_state.results = None
                reply = "원하는 게임의 느낌을 조금만 더 알려 주세요."
            else:
                st.session_state.last_query = text
                with st.spinner("후보를 찾는 중..."):
                    run_search(profile, text)
                st.session_state.history.append({"query": text, "profile": profile})
                cands = taste_candidates(profile)
                st.session_state.taste_offer = list(cands) if any(cands) else []
                reply = ("취향을 반영해 후보를 정리했어요. 아래에서 취향 등록을 확인해 주세요."
                         if st.session_state.taste_offer else "취향을 반영해 후보를 정리했어요.")
                go_rec = True
        except Exception as e:
            reply = f"오류가 발생했어요: {e}"

        st.session_state.messages.append({"role": "assistant", "content": reply})
        if go_rec and not st.session_state.taste_offer:
            st.session_state.page = "rec"
        st.rerun()

elif st.session_state.page == "rec":
    rows = st.session_state.results
    if rows is None:
        hero("추천 결과", "아직 추천 결과가 없어요", "게임 탐색에서 원하는 느낌을 적어 주세요.")
    else:
        hero("추천 결과", "취향에 맞는 게임을 찾았어요", "마음에 드는 조건과 주의점을 비교해 보세요.")
        chips = conditions_chips(st.session_state.get("eff_profile") or st.session_state.profile,
                                 st.session_state.profile)
        if chips:
            st.markdown(chips, unsafe_allow_html=True)
        kept = picks_of(rows)
        if kept:
            shown = kept[:3]
            if len(kept) < 3:
                st.info(f"요청에 맞는 게임은 {len(kept)}개예요. 나머지는 요청과 반대로 확인돼서 넣지 않았어요.")
            elif all(not any(L["sig"] == "G" for L in r["lights"]) for r in shown):
                st.info("요청하신 조건에 꼭 맞는 게임이 아직 없어서, 가까운 순서로 보여 드려요.")
            cols = st.columns(len(shown))
            for i, (col, r) in enumerate(zip(cols, shown), 1):
                with col:
                    card(i, r)
            later = [r for r in kept[3:] if r["score"] >= 0][:5]
            if later:
                st.caption("이 밖에 조건에 맞는 후순위 후보: " + ", ".join(r["game"] for r in later))
        else:
            if any(not r["excluded"] for r in rows):
                st.write("요청하신 조건을 확인할 근거가 부족해요. 조건을 바꿔 다시 찾아보시거나, 아래에서 하나를 빼고 볼 수 있어요.")
            else:
                st.write("조건을 모두 만족하는 게임이 없어요. 아래 조건 중 하나를 빼고 다시 볼 수 있어요.")
            single = Counter()
            for r in rows:
                labs = blocking_labels(r)
                if len(labs) == 1:
                    single[next(iter(labs))] += 1
            only_one = bool(single)
            if not single:
                for r in rows:
                    for lab in blocking_labels(r):
                        single[lab] += 1
            for label, n in single.most_common(3):
                if st.button(f"'{SHORT.get(label, label)}' 조건 빼고 보기 (후보 {n}개)" if only_one
                             else f"'{SHORT.get(label, label)}' 조건 빼고 보기", key=f"drop_{label}"):
                    st.session_state.pending_drop = label
                    st.rerun()

else:
    hero("취향 프로필", "내 취향", "좋아하는 요소와 저장한 게임을 한곳에서 관리해요.")
    t = st.session_state.taste
    with st.container(border=True):
        st.markdown("### 좋아하는 요소")
        st.caption("여기 등록한 요소는 사이드바의 '내 취향 반영'이 켜져 있을 때 추천 점수에 함께 들어갑니다.")
        if not t["like"]:
            st.caption("아직 등록한 요소가 없어요.")
        for chunk in [t["like"][i:i + 3] for i in range(0, len(t["like"]), 3)]:
            cols = st.columns(3)
            for col, item in zip(cols, chunk):
                with col:
                    a, b = st.columns([5, 1])
                    a.markdown(f'<div class="pg-tchip">{item["label"]}</div>', unsafe_allow_html=True)
                    if b.button("✕", key=f"tt_like_{item['label']}", help="제외하기"):
                        t["like"] = [x for x in t["like"] if x["label"] != item["label"]]
                        _save(TASTE_PATH, t)
                        st.rerun()
        if t["dislike"]:
            st.write("")
            st.markdown("### 피하고 싶은 요소")
            for chunk in [t["dislike"][i:i + 3] for i in range(0, len(t["dislike"]), 3)]:
                cols = st.columns(3)
                for col, item in zip(cols, chunk):
                    with col:
                        a, b = st.columns([5, 1])
                        a.markdown(f'<div class="pg-tchip no">{item["label"]}</div>', unsafe_allow_html=True)
                        if b.button("✕", key=f"tt_dis_{item['label']}", help="제외하기"):
                            t["dislike"] = [x for x in t["dislike"] if x["label"] != item["label"]]
                            _save(TASTE_PATH, t)
                            st.rerun()
    st.write("")
    favs = st.session_state.favorites
    st.markdown(f'<div class="pg-sec">취향 게임　<span style="background:#EDE7FB;color:#4A35B8;'
                f'font-size:14px;padding:5px 14px;border-radius:999px">{len(favs)}개</span></div>',
                unsafe_allow_html=True)
    if not favs:
        st.caption("아직 담은 게임이 없어요. 추천 카드의 ☆ 버튼을 눌러 담아 보세요.")
    else:
        games = {str(g["appid"]): g for g in load_profiles()}
        picks = [games[a] for a in sorted(favs) if a in games]
        for chunk in [picks[i:i + 3] for i in range(0, len(picks), 3)]:
            cols = st.columns(3)
            for col, g in zip(cols, chunk):
                with col:
                    with st.container(border=True):
                        img = (g.get("meta") or {}).get("header_image")
                        if img:
                            try:
                                st.image(img, use_container_width=True)
                            except TypeError:
                                st.image(img, use_column_width=True)
                        c1, c2 = st.columns([6, 1])
                        c1.markdown(f"#### {g['game']}")
                        with c2:
                            fav_button(str(g["appid"]), f"unfav_{g['appid']}")
                        m = g.get("meta") or {}
                        st.caption(" · ".join([m.get("price") or "가격 정보 없음"] + (m.get("genres") or [])[:3]))
                        st.markdown(f'<a class="pg-steam" href="https://store.steampowered.com/app/{g["appid"]}" '
                                    f'target="_blank">Steam 스토어에서 보기</a>', unsafe_allow_html=True)