"""Read-only: Meta Mercenaries (club 7) latest competitive result.

Saves research/mercs_check.json with public match facts only.
"""
import json, os, sys
from datetime import datetime, timezone
import requests
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mfl import MFLClient, MFLError, unwrap_list

CID = 7


def pick(d, *keys):
    for k in keys:
        cur = d
        for part in k.split("."):
            cur = cur.get(part) if isinstance(cur, dict) else None
        if cur not in (None, ""):
            return cur
    return None


def summary(m):
    return {"id": m.get("id"), "status": m.get("status"), "type": m.get("type"),
            "date": pick(m, "startDate", "createdDateTime"),
            "competition": pick(m, "competition.name"),
            "home": m.get("homeTeamName"), "home_score": m.get("homeScore"), "home_coach": m.get("homeCoach"),
            "away": m.get("awayTeamName"), "away_score": m.get("awayScore"), "away_coach": m.get("awayCoach"),
            "home_squad_id": pick(m, "homeSquad.id"), "away_squad_id": pick(m, "awaySquad.id")}


def ts(v):
    if isinstance(v, (int, float)): return v / 1000
    try: return datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()
    except Exception: return 0


def main():
    c = MFLClient.from_env(min_interval=1.2)
    out = {"checked_at": datetime.now(timezone.utc).isoformat(), "attempts": []}
    club = c.get(f"/clubs/{CID}")
    out["club"] = {k: club.get(k) for k in ("id", "name", "city", "country", "division")}
    sid = next(s.get("id") for s in club.get("squads") or [] if isinstance(s, dict))
    out["squad_id"] = sid
    # Learn /matches parameters from MFL's official OpenAPI spec.
    names = []
    try:
        spec = requests.get("https://api.playmfl.com/openapi.json", timeout=20, headers={"User-Agent": "NooksMFL-tools/1.0"}).json()
        op = (spec.get("paths", {}).get("/matches") or {}).get("get") or {}
        names = [p.get("name") for p in op.get("parameters", []) if isinstance(p, dict)]
        out["matches_params"] = [{"name": p.get("name"), "schema": p.get("schema"), "desc": (p.get("description") or "")[:120]} for p in op.get("parameters", []) if isinstance(p, dict)]
    except Exception as e:
        out["spec_error"] = type(e).__name__
    combos = []
    base = {"squadId": sid, "limit": 20}
    if "past" in names: combos.append({**base, "past": "true"})
    if "sorts" in names: combos.append({**base, "sorts": "startDate", "sortsOrders": "DESC"})
    if "past" in names and "sorts" in names: combos.append({**base, "past": "true", "sorts": "startDate", "sortsOrders": "DESC"})
    if "onlyCompetitive" in names: combos.append({**base, "onlyCompetitive": "true", "past": "true"})
    combos.append({**base, "past": "true"})
    best = []
    for params in combos:
        rec = {"params": params}
        try:
            rows = [r for r in unwrap_list(c.get("/matches", **params)) if isinstance(r, dict)]
            rec["count"] = len(rows)
            rec["newest"] = max((pick(r, "startDate", "createdDateTime") for r in rows), key=ts, default=None)
            if rows and ts(rec["newest"]) > max((ts(pick(r, "startDate", "createdDateTime")) for r in best), default=0):
                best = rows
        except MFLError as e:
            rec["error"] = str(e)
            if e.stop: out["attempts"].append(rec); break
        out["attempts"].append(rec)
    best.sort(key=lambda r: ts(pick(r, "startDate", "createdDateTime")), reverse=True)
    out["matches"] = [summary(m) for m in best[:12]]
    done = [m for m in best if m.get("status") == "ENDED" and m.get("type") != "FRIENDLY"]
    if done:
        m = done[0]
        out["latest"] = summary(m)
        out["latest"]["raw_keys"] = sorted(m.keys())
        det = c.get(f"/matches/{m['id']}")
        events = det.get("events") or []
        goals = [e for e in events if e.get("type") == "goal"]
        cards = [e for e in events if e.get("type") in ("fouls.yellowCard", "fouls.redCard")]
        ids = {e["data"].get("scorer") for e in goals} | {e["data"].get("player") for e in cards}
        names_by_id = {}
        for pid in [i for i in ids if i][:20]:
            try:
                p = c.get(f"/players/{pid}")
                meta = (p.get("player") or p).get("metadata") or {}
                club_name = pick(p, "player.activeContract.club.name", "activeContract.club.name")
                names_by_id[pid] = {"name": f"{meta.get('firstName','')} {meta.get('lastName','')}".strip(), "club": club_name,
                                    "positions": meta.get("positions")}
            except MFLError as e:
                if e.stop: break
        out["latest"]["goals"] = [{"minute": (e.get("time") or 0) // 60 + 1, "scorer_id": e["data"].get("scorer"),
                                   "side": e["data"].get("side"), "data": e.get("data")} for e in goals]
        out["latest"]["cards"] = [{"minute": (e.get("time") or 0) // 60 + 1, "type": e["type"], "player_id": e["data"].get("player")} for e in cards]
        out["latest"]["players"] = names_by_id
        out["latest"]["possession_sample"] = (det.get("possession") or [])[-1:] 
        counts = {}
        for e in events: counts[e.get("type")] = counts.get(e.get("type"), 0) + 1
        out["latest"]["event_counts"] = counts
        out["latest"]["shots_by_side"] = {}
        for e in events:
            if e.get("type") == "shot.start":
                s = str((e.get("data") or {}).get("side")); out["latest"]["shots_by_side"][s] = out["latest"]["shots_by_side"].get(s, 0) + 1
        out["latest"]["start_event"] = next((e for e in events if e.get("type") == "match.start"), None)
        out["latest"]["commentary_sample"] = [x for x in (det.get("commentaries") or [])[:2]]
    os.makedirs("research", exist_ok=True)
    json.dump(out, open("research/mercs_check.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False, default=str)
    print(json.dumps(out.get("latest", {}).get("id")))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        import traceback
        os.makedirs("research", exist_ok=True)
        tb = traceback.format_exc().splitlines()[-8:]
        json.dump({"checked_at": datetime.now(timezone.utc).isoformat(), "failed": type(exc).__name__,
                   "where": tb}, open("research/mercs_check.json", "w"), indent=1)
