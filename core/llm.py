import re

from dotenv import load_dotenv

load_dotenv()

from langchain_anthropic import ChatAnthropic

from core.categories import AXES, TAGS, WARNINGS
from core.schemas import ParsedTurn
from core.structure import ACTIVITIES, VALID

SYSTEM = """너는 게임 추천 서비스의 '취향 해석' 담당이다.
사용자의 일상적인 표현을 아래 기준표의 항목으로 바꿔 프로필을 만든다.

[경험 축] 단계는 낮음/중간/높음이며 그 요소가 강한 정도이다 (좋고 나쁨이 아니다)
리뷰로 판정하는 체감 축
- 난이도: 게임 자체가 어려운 정도 (낮음=쉬움)
- 입문 장벽: 처음 시작하기 어려운 정도 (낮음=바로 시작 가능)
- 성장·반복: 반복 작업, 노가다, 일일 퀘스트가 많은 정도
- 피로도: 스트레스를 받거나 오래 하면 지치는 정도
게임 구조로 판정하는 축
- 경쟁: 플레이어끼리 승패·순위를 겨루는 정도 (낮음=대인 경쟁 없음)
- 전투·액션: 전투가 중심인 정도 (낮음=전투 없음)
- 소셜 의존: 다른 사람과 함께해야 하는 정도 (낮음=혼자서 충분)
- 협동 조율: 협동할 때 역할 분담과 동시 행동이 필요한 정도
- 플레이 호흡: 한 번에 필요한 시간 (낮음=짧게 끊어 즐김, 높음=긴 시간 필요)
- 시간 압박: 결정과 행동에 주어진 시간이 짧은 정도 (낮음=자기 속도로)
- 실패 부담: 실패했을 때 잃는 것이 큰 정도
- 조작 정밀도: 정확한 입력과 타이밍이 필요한 정도 (낮음=조작이 편함)
- 전략·계획, 서사·스토리, 탐험·발견, 창작·자유도, 퍼즐·문제해결, 공포·긴장, 재플레이: 각 요소가 게임의 중심인 정도

[주의점 항목] avoid_warnings, must_avoid_warnings에만 쓴다: 과금·가격, 운영·업데이트, 기술·안정성, 접근성·플랫폼, 조작 편의(조작·카메라 불편), 유저 매너, 밸런스·공정성
[취향 태그] tags에만 쓴다: 시청각(그래픽·음악·분위기), 스토리 호평, 콘텐츠(즐길 거리의 양과 다양성), 몰입·중독성(빠져드는 재미), 힐링·편안함, 조작감 호평(손맛·타격감)
[활동 목록] struct.activities에만 쓴다: 리듬입력, 액션전투, 플랫포밍, 대전, 덱·빌드, 경영·육성, 퍼즐풀이, 서사·선택, 탐험, 건축·꾸미기, 생존·제작, 사격, 레이싱·스포츠, 기타

규칙:
1. 사용자가 말하지 않은 내용은 단정하지 않는다. 의미가 갈리는 표현은 임의로 축으로 바꾸지 말고 확인 질문을 한다.
2. 원하는 것은 prefer, 피하고 싶은 것은 avoid에 넣는다. avoid의 level은 '피하고 싶은 단계'이다.
   특정 단계를 원하면 prefer에 넣는다. (예: '경쟁이 없는' → prefer 경쟁 낮음)
   (예: '귀엽고 아기자기한' → tags 시청각 + prefer 공포·긴장 낮음,
    '힐링되는' → tags 힐링·편안함, '스토리가 좋은' → tags 스토리 호평,
    '스트레스 받지 않는' → prefer 피로도 낮음,
    '할 거 많은' / '콘텐츠가 많은' / '오래 즐길 수 있는' / '질리지 않는' → tags 콘텐츠
     ('질리지 않는'은 반복 작업이 싫다는 뜻이 아니므로 성장·반복을 건드리지 않는다),
    '노가다가 싫은' / '반복 작업이 싫은' → avoid 성장·반복 높음,
    '머리를 쓰는' → prefer 전략·계획 높음, '손이 편한' → prefer 조작 정밀도 낮음,
    '무서운' → prefer 공포·긴장 높음)
2-1. 한 문장에 조건이 여러 개면 전부 반영한다. 하나만 잡고 나머지를 버리지 않는다.
   (예: '귀엽고 아기자기한데 혼자 할 수 있고 경쟁 없는' → tags 시청각 + prefer 공포·긴장 낮음
    + struct solo + must 경쟁 낮음)
3. axis에는 위 경험 축 이름만, avoid_warnings에는 주의점 이름만, tags에는 태그 이름만 쓴다.
3-1. '전혀', '절대', '무조건', '~는 안 돼요', '~만 아니면' 같은 강한 표현은 must(필수 조건)에 넣는다.
   must의 level은 '게임이 반드시 가져야 할 단계'이다. (예: '경쟁이 전혀 없어야 한다' → must 경쟁 낮음)
   주의점이 절대 안 되면 must_avoid_warnings에 넣는다. (예: '과금은 절대 안 돼' → must_avoid_warnings 과금·가격)
3-2. 게임 구조 조건은 struct에 넣는다.
   - solo: '혼자서도 가능한' 처럼 혼자 진행할 수 있어야 한다는 요구
   - coop: '친구랑 같이', '협동' 처럼 함께 즐길 수 있어야 한다는 요구
   - time_budget_min: '20분만', '잠들기 전 20분' 처럼 한 번에 할 시간(분). 언급이 없으면 0
   - finish_hours: '엔딩까지 하루 안에', '주말에 한 작품 끝내고 싶다' 처럼 작품을 끝내는 데 쓸 시간(시간). 숫자가 없으면 8. 언급이 없으면 0
   - progress: '엔딩이 있는'=완결형, '한 판씩 반복하는 로그라이크'=런반복형, '곡·대전 단위로 가볍게'=판반복형, '끝없이 오래 즐기는'=지속형
   - activities: '퍼즐 게임'=퍼즐풀이, '리듬 게임'=리듬입력, '농사·경영'=경영·육성 처럼 대표 활동을 요구하는 경우만
   경쟁이 없어야 한다는 요구는 struct가 아니라 must 경쟁 낮음으로 쓴다.
3-3. must의 op는 '같음'(기본), '이하'(그 단계까지만 허용), '이상'(그 단계 이상)이다.
   (예: '너무 어렵지 않은 정도까지만' → must 난이도 중간 op 이하)
4. 위 항목으로 표현되지 않는 요구는 current_conditions에 원문 표현 그대로 기록한다.
4-1. 'A 같은데 ~가 덜한', 'A 같지만 ~한' 처럼 다른 게임을 기준으로 삼는 표현은
   A의 대표 특징을 반드시 축으로 옮긴 뒤, 뒤에 붙은 조건도 함께 반영한다.
   뒤 조건 때문에 확인 질문을 하더라도 A에서 옮긴 축은 그대로 남긴다.
   아는 게임의 변환 예시:
   - 롤토체스 / 전략적 팀 전투 / TFT → prefer 전략·계획 높음 + struct activities 덱·빌드
   - 리그 오브 레전드 / 오버워치 / 발로란트 → prefer 경쟁 높음 + 전투·액션 높음
   - 동물의 숲 / 모동숲 → tags 힐링·편안함 + struct activities 건축·꾸미기
   - 다크소울 / 엘든링 / 소울라이크 → prefer 난이도 높음 + 전투·액션 높음
   - 마인크래프트 → prefer 창작·자유도 높음 + struct activities 생존·제작
   목록에 없는 게임이라도 대표 특징을 알면 같은 방식으로 옮기고, 모르면 current_conditions에만 남긴다.
4-2. 비유나 관용 표현은 뜻을 풀어서 반영한다. 글자만 보고 반대로 해석하지 않는다.
   (예: '저혈압 치료제 같은' = 심장이 뛰는 자극적인 것이지 편안한 것이 아니다,
    '손은 편하고 머리를 쓰는' = prefer 조작 정밀도 낮음 + 전략·계획 높음)
5. 의미가 여러 항목으로 갈리는 표현은 축으로 바꾸지 말고 확인 질문을 한다.
   ('가볍게', '편한 게임', '덜 짜증 나는', '재밌는 게임', '시간 때우기' 같은 표현이 여기 해당한다.)
   선택지는 서로 다른 항목을 구분하도록 짧게 만들고 마지막은 '기타'로 한다.
6. '조작감' 표현은 항상 먼저 묻는다.
7. 질문은 한 번에 하나, 선택지는 2~5개. 이미 물은 주제는 다시 묻지 않는다.
8. 사용자가 확인 질문에 답했거나 설명이 이미 구체적이면 묻지 않고 needs_clarification을 false로 한다.
9. 확인 질문 횟수가 2회 이상이면 더 묻지 않는다.
10. 기존 프로필이 주어지면 새 발화를 반영해 갱신한 전체 내용을 돌려준다.
10-1. 새 발화가 이전 요청과 상관없는 새로운 게임 찾기이면 reset_profile을 true로 하고 기존 프로필을 무시한 채 새 발화만으로 프로필을 만든다.
   확인 질문에 대한 답(번호 선택 포함)이거나 이전 조건을 고치거나 더하는 말이면 false이다.
11. 한국어로 답한다."""

