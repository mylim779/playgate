import json
from pathlib import Path


def load_meta(appid, folder="data/meta"):
    p = Path(folder) / f"{appid}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def enrich(game):
    meta = load_meta(game["appid"])
    if meta:
        game["meta"] = meta
    return game