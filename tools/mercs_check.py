"""Read-only: shape of the Diamond League schedule/results for the website's live league feed."""
import json, os, sys
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mfl import MFLClient

def shape(x, depth=0):
    if depth > 4: return type(x).__name__
    if isinstance(x, dict): return {k: shape(v, depth + 1) for k, v in list(x.items())[:25]}
    if isinstance(x, list): return [len(x), shape(x[0], depth + 1) if x else None]
    return x if isinstance(x, (int, float, bool)) or x is None else str(x)[:40]

out = {"checked_at": datetime.now(timezone.utc).isoformat()}
c = MFLClient(None, min_interval=1.2)  # deliberately no token: the website calls MFL anonymously
for key, path in (("schedule", "/competitions/22384"), ("results", "/competitions/22384/results")):
    try:
        d = c.get(path)
        out[key] = shape(d.get("schedule") if key == "schedule" else d)
        if key == "schedule":
            g = d["schedule"]["stages"][0]["groups"][0]
            out["members_first"] = g["members"][:2]
            out["round0_raw"] = g["rounds"][0]
            out["round4_raw"] = g["rounds"][4] if len(g["rounds"]) > 4 else None
            out["nb_rounds"] = len(g["rounds"])
    except Exception as e:
        out[key + "_error"] = f"{type(e).__name__}: {e}"
os.makedirs("research", exist_ok=True)
json.dump(out, open("research/mercs_check.json", "w"), indent=1, ensure_ascii=False, default=str)