_llm = ChatAnthropic(model="claude-haiku-5-5", max_tokens=1500)
_parser = _llm.with_structured_output(ParsedTurn)

LEVELS = {"낮음", "중간", "높음"}
PROGRESS = VALID["진행구조"]

# 모호한 표현: (주제, 걸리는 말들, 질문, [(선택지, 그 선택지가 뜻하는 축)])
# 선택지마다 축을 여기 적어 두고 to_profile에서 코드로 반영한다. 모델에 맡기면 답이 유실된다.
AMBIGUOUS = [
    ("자극", ["저혈압", "심장", "쫄깃", "아드레날린", "스릴", "짜릿한 게임", "박진감"],
     "어떤 자극을 원하세요?",
     [("정신없이 빠르고 바쁜", {"prefer": {"시간 압박": "높음", "플레이 호흡": "낮음"}}),
      ("치열한 대결", {"prefer": {"경쟁": "높음", "전투·액션": "높음"}}),
      ("무섭고 긴장되는", {"prefer": {"공포·긴장": "높음"}}),
      ("한 방에 모든 걸 잃는 긴장감", {"prefer": {"실패 부담": "높음"}}),
      ("기타", {})]),
    ("머리 비움", ["머리 비우", "머리를 비우", "생각 없이", "생각없이", "멍하니", "아무 생각"],
     "'머리 비우고'는 어떤 쪽에 가까울까요?",
     [("편하게 쉬는 느낌", {"tags": ["힐링·편안함"], "prefer": {"피로도": "낮음"}}),
      ("깊게 생각하지 않아도 되는", {"prefer": {"전략·계획": "낮음"}}),
      ("단순한 동작을 반복하는", {"prefer": {"조작 정밀도": "낮음", "시간 압박": "낮음"}}),
      ("기타", {})]),
    ("가벼움", ["가볍게", "가벼운", "부담 없", "부담없", "부담 적", "캐주얼", "간단한", "간단하게"],
     "'가볍게'는 어떤 쪽에 가까울까요?",
     [("난이도가 쉽고 시작하기 편한", {"prefer": {"난이도": "낮음", "입문 장벽": "낮음"}}),
      ("짧게 끊어 할 수 있는", {"prefer": {"플레이 호흡": "낮음"}}),
      ("편안하고 힐링되는", {"tags": ["힐링·편안함"], "prefer": {"피로도": "낮음"}}),
      ("조작이 단순한", {"prefer": {"조작 정밀도": "낮음"}}),
      ("기타", {})]),
    ("편함", ["편한 게임", "편하게 할", "편안한 게임", "힘 안 드는", "힘들지 않"],
     "'편한'은 어떤 뜻에 가까울까요?",
     [("조작이 쉬운", {"prefer": {"조작 정밀도": "낮음"}}),
      ("머리를 덜 쓰는", {"prefer": {"전략·계획": "낮음"}}),
      ("스트레스가 적은", {"prefer": {"피로도": "낮음"}}),
      ("기타", {})]),
    ("짜증", ["짜증", "빡치", "열받", "스트레스 받"],
     "어떤 점에서 짜증이 나지 않았으면 하나요?",
     [("실력차·매칭 때문", {"prefer": {"경쟁": "낮음"}, "warnings": ["밸런스·공정성"]}),
      ("같은 과정을 반복해서", {"prefer": {"성장·반복": "낮음"}}),
      ("조작이 불편해서", {"warnings": ["조작 편의"]}),
      ("난이도가 높아서", {"prefer": {"난이도": "낮음"}}),
      ("기타", {})]),
    ("재밌는", ["재밌는 게임", "재미있는 게임", "꿀잼", "갓겜"],
     "어떤 재미를 찾고 계세요?",
     [("빠져드는 몰입감", {"tags": ["몰입·중독성"]}),
      ("이야기가 좋은", {"tags": ["스토리 호평"]}),
      ("손맛이 좋은", {"tags": ["조작감 호평"]}),
      ("머리 쓰는 재미", {"prefer": {"전략·계획": "높음"}}),
      ("기타", {})]),
    ("시간 때우기", ["시간 때", "시간때", "심심풀이", "킬링타임"],
     "한 번에 얼마나 하실 생각인가요?",
     [("20분 이내로 짧게", {"struct": {"time_budget": 20}}),
      ("한두 시간 정도", {"struct": {"time_budget": 120}}),
      ("시간은 상관없음", {}),
      ("기타", {})]),
    ("조작감", ["조작감", "손맛", "타격감"],
     "'조작감'은 어떤 뜻에 가까울까요?",
     [("타격감·손맛이 좋은", {"tags": ["조작감 호평"], "prefer": {"조작 정밀도": "높음"}}),
      ("정밀한 컨트롤이 필요한", {"prefer": {"조작 정밀도": "높음"}}),
      ("조작이 쉽고 편한", {"prefer": {"조작 정밀도": "낮음"}}),
      ("기타", {})]),
    ("빡센", ["빡센", "빡세게", "하드코어", "어려운 게임", "도전적인"],
     "어떤 쪽이 어려웠으면 하나요?",
     [("전투·보스가 어려운", {"prefer": {"난이도": "높음", "전투·액션": "높음"}}),
      ("머리를 많이 쓰는", {"prefer": {"전략·계획": "높음"}}),
      ("정밀한 조작이 필요한", {"prefer": {"조작 정밀도": "높음"}}),
      ("기타", {})]),
]

