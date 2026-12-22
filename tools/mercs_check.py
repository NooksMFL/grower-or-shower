"""Read-only: verified scorers for recent Meta Mercenaries matches."""
import json, os, sys
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mfl import MFLClient

out = {"checked_at": datetime.now(timezone.utc).isoformat(), "matches": {}}
c = MFLClient.from_env(min_interval=1.2)
for mid in (3500910, 3500954, 3500999):
    rec = {}
    for path in (f"/matches/{mid}/report", f"/matches/{mid}"):
        try:
            d = c.get(path)
            if isinstance(d, dict):
                d = {k: v for k, v in d.items() if k not in ("commentaries", "possession", "events")}
            rec[path] = d
        except Exception as e:
            rec[path + "_error"] = f"{type(e).__name__}: {e}"
    out["matches"][mid] = rec
os.makedirs("research", exist_ok=True)
json.dump(out, open("research/mercs_check.json", "w"), indent=1, ensure_ascii=False, default=str)
