import subprocess
import sys

if len(sys.argv) < 2:
    sys.exit("사용법: python scripts\\add_game.py appid  (Steam 상점 주소의 /app/숫자 부분)")
py, appid = sys.executable, sys.argv[1]

steps = [
    [py, "scripts/sample_reviews.py", appid],
    [py, "scripts/extract_aspects.py", appid, "80"],
    [py, "scripts/collect_recent.py", appid],
    [py, "scripts/extract_aspects.py", appid, "20", "recent"],
    [py, "scripts/collect_meta.py", appid],
    [py, "scripts/classify_games.py", appid],
    [py, "scripts/init_structure.py"],
]
for s in steps:
    print("\n>>>", " ".join(s[1:]))
    if subprocess.run(s).returncode != 0:
        sys.exit("위 단계에서 실패했습니다. 오류 메시지를 확인하세요.")
print("\n완료: data/profiles에 판정 결과가 저장되었습니다.")