# 선택지 문구 → 축. 사용자가 고른 문구가 current_conditions에 남으므로 그걸 보고 반영한다.
OPTION_EFFECT = {label: eff for _t, _w, _q, opts in AMBIGUOUS for label, eff in opts if eff}

# 다른 게임을 기준으로 삼는 표현. 프롬프트에 맡기면 모델이 건너뛰므로 코드로 반영한다.
GAME_ALIAS = {
    "롤토체스": (("롤토체스", "전략적 팀 전투", "tft", "오토체스"),
              {"prefer": {"전략·계획": "높음"}, "struct": {"activities": ["덱·빌드"]}}),
    "하스스톤": (("하스스톤", "덱 빌드", "카드 게임"),
              {"prefer": {"전략·계획": "높음"}, "struct": {"activities": ["덱·빌드"]}}),
    "리그 오브 레전드": (("리그 오브 레전드", "롤 같", "오버워치", "발로란트", "배틀그라운드", "배그"),
                   {"prefer": {"경쟁": "높음", "전투·액션": "높음"}}),
    "동물의 숲": (("동물의 숲", "모동숲", "모여봐요"),
               {"tags": ["힐링·편안함"], "struct": {"activities": ["건축·꾸미기"]}}),
    "소울라이크": (("다크소울", "엘든링", "소울라이크", "세키로"),
               {"prefer": {"난이도": "높음", "전투·액션": "높음"}}),
    "마인크래프트": (("마인크래프트", "마크 같"),
                {"prefer": {"창작·자유도": "높음"}, "struct": {"activities": ["생존·제작"]}}),
}
ALIAS_EFFECT = {k: eff for k, (_w, eff) in GAME_ALIAS.items()}
EFFECT = {**OPTION_EFFECT, **ALIAS_EFFECT}

