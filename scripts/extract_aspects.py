import json
import sys
import time
from pathlib import Path
from typing import Literal

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv

load_dotenv()

from anthropic import APIConnectionError, APITimeoutError, InternalServerError, RateLimitError
from langchain_anthropic import ChatAnthropic
from pydantic import BaseModel, Field

from core.categories import STRENGTH_CATS, VALID_CATEGORIES

SCHEMA = "v3"
NETWORK_ERRORS = (APIConnectionError, APITimeoutError, InternalServerError, RateLimitError)

CATEGORY_HELP = """구절이 말하는 내용만 보고 아래 중 정확히 하나를 고른다.
[체감: strength 필수 (낮음/중간/높음)]
- 난이도: 게임 자체가 얼마나 어려운가 (어렵다/죽는다/손과 머리가 꼬인다/쉽다/적당하다). 작성자나 동행자의 실력·성향 이야기('내가 못해서', '와이프가 못해서', '게임 잘 못하는 사람은')와 'GAME OVER' 같은 결과 표시는 해당없음
- 입문장벽: 처음 시작하기가 쉬운가 어려운가 (튜토리얼, 불친절, 뉴비와 고인물 격차). 난이도와 별개
- 성장/반복: 반복 작업, 노가다, 일일 퀘스트, 파밍, 같은 일의 반복 (또는 반복이 없고 계속 새롭다는 언급). 플레이 시간이 길다, 퍼즐이 어렵다, 오래 붙잡고 있었다는 말은 성장/반복이 아니다 (난이도 또는 해당없음). 죽거나 실패한 뒤 같은 구간·보스를 다시 도전한다는 말('수백번 트라이', '보스에 계속 죽으며')도 성장/반복이 아니라 난이도(어렵다는 뜻일 때)나 구조정보로 본다
- 피로도: 정신적·신체적 피로감, 스트레스, 짜증, 지침, 번아웃, 또는 부담 없이 편안하다는 언급. 조작·카메라가 불편해 손가락이 아프다는 말은 조작감편의, 제한 시간에 쫓기는 압박은 구조정보, 시간 가는 줄 모르는 재미는 몰입중독이다
[호평 태그: strength 비움, 긍정 평가일 때 의미가 있음]
- 시청각: 그래픽, 음악, 분위기, 연출
- 스토리: 스토리, 세계관, 캐릭터 서사에 대한 평가
- 콘텐츠: 볼륨, 즐길 거리, 다양성, 모드, 꾸미기·수집 요소의 풍부함
- 몰입중독: 빠져들어 시간 가는 줄 모르는 재미, 중독성 (피로가 아님)
- 힐링편안: 힐링, 편안하고 아늑한 분위기
[주의점: polarity가 중요]
- 과금/가격: 가챠, 현질, 유료 재화, DLC 가격
- 운영/업데이트: 개발사·운영진의 소통, 패치, 업데이트, 버그 대응 의지, 서비스 종료
- 기술/안정성: 버그, 렉, 최적화, 끊김, 서버, 튕김 (사양 요구만 말하면 해당없음)
- 접근성/플랫폼: 한글화, 번역, 크로스플랫폼, 기기 지원, 계정 연동
- 조작감편의: 조작감, 손맛, 타격감, 카메라, 키 설정, 인터페이스, 단축키, 입력 지연. 좋다는 말이면 긍정, 불편하다는 말이면 부정으로 polarity를 붙인다
- 유저매너: 다른 플레이어의 행동(욕설, 불링, 트롤)만. 운영진 태도는 운영/업데이트, 다른 리뷰어에 대한 비판은 해당없음
- 밸런스/공정성: 캐릭터·카드·아이템의 강약 불균형, 매칭 불공정, 운 요소에 대한 불만이나 평가
[기타]
- 구조정보: 모드, 협동, 경쟁 여부, 전투·전략·스토리·탐험·꾸미기·퍼즐·공포가 중심이라는 설명, 플레이 한 판의 길이, 시간 제한, 실패 시 손실, 정밀한 입력이 필요하다는 요구 같은 '게임 구조' 설명
- 종합평가: 구체적 요소 없이 게임 전체에 대한 재미, 실망, 추천
- 해당없음: 위 어디에도 맞지 않음"""


