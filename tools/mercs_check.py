"""Read-only: Meta Mercenaries kits and the ús Abe result (match 3500954)."""
import json, os, sys
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mfl import MFLClient

out = {"checked_at": datetime.now(timezone.utc).isoformat()}
c = MFLClient.from_env(min_interval=1.2)
for key, fn in (("club_kits", lambda: c.get("/clubs/7").get("kits")),
                ("kits", lambda: c.get("/clubs/7/kits")),
                ("match", lambda: {k: v for k, v in c.get("/matches/3500954").items() if k not in ("commentaries", "possession")})):
    try: out[key] = fn()
    except Exception as e: out[key + "_error"] = f"{type(e).__name__}: {e}"
m = out.get("match") or {}
out["goals"] = [e for e in m.get("events") or [] if e.get("type") == "goal"]
out["status"] = m.get("status")
out.pop("match", None)
os.makedirs("research", exist_ok=True)
json.dump(out, open("research/mercs_check.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False, default=str)