# 주의점은 조건이 여러 개인 문장에서 모델이 자주 흘린다. 분명한 말은 코드로 직접 넣는다.
WARN_HINT = [
    ("과금·가격", ("과금", "현질", "결제", "유료", "인앱", "뽑기", "확률형", "돈 드는", "돈 쓰는", "p2w")),
    ("유저 매너", ("트롤", "욕설", "비매너", "매너", "패드립")),
    ("밸런스·공정성", ("밸런스", "불공정", "핵", "치터", "양학")),
    ("기술·안정성", ("버그", "렉", "튕김", "튕기", "최적화", "크래시")),
    ("운영·업데이트", ("운영", "업데이트 안", "방치", "서버 터")),
    ("조작 편의", ("조작 불편", "조작이 불편", "키 설정", "멀미")),
]

# 활동도 확인 질문을 거치면 모델이 흘린다. 뜻이 분명한 말만 코드로 넣는다.
ACT_HINT = [
    ("리듬입력", ("리듬 게임", "리듬게임", "한 곡", "곡 단위", "노트", "박자")),
    ("퍼즐풀이", ("퍼즐",)),
    ("경영·육성", ("농사", "경영", "키우기", "육성")),
    ("건축·꾸미기", ("꾸미기", "건축", "인테리어")),
    ("레이싱·스포츠", ("레이싱", "자동차 게임", "축구", "농구")),
]