class Aspect(BaseModel):
    expression: str = Field(description="리뷰 본문에서 글자 그대로 복사한 구절(2~50자). 요약·수정 금지. 한 구절에 칭찬과 불만이 섞이면 더 짧게 나눠서 각각 뽑는다")
    topic: str = Field(description="구절이 말하는 요소의 짧은 한국어 이름")
    polarity: Literal["긍정", "부정", "중립"]
    category: str = Field(default="해당없음", description=CATEGORY_HELP)
    strength: str = Field(
        default="",
        description="체감 category(난이도, 입문장벽, 성장/반복, 피로도)일 때만: 구절이 게임에 대해 말하는 정도. "
                    "낮음/중간/높음 중 하나. 난이도·입문장벽은 어렵다=높음, 적당하다=중간, 쉽다=낮음. "
                    "성장/반복은 반복이 많다=높음, 적당=중간, 없고 계속 새롭다=낮음. "
                    "피로도는 피곤하다=높음, 보통=중간, 편안하다=낮음. 그 외 category는 빈 문자열",
    )
    unsure: bool = Field(default=False, description="의미가 정말 갈려서 추천 표시로 짐작한 경우 true")


class ReviewAnalysis(BaseModel):
    id: int = Field(description="입력에 붙은 리뷰 번호 그대로")
    overall: Literal["긍정", "부정", "복합", "판단불가"] = Field(description="본문 전체의 감정")
    aspects: list[Aspect] = Field(description="구체적인 요소가 없으면 빈 리스트")


class BatchResult(BaseModel):
    results: list[ReviewAnalysis]


SYSTEM = """너는 게임 리뷰 분석가다. 각 리뷰 본문을 읽고 구절(요소) 단위로 분해한다.

규칙:
1. 판단은 본문 내용으로 한다. 각 리뷰에 작성자의 추천 표시가 붙어 있는데, 본문이 명확하면 본문을 따르고 본문만으로 의미가 갈릴 때만 참고한다.
2. 한 리뷰에 칭찬과 불만이 섞여 있으면 요소를 따로 분리하고 요소마다 polarity를 붙인다.
3. 한 구절 안에서도 긍정과 부정이 갈리면 구절을 쪼개서 각각 뽑는다.
   (예: '초반에 맛있는 똥' → '초반에 맛있는'=긍정, '똥'=부정)
   (예: '배우긴 쉽고 잘하기는 어렵다' → 입문장벽 낮음 + 난이도 높음, 두 요소로 쪼갠다)
4. 시점, 조건, 대상이 붙은 평가는 그 범위까지만 해당하는 평가로 본다.
5. expression은 본문에서 글자 그대로 복사한 구절이다. 요약, 맞춤법 수정, 생략 표시를 하지 않는다.
6. 욕설이나 감탄만 있고 어떤 요소인지 알 수 없으면 aspects는 빈 리스트로 둔다.
7. 반어, 비꼬는 표현, 비유는 실제 의도로 판단한다. 의미가 정말 갈리는 표현
   (예: '각오하고 켜세요'가 재밌어서 시간이 많이 든다는 뜻인지 재미없다는 뜻인지)은
   추천 표시를 참고해 더 그럴듯한 쪽으로 고르고 unsure를 true로 한다.
8. category는 구절이 말하는 내용만 보고 고른다. 같은 리뷰의 다른 구절이나 리뷰의 중심 주제에 끌려가지 않는다.
9. strength는 체감 category에서만 쓴다. 호평이나 불만이 곧 정도는 아니다. 구절이 게임의 정도(얼마나 어려운지, 반복이 많은지 등)를 말해 주지 않으면 비운다.
10. 본문에 없는 내용을 추측해 추가하지 않는다. 입력된 모든 리뷰 번호에 대해 결과를 하나씩 돌려준다."""

appid = sys.argv[1]
LIMIT = int(sys.argv[2]) if len(sys.argv) > 2 else 40
MODE = sys.argv[3] if len(sys.argv) > 3 else "main"
BATCH, MAXCHAR = 5, 600

RAW_PATH = Path(f"data/raw/{appid}.json") if MODE == "main" else Path(f"data/raw/{appid}_recent.json")
OUT_DIR = Path("data/aspects") if MODE == "main" else Path("data/aspects_recent")

raw = json.loads(RAW_PATH.read_text(encoding="utf-8"))
reviews = [r for r in raw if len(r["review"].strip()) >= 5][:LIMIT]
print(f"분석 대상 {len(reviews)}건 (appid {appid}, {MODE})")

