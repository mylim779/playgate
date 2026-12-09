# -*- coding: utf-8 -*-
"""
scripts/run_eval.py — 플레이게이트 평가 실행기

실험군 : 플레이게이트 전체 파이프라인 (요청 해석 → 확인 질문 → 판정표 매칭 → 설명)
대조군 : 같은 Haiku 모델에 "같은 게임 목록"만 주고 직접 추천하게 함
         (판정표·리뷰 기반 경험 특성 DB 없음)

사용법
  python scripts/run_eval.py --inspect       # 연결 점검만 (LLM 호출 없음)
  python scripts/run_eval.py                 # 20건 전체 실행
  python scripts/run_eval.py --only 1,2,3    # 일부만
  python scripts/run_eval.py --skip-control  # 실험군만

입력  data/eval_queries.csv , data/structure.csv
출력  data/eval_results.csv  (채점용 빈 열 포함)
"""

from __future__ import annotations

import argparse
import csv
import importlib
import inspect
import json
import os
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

IN_PATH = ROOT / "data" / "eval_queries.csv"
STRUCT_PATH = ROOT / "data" / "structure.csv"
OUT_PATH = ROOT / "data" / "eval_results.csv"
TOPN = 3

ROLES = {
    "analyze":    ("core.llm",      ["analyze"]),
    "to_profile": ("core.llm",      ["to_profile"]),
    "rank":       ("core.matching", ["rank"]),
    "explain":    ("core.explain",  ["explain"]),
    "rank":       ("core.matching", ["recommend", "rank"]),    
}


def load_mod(name):
    try:
        return importlib.import_module(name)
    except Exception:
        return None


def pick(mod, names):
    if mod is None:
        return None, None
    for n in names:
        f = getattr(mod, n, None)
        if callable(f):
            return n, f
    return None, None


RES = {r: pick(load_mod(m), ns) for r, (m, ns) in ROLES.items()}


def call(fn, pool):
    """fn 이 실제로 받는 인자만 골라서 호출한다."""
    sig = inspect.signature(fn)
    kw = {k: v for k, v in pool.items() if k in sig.parameters}
    return fn(**kw)


def field(obj, *names):
    """dict / pydantic / 객체 어느 쪽이든 필드를 꺼낸다."""
    for n in names:
        if isinstance(obj, dict) and n in obj:
            return obj[n]
        v = getattr(obj, n, None)
        if v is not None:
            return v
    return None


def title_of(g):
    if isinstance(g, str):
        return g
    return field(g, "게임", "name", "title", "game") or str(field(g, "appid") or "?")


def game_names():
    """대조군 후보 풀. structure.csv 의 게임 목록을 그대로 쓴다."""
    if not STRUCT_PATH.exists():
        raise RuntimeError(f"{STRUCT_PATH} 가 없습니다.")
    rows = list(csv.DictReader(STRUCT_PATH.open(encoding="utf-8-sig")))
    out = []
    for r in rows:
        n = (r.get("게임") or "").strip()
        if n:
            out.append(n)
    return out


# ────────────────────────────────── 실험군 ──────────────────────────────────

def run_playgate(query):
    """확인 질문이 나오면 첫 번째 선택지로 한 번 답하고 추천까지 간다."""
    analyze = RES["analyze"][1]
    to_profile = RES["to_profile"][1]
    rank = RES["rank"][1]
    explain = RES["explain"][1]

    history: list[dict] = []
    asked_topics: set = set()
    questions: list[dict] = []
    res = None
    answering = False
    text = query

    for _ in range(2):  # 최초 요청 + 확인 질문 1회 응답
        res = call(analyze, {
            "user_text": text,
            "history": history,
            "profile": {},
            "asked": len(questions),
            "asked_topics": asked_topics,
            "answering": answering,
        })
        q = field(res, "question", "ask", "clarify")
        opts = field(res, "options", "choices") or []
        if not q or not opts:
            break
        topic = field(res, "topic", "axis")
        questions.append({"질문": str(q), "선택지": [str(o) for o in opts]})
        if topic:
            asked_topics.add(topic)
        history += [{"role": "user", "content": text},
                    {"role": "assistant", "content": str(q)}]
        text = str(opts[0])
        answering = True

    profile = call(to_profile, {"p": res})
    ranked = call(rank, {"profile": profile})
    if isinstance(ranked, dict):
        ranked = field(ranked, "games", "results", "ranked") or []
    top = list(ranked)[:TOPN]

    picks, reasons, unknowns = [], [], []
    for g in top:
        picks.append(title_of(g))
        try:
            r = call(explain, {"row": g, "profile": profile})
        except Exception as e:
            r = f"[explain 실패: {e}]"
        if not isinstance(r, str):
            r = field(r, "reason", "text") or str(r)
        reasons.append(r)
        u = field(g, "unknown_count", "미확인")
        unknowns.append(str(u) if u is not None else "")

    return {
        "질문": " / ".join(x["질문"] for x in questions),
        "선택지": " / ".join(", ".join(x["선택지"]) for x in questions),
        "질문수": len(questions),
        "해석": json.dumps(profile, ensure_ascii=False, default=str)[:600],
        "추천": " / ".join(picks),
        "근거": " || ".join(str(r or "") for r in reasons),
        "미확인": " / ".join(unknowns),
    }


# ────────────────────────────────── 대조군 ──────────────────────────────────

CONTROL_SYSTEM = """당신은 게임 추천 도우미입니다.

아래 후보 목록에 있는 게임만 추천하세요. 목록에 없는 게임은 절대 언급하지 마세요.
사용자의 요청을 읽고 가장 잘 맞는 게임 3개를 고르고, 각각 이유를 한두 문장으로 쓰세요.

출력 형식 (3줄, 다른 말은 쓰지 마세요):
게임명 | 이유
게임명 | 이유
게임명 | 이유

[후보 게임]
{games}"""


def make_control(names):
    from langchain_anthropic import ChatAnthropic

    llm_mod = load_mod("core.llm")
    model = (getattr(llm_mod, "MODEL", None) or getattr(llm_mod, "MODEL_NAME", None)
             or os.getenv("PLAYGATE_MODEL") or "claude-haiku-5-5")
    chat = ChatAnthropic(model=model, max_tokens=1000)   # Haiku 5.5 는 temperature 미지원
    system = CONTROL_SYSTEM.format(games="\n".join(f"- {n}" for n in names))

    def _text(content):
        if isinstance(content, str):
            return content
        parts = []
        for b in content or []:
            if isinstance(b, dict):
                if b.get("type") == "text":
                    parts.append(b.get("text", ""))
            elif isinstance(b, str):
                parts.append(b)
        return "\n".join(parts)

    def run(query):
        out = chat.invoke([{"role": "system", "content": system},
                           {"role": "user", "content": query}])
        text = _text(out.content)
        picks, reasons = [], []
        for line in text.strip().splitlines():
            if "|" not in line:
                continue
            a, b = line.split("|", 1)
            picks.append(a.strip(" -*0123456789.`"))
            reasons.append(b.strip())
        return {"추천": " / ".join(picks), "근거": " || ".join(reasons), "원문": text.strip()}

    return run, model


# ────────────────────────────────── 실행 ──────────────────────────────────

COLS = ["no", "유형", "요청문장", "확인포인트",
        "PG_질문", "PG_선택지", "PG_질문수", "PG_해석", "PG_추천", "PG_근거", "PG_미확인",
        "LLM_추천", "LLM_근거",
        "PG_조건위반", "PG_근거없음", "PG_질문중복", "PG_적합도",
        "LLM_조건위반", "LLM_근거없음", "LLM_적합도", "오류"]


def do_inspect():
    print(f"프로젝트 루트 : {ROOT}")
    print(f"API 키        : {'있음' if os.getenv('ANTHROPIC_API_KEY') else '없음 (.env 확인)'}\n")

    print("[모듈 연결]")
    for role, (name, fn) in RES.items():
        if fn:
            try:
                sig = str(inspect.signature(fn))
            except Exception:
                sig = "(?)"
            print(f"  {role:<11} OK   {name}{sig}")
        else:
            print(f"  {role:<11} 못찾음  ({ROLES[role][0]})")

    print("\n[ParsedTurn 필드]")
    sch = load_mod("core.schemas")
    pt = getattr(sch, "ParsedTurn", None) if sch else None
    flds = getattr(pt, "model_fields", None) or getattr(pt, "__fields__", None)
    print("  " + (", ".join(flds) if flds else "확인 불가"))

    print("\n[대조군 후보 풀]")
    try:
        names = game_names()
        print(f"  structure.csv → {len(names)}개")
        print("  " + ", ".join(names))
    except Exception as e:
        print(f"  실패: {e}")

    print("\n[평가 문장]")
    if IN_PATH.exists():
        rows = list(csv.DictReader(IN_PATH.open(encoding="utf-8-sig")))
        print(f"  eval_queries.csv → {len(rows)}건")
    else:
        print(f"  없음: {IN_PATH}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inspect", action="store_true")
    ap.add_argument("--only", default="")
    ap.add_argument("--skip-control", action="store_true")
    args = ap.parse_args()

    if args.inspect:
        do_inspect()
        return

    if not IN_PATH.exists():
        sys.exit(f"{IN_PATH} 가 없습니다. eval_queries.csv 를 data 폴더에 넣으세요.")

    names = game_names()
    print(f"후보 게임 {len(names)}개")

    control = None
    if not args.skip_control:
        control, model = make_control(names)
        print(f"대조군 모델 {model}")

    only = {s.strip() for s in args.only.split(",") if s.strip()}
    rows = list(csv.DictReader(IN_PATH.open(encoding="utf-8-sig")))
    if only:
        rows = [r for r in rows if r["no"] in only]

    out = []
    for i, r in enumerate(rows, 1):
        no, q = r["no"], r["요청문장"]
        print(f"\n[{i}/{len(rows)}] ({no}) {q}")
        rec = {c: "" for c in COLS}
        rec.update({"no": no, "유형": r.get("유형", ""), "요청문장": q,
                    "확인포인트": r.get("확인 포인트", "")})
        try:
            pg = run_playgate(q)
            rec.update({f"PG_{k}": v for k, v in pg.items()})
            print(f"   PG  → {pg['추천'] or '(없음)'}"
                  + (f"   [질문: {pg['질문']}]" if pg["질문"] else ""))
        except Exception as e:
            rec["오류"] = f"PG: {e}"
            print(f"   PG  → 실패: {e}")
            traceback.print_exc(limit=3)
        if control:
            try:
                c = control(q)
                rec.update({"LLM_추천": c["추천"], "LLM_근거": c["근거"]})
                print(f"   LLM → {c['추천'] or '(파싱 실패)'}")
            except Exception as e:
                rec["오류"] = (rec["오류"] + " / " if rec["오류"] else "") + f"LLM: {e}"
                print(f"   LLM → 실패: {e}")
        out.append(rec)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(out)
    print(f"\n저장: {OUT_PATH}  ({len(out)}건)")
    print("채점 열(PG_조건위반 / PG_근거없음 / PG_질문중복 / PG_적합도 / LLM_*)은 직접 채우세요.")
    print("  조건위반·근거없음·질문중복: 0 또는 1    적합도: 1~5")


if __name__ == "__main__":
    main()