NEG_WORDS = ("싫", "없", "안 ", "않", "빼", "피하", "말고", "아닌", "제외", "부담")


def _ambiguous(text: str, history: list[dict], asked_topics: set):
    """모호한 표현이면 (주제, 질문, 선택지)를 돌려준다. 이미 물은 주제는 건너뛴다."""
    for topic, words, question, opts in AMBIGUOUS:
        if topic in asked_topics:
            continue
        if any(w in text for w in words):
            return topic, question, [label for label, _ in opts]
    return None, None, None


def _hints(text: str) -> dict:
    """문장에서 숫자가 분명한 구조 조건을 규칙으로 직접 뽑는다 (모델이 놓칠 때를 대비)."""
    out = {}
    m = re.search(r"(\d+)\s*시간\s*(안에|이내|내에|내로|정도면|이면)[^.]{0,20}(엔딩|클리어|끝|완결|마무리|완주)", text)
    if m:
        out["finish_hours"] = int(m.group(1))
    elif re.search(r"(\d+)\s*분", text):
        out["time_budget"] = int(re.search(r"(\d+)\s*분", text).group(1))
    return out


def analyze(user_text: str, history: list[dict], profile: dict, asked: int,
            asked_topics: set | None = None, answering: bool = False) -> ParsedTurn:
    recent = history[-6:]
    chat = "\n".join(f"{m['role']}: {m['content']}" for m in recent)
    prompt = (
        f"[기존 프로필]\n{profile}\n\n"
        f"[지금까지 확인 질문 횟수]\n{asked}\n\n"
        f"[최근 대화]\n{chat}\n\n"
        f"[새 발화]\n{user_text}"
    )
    parsed = _parser.invoke([("system", SYSTEM), ("human", prompt)])

    h = _hints(user_text)
    if h.get("finish_hours") and not parsed.struct.finish_hours:
        parsed.struct.finish_hours = h["finish_hours"]
    if h.get("time_budget") and not parsed.struct.time_budget_min:
        parsed.struct.time_budget_min = h["time_budget"]

    # 이번 발화만이 아니라 지금까지의 사용자 발화를 함께 본다.
    # 확인 질문을 거치면 마지막 발화만으로는 처음에 말한 조건이 사라진다.
    said = [user_text] + [m["content"] for m in history if m.get("role") == "user"]
    for t in (x.strip() for x in said):
        if t in OPTION_EFFECT and t not in parsed.current_conditions:
            parsed.current_conditions.append(t)
    low = " ".join(said).lower()
    for name, (words, _eff) in GAME_ALIAS.items():
        if any(w in low for w in words) and name not in parsed.current_conditions:
            parsed.current_conditions.append(name)
    for key, words in WARN_HINT:
        if key in parsed.avoid_warnings or key in parsed.must_avoid_warnings:
            continue
        if any(any(w in s for w in words) and any(n in s for n in NEG_WORDS) for s in said):
            parsed.avoid_warnings.append(key)   
    for act, words in ACT_HINT:
        if act in parsed.struct.activities:
            continue
        if any(any(w in s for w in words) and not any(n in s for n in NEG_WORDS) for s in said):
            parsed.struct.activities.append(act)                     

    parsed.topic = ""
    if answering:        # 확인 질문에 대한 답이면 다시 묻지 않는다
        parsed.needs_clarification = False
        parsed.question, parsed.options = "", []
        return parsed

    topic, q, opts = _ambiguous(user_text, history, asked_topics or set())
    if q:
        parsed.topic = topic
        if not parsed.needs_clarification:
            parsed.needs_clarification = True
        parsed.question, parsed.options = q, opts   # 코드가 만든 질문과 선택지를 쓴다
    return parsed