llm = ChatAnthropic(model="claude-haiku-5-5", max_tokens=8000)
parser = llm.with_structured_output(BatchResult)
failed = 0


def body_of(chunk):
    return "\n\n".join(
        f"[리뷰 {i}] (작성자 추천: {'예' if r['voted_up'] else '아니오'})\n{r['review'].strip()[:MAXCHAR]}"
        for i, r in enumerate(chunk)
    )


def is_fatal(e):
    s = str(e).lower()
    return any(k in s for k in ("credit balance", "usage limit", "spend limit", "quota", "invalid x-api-key", "authentication"))


def invoke(chunk):
    """연결 문제는 기다렸다가 다시 시도하고, 계속 안 되면 저장하지 않고 중단한다."""
    last = None
    for wait in (0, 10, 30, 60):
        if wait:
            print(f"   ... 연결 문제로 {wait}초 뒤 다시 시도합니다")
            time.sleep(wait)
        try:
            return parser.invoke([("system", SYSTEM), ("human", body_of(chunk))]).results
        except NETWORK_ERRORS as e:
            last = e
    sys.exit(f"\n네트워크 연결이 계속 실패해서 중단합니다 (이 게임은 저장하지 않았습니다). 인터넷 연결을 확인하고 다시 실행하세요.\n  {str(last)[:100]}")


def run(chunk):
    global failed
    try:
        return invoke(chunk)
    except Exception as e:
        if is_fatal(e):
            sys.exit(f"\n한도나 인증 문제로 보여 중단합니다 (저장하지 않았습니다): {str(e)[:150]}")
        out = []   # 묶음이 실패하면 1건씩 다시 시도
        for i, r in enumerate(chunk):
            try:
                for x in invoke([r]):
                    x.id = i
                    out.append(x)
            except Exception as e2:
                if is_fatal(e2):
                    sys.exit(f"\n한도나 인증 문제로 보여 중단합니다 (저장하지 않았습니다): {str(e2)[:150]}")
                failed += 1
                print("   ! 리뷰 1건 분석 실패, 건너뜁니다")
        return out


analyzed, dropped = [], 0
for start in range(0, len(reviews), BATCH):
    chunk = reviews[start:start + BATCH]
    for res in run(chunk):
        if not 0 <= res.id < len(chunk):
            continue
        src = chunk[res.id]
        text = src["review"].strip()[:MAXCHAR]
        good = []
        for a in res.aspects:
            if a.expression not in text:      # 원문에 없는 구절은 버린다
                dropped += 1
                continue
            cat = a.category if a.category in VALID_CATEGORIES else "해당없음"
            st = a.strength if (cat in STRENGTH_CATS and a.strength in ("낮음", "중간", "높음")) else ""
            good.append({"expression": a.expression, "topic": a.topic, "polarity": a.polarity,
                         "category": cat, "strength": st, "unsure": a.unsure})
        analyzed.append({"recommendationid": src["recommendationid"], "voted_up": src["voted_up"],
                         "text": text, "overall": res.overall, "aspects": good, "schema": SCHEMA})
    print(f"  {min(start + BATCH, len(reviews))}/{len(reviews)} 완료")

if not analyzed or failed > max(3, len(reviews) // 20):
    sys.exit(f"\n분석 실패가 너무 많아 저장하지 않았습니다 (실패 {failed}건 / 대상 {len(reviews)}건). 같은 명령을 다시 실행하세요.")

OUT_DIR.mkdir(parents=True, exist_ok=True)
(OUT_DIR / f"{appid}.json").write_text(json.dumps(analyzed, ensure_ascii=False, indent=1), encoding="utf-8")

cats = {}
for a in analyzed:
    for x in a["aspects"]:
        cats[x["category"]] = cats.get(x["category"], 0) + 1
print("-" * 40)
print(f"분석 {len(analyzed)}건 / 요소 {sum(cats.values())}개 / 실패 {failed}건 / 원문에 없어 버린 구절 {dropped}개")
print("category 분포:", ", ".join(f"{k} {v}" for k, v in sorted(cats.items(), key=lambda kv: -kv[1])))
print("추천 표시와 본문 감정이 반대인 리뷰:",
      sum(1 for a in analyzed if (a["voted_up"] and a["overall"] == "부정") or (not a["voted_up"] and a["overall"] == "긍정")), "건")