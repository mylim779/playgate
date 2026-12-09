from pathlib import Path

checks = {
    "core/categories.py": ["CONTROL_CAT", "CAT_TO_ITEM"],
    "scripts/extract_aspects.py": ["strength", "CATEGORY_HELP", "조작감편의"],
    "scripts/classify_games.py": ["MAJORITY", "judge_a"],
    "core/structure.py": ["WEIGHT_COLS", "ACTIVITIES"],
    "scripts/init_structure.py": ["재플레이비중", "주요활동"],
    "scripts/extract_all.py": ["strength"],
}
for f, keys in checks.items():
    p = Path(f)
    if not p.exists():
        print("파일 없음:", f)
        continue
    t = p.read_text(encoding="utf-8")
    for k in keys:
        print("OK  " if k in t else "누락", f, k)