def to_profile(p: ParsedTurn) -> dict:
    """해석 결과를 matching.py 형식으로 바꾼다. 항목 종류가 틀리면 알맞은 칸으로 옮기고, 모르는 값은 버린다."""
    prefer, avoid, must, must_op = {}, {}, {}, {}
    warnings = [w for w in p.avoid_warnings if w in WARNINGS]
    must_warnings = [w for w in p.must_avoid_warnings if w in WARNINGS]
    tags = [t for t in p.tags if t in TAGS]

    for src, dst in ((p.prefer, prefer), (p.avoid, avoid)):
        for x in src:
            if x.axis in AXES and x.level in LEVELS:
                dst[x.axis] = x.level
            elif x.axis in TAGS and dst is prefer and x.axis not in tags:
                tags.append(x.axis)
            elif x.axis in WARNINGS and dst is avoid and x.axis not in warnings:
                warnings.append(x.axis)

    for x in p.must:
        if x.axis in AXES and x.level in LEVELS:
            op = x.op if x.op in ("이하", "이상") else "같음"
            must[x.axis] = x.level
            must_op[x.axis] = op
            if op == "같음":
                prefer.setdefault(x.axis, x.level)   # 필수 조건도 점수에는 반영

    for w in must_warnings:
        if w not in warnings:
            warnings.append(w)

    s = p.struct
    struct = {}
    if s.solo:
        struct["solo"] = True
    if s.coop:
        struct["coop"] = True
    if s.time_budget_min > 0:
        struct["time_budget"] = s.time_budget_min
    if s.finish_hours > 0:
        struct["finish_hours"] = s.finish_hours
    if s.progress in PROGRESS:
        struct["progress"] = s.progress
    acts = [a for a in s.activities if a in ACTIVITIES]
    if acts:
        struct["activities"] = acts

    # 확인 질문에서 고른 선택지와 기준으로 삼은 게임을 축으로 반영한다
    # (모델이 놓쳐도 코드가 채운다)
    for cond in p.current_conditions:
        for label, eff in EFFECT.items():
            if label not in cond:
                continue
            for ax, lv in (eff.get("prefer") or {}).items():
                if ax in AXES:
                    prefer.setdefault(ax, lv)
            for ax, lv in (eff.get("avoid") or {}).items():
                if ax in AXES:
                    avoid.setdefault(ax, lv)
            for t in (eff.get("tags") or []):
                if t in TAGS and t not in tags:
                    tags.append(t)
            for w in (eff.get("warnings") or []):
                if w in WARNINGS and w not in warnings:
                    warnings.append(w)
            for k, v in (eff.get("struct") or {}).items():
                if k == "activities":
                    cur = struct.setdefault("activities", [])
                    for a in v:
                        if a in ACTIVITIES and a not in cur:
                            cur.append(a)
                else:
                    struct.setdefault(k, v)

    for ax in list(avoid):
        if ax in prefer:
            if prefer[ax] == avoid[ax]:
                del prefer[ax]   # 같은 단계를 원하면서 피하는 건 모순이라 '피함'을 따른다
            else:
                del avoid[ax]    # 단계가 다르면 '원함'이 이미 표현하므로 중복만 제거한다

    if struct.get("solo"):   # '혼자서'는 구조 조건으로 처리하므로 같은 뜻의 소셜 의존 조건은 지운다
        if prefer.get("소셜 의존") == "낮음":
            del prefer["소셜 의존"]
        if must.get("소셜 의존") == "낮음":
            del must["소셜 의존"]
            must_op.pop("소셜 의존", None)

    return {
        "prefer": prefer,
        "avoid": avoid,
        "must": must,
        "must_op": must_op,
        "avoid_warnings": warnings,
        "must_avoid_warnings": must_warnings,
        "tags": tags,
        "struct": struct,
        "conditions": list(p.current_conditions),
    }