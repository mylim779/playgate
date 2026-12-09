import json
from functools import lru_cache
from pathlib import Path

import numpy as np

MODEL_NAME = "jhgan/ko-sroberta-multitask"
VEC_PATH = Path("data/vectors.npz")
META_PATH = Path("data/vectors_meta.json")


@lru_cache(maxsize=1)
def get_model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODEL_NAME)


def collect_items():
    """모든 게임의 리뷰 구절을 모은다. (중복 구절은 한 번만)"""
    items, seen = [], set()
    for folder in ("data/aspects", "data/aspects_recent"):
        for f in sorted(Path(folder).glob("*.json")):
            appid = f.stem
            for rv in json.loads(f.read_text(encoding="utf-8")):
                for a in rv["aspects"]:
                    expr = a["expression"].strip()
                    if len(expr.replace(" ", "")) < 5 or (appid, expr) in seen:
                        continue
                    seen.add((appid, expr))
                    items.append({"appid": appid, "expr": expr, "topic": a["topic"],
                                  "polarity": a["polarity"], "category": a["category"]})
    return items


def build():
    items = collect_items()
    print(f"구절 {len(items)}개를 벡터로 바꾸는 중...")
    vecs = get_model().encode([x["expr"] for x in items], batch_size=64,
                              show_progress_bar=True, normalize_embeddings=True)
    VEC_PATH.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(VEC_PATH, vecs=np.asarray(vecs, dtype=np.float32))
    META_PATH.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    print(f"저장 완료: {VEC_PATH} / {META_PATH}")


@lru_cache(maxsize=1)
def load_index():
    if not VEC_PATH.exists() or not META_PATH.exists():
        return None, None
    return np.load(VEC_PATH)["vecs"], json.loads(META_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=256)
def _encode(query: str):
    return get_model().encode([query], normalize_embeddings=True)[0]


def search(query: str, appid: str, k: int = 3, min_score: float = 0.35):
    """요청과 의미가 가까운 구절을 그 게임 안에서 찾는다. [(점수, 구절, 주제, 긍부정), ...]"""
    vecs, items = load_index()
    if vecs is None or not query.strip():
        return []
    idx = [i for i, x in enumerate(items) if x["appid"] == str(appid)]
    if not idx:
        return []
    sims = vecs[idx] @ _encode(query)
    order = np.argsort(-sims)[:k]
    out = []
    for j in order:
        s = float(sims[j])
        if s < min_score:
            break
        x = items[idx[j]]
        out.append((s, x["expr"], x["topic"], x["polarity"]))
    return out


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 2:
        for s, e, t, p in search(sys.argv[1], sys.argv[2], k=5):
            print(f"  {s:.2f} [{p}] ({t}) {e}")
    else:
        build()