import subprocess
import sys

py = sys.executable
if len(sys.argv) < 2:
    sys.exit("사용법: python scripts\\add_raw.py appid [appid ...]")
for appid in sys.argv[1:]:
    for s in ([py, "scripts/sample_reviews.py", appid],
              [py, "scripts/collect_recent.py", appid],
              [py, "scripts/collect_meta.py", appid]):
        print("\n>>>", " ".join(s[1:]))
        if subprocess.run(s).returncode != 0:
            print("실패:", appid)
            break