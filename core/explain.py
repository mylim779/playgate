from dotenv import load_dotenv

load_dotenv()

from langchain_anthropic import ChatAnthropic
from pydantic import BaseModel, Field


class Explanation(BaseModel):
    reason: str = Field(description="게임이 어떤 게임인지 소개하는 두 문장")
    caution: str = Field(description="주의점 한두 문장. 없으면 빈 문자열")


PROGRESS_WORD = {"완결형": "엔딩까지 진행하는 게임", "런반복형": "한 판씩 도전하는 게임",
                 "판반복형": "한 판씩 즐기는 게임", "지속형": "끝없이 이어서 즐기는 게임"}

SYSTEM = """너는 게임 추천 카드의 소개 문구를 쓴다. 주어진 자료만 쓰고 추측하지 않는다.

reason 작성법 (두 문장):
- 첫 문장: 어떤 방식으로 즐기는 게임인지. 진행 방식과 한 판 길이를 일상어로 쓴다.
  (예: "한 판씩 즐기는 게임이에요. 한 판이 5분 정도라 가볍게 시간 때우기 좋아요.")
- 둘째 문장: 무엇을 하는 게임이고 어떤 점이 좋은지. 활동, 전투·전략·스토리 같은 특징과 리뷰 호평을 쓴다.
  (예: "매력적인 캐릭터들이 화려한 액션 전투를 펼치는 게임으로, 짜릿한 손맛을 느낄 수 있어요.")

금지:
- '구조 입력', '일치 항목', '매칭 결과', '판반복형', '지속형' 같은 내부 용어와 시스템 이야기를 절대 쓰지 않는다.
- '[일치]', '조건이 맞아요' 같은 판정 이야기를 쓰지 않는다. 게임 자체를 소개한다.
- 점수, 순위, 퍼센트를 쓰지 않는다.
- 자료에 없는 게임 내용을 지어내지 않는다.

caution 작성법:
- 리뷰에서 불만이 많았던 점을 한두 문장으로 쓴다. 리뷰 문장을 한 번만 따옴표로 인용할 수 있다.
- 주의점 자료가 없으면 빈 문자열.

해요체 한국어로 쓴다."""

_llm = ChatAnthropic(model="claude-haiku-5-5", max_tokens=600)
_parser = _llm.with_structured_output(Explanation)


def build_facts(row: dict) -> str:
    items, st = row.get("items", {}), row.get("structure") or {}
    lines = [f"게임 이름: {row['game']}"]

    if st.get("progress"):
        lines.append(f"- 진행 방식: {PROGRESS_WORD.get(st['progress'], st['progress'])}")
    if st.get("session_free"):
        lines.append("- 한 판 길이: 원하는 때에 끊고 이어 할 수 있음")
    elif st.get("session_min") is not None:
        over = " 이상" if st.get("session_over") else ""
        lines.append(f"- 한 판 길이: 약 {st['session_min']:g}분{over}")
    if st.get("first_clear_hours"):
        lines.append(f"- 엔딩까지: 약 {st['first_clear_hours']:g}시간")
    if st.get("activities"):
        lines.append("- 주로 하는 활동: " + ", ".join(st["activities"]))
    if st.get("modes"):
        lines.append("- 플레이 방식: " + ", ".join(sorted(st["modes"])))

    for key in ("경쟁", "전투·액션", "전략·계획", "서사·스토리", "탐험·발견", "창작·자유도",
                "퍼즐·문제해결", "공포·긴장", "난이도", "성장·반복", "피로도", "소셜 의존"):
        lv = items.get(key, {}).get("level")
        if lv in ("낮음", "중간", "높음"):
            lines.append(f"- {key}: {lv}")

    good = [k for k in ("시청각", "스토리 호평", "콘텐츠", "몰입·중독성", "힐링·편안함", "조작감 호평")
            if items.get(k, {}).get("level") == "있음"]
    if good:
        lines.append("- 리뷰에서 호평받은 점: " + ", ".join(good))
        for k in good[:2]:
            ev = items.get(k, {}).get("evidence", [])[:1]
            if ev:
                lines.append(f"  (리뷰: \"{ev[0]}\")")

    warn = []
    for c in row.get("cautions", []):
        it = items.get(c, {})
        ev = it.get("evidence", [])[:1]
        warn.append(f"- 주의점 {c}: {it.get('reason', '')}" + (f" (리뷰: \"{ev[0]}\")" if ev else ""))
    if warn:
        lines.append("[주의점]")
        lines += warn
    return "\n".join(lines)


def explain(row: dict, profile: dict):
    facts = build_facts(row)
    try:
        out = _parser.invoke([("system", SYSTEM), ("human", facts)])
    except Exception:
        return None
    bad = ("구조 입력", "일치 항목", "매칭", "판반복형", "런반복형", "지속형", "완결형", "[일치]", "조건이 맞")
    if any(b in out.reason for b in bad):
        out.reason = ""
    return out