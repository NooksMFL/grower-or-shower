"""Read-only: Meta Mercenaries (club 7) next fixture and league table.

Saves research/mercs_check.json with public facts only. Every step is
guarded so a failure is recorded instead of ending the run silently.
"""
import json, os, sys, traceback
from datetime import datetime, timezone
import requests
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mfl import MFLClient, MFLError, unwrap_list

CID = 7
out = {"checked_at": datetime.now(timezone.utc).isoformat(), "steps": []}


def step(name, fn):
    try:
        val = fn(); out["steps"].append({"step": name, "ok": True}); return val
    except Exception as e:
        out["steps"].append({"step": name, "ok": False, "error": f"{type(e).__name__}: {str(e)[:200]}",
                             "where": traceback.format_exc().splitlines()[-3:]})
        return None


def ts(v):
    if isinstance(v, (int, float)): return v / 1000
    try: return datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()
    except Exception: return 0


def summary(m):
    comp = m.get("competition") if isinstance(m.get("competition"), dict) else {}
    return {"id": m.get("id"), "status": m.get("status"), "type": m.get("type"),
            "date": m.get("startDate") or m.get("createdDateTime"),
            "competition": comp.get("name"), "competition_id": comp.get("id"),
            "home": m.get("homeTeamName"), "home_score": m.get("homeScore"), "home_coach": m.get("homeCoach"),
            "away": m.get("awayTeamName"), "away_score": m.get("awayScore"), "away_coach": m.get("awayCoach")}


def main():
    c = MFLClient.from_env(min_interval=1.2)
    club = step("club", lambda: c.get(f"/clubs/{CID}")) or {}
    sid = next((s.get("id") for s in club.get("squads") or [] if isinstance(s, dict)), 22)
    out["club"] = {k: club.get(k) for k in ("id", "name", "division")}
    spec = step("spec", lambda: c.get("/openapi.json")) or {}
    paths = spec.get("paths") or {}
    out["paths"] = sorted(p for p in paths if any(w in p for w in ("match", "competition", "standing", "squad", "club")))
    mp = [p for p in ((paths.get("/matches") or {}).get("get") or {}).get("parameters", []) if isinstance(p, dict)]
    out["matches_params"] = [{"name": p.get("name"), "schema": p.get("schema"), "desc": (p.get("description") or "")[:100]} for p in mp]
    names = {p.get("name") for p in mp}
    combos = [{"squadId": sid, "upcoming": "true", "live": "true", "limit": 10},
              {"squadId": sid, "past": "true", "onlyCompetitions": "true", "limit": 15}]
    if "sorts" in names: combos.append({"squadId": sid, "sorts": "startDate", "sortsOrders": "DESC", "limit": 30})
    allm = {}
    out["attempts"] = []
    for params in combos:
        rows = None
        try:
            rows = [r for r in unwrap_list(c.get("/matches", **params)) if isinstance(r, dict)]
            out["attempts"].append({"params": params, "count": len(rows)})
        except MFLError as e:
            out["attempts"].append({"params": params, "error": str(e)})
            if e.stop: break
        for r in rows or []: allm[r.get("id")] = r
    now = datetime.now(timezone.utc).timestamp()
    ms = sorted(allm.values(), key=lambda r: ts(r.get("startDate") or r.get("createdDateTime")))
    upcoming = [m for m in ms if m.get("status") not in ("ENDED", "CANCELED") and m.get("type") != "FRIENDLY"]
    recent = [m for m in ms if m.get("status") == "ENDED" and m.get("type") != "FRIENDLY"]
    out["upcoming"] = [summary(m) for m in upcoming[:6]]
    out["recent"] = [summary(m) for m in recent[-6:]]
    comp_id = next((s["competition_id"] for s in out["upcoming"] + out["recent"][::-1] if s.get("competition_id") and "League" in str(s.get("competition") or "") or s.get("type") == "LEAGUE"), None)
    if comp_id is None:
        comp_id = next((s["competition_id"] for s in out["upcoming"] + out["recent"][::-1] if s.get("competition_id")), None)
    out["league_competition_id"] = comp_id
    if comp_id:
        comp = step("competition", lambda: c.get(f"/competitions/{comp_id}")) or {}
        out["competition_keys"] = sorted(comp.keys()) if isinstance(comp, dict) else None
        out["competition"] = {k: comp.get(k) for k in ("id", "name", "type", "status", "startingDate", "nbRounds", "currentRound") if isinstance(comp, dict)}
        table = None
        for path in [p.replace("{id}", str(comp_id)).replace("{competitionId}", str(comp_id)) for p in out["paths"] if "standing" in p or "ranking" in p] or [f"/competitions/{comp_id}/standings"]:
            if "{" in path: continue
            table = step(f"table {path}", lambda path=path: c.get(path))
            if table: break
        if not table and isinstance(comp, dict):
            table = comp.get("standings") or comp.get("schedule") and None
        rows = unwrap_list(table, ("data", "standings", "items", "results", "rows")) if table is not None else []
        out["table_first_keys"] = sorted(rows[0].keys()) if rows and isinstance(rows[0], dict) else None
        out["table"] = rows[:20]
    def params_of(path):
        return [{"name": p.get("name"), "in": p.get("in"), "required": p.get("required"), "schema": p.get("schema")}
                for p in ((paths.get(path) or {}).get("get") or {}).get("parameters", []) if isinstance(p, dict)]
    out["standings_params"] = {k: params_of(k) for k in ("/competitions/{competitionId}/standings", "/clubs/{clubId}/standings")}
    if comp_id:
        for path, params in ((f"/clubs/{CID}/standings", None), (f"/competitions/{comp_id}/standings", {"clubId": CID}),
                             (f"/competitions/{comp_id}/standings", {"squadId": sid})):
            t = step(f"table {path} {params}", lambda path=path, params=params: c.request("GET", path, params=params))
            if t:
                rows = unwrap_list(t, ("data", "standings", "items", "results", "rows")) or (t if isinstance(t, list) else [])
                out["table_source"] = [path, params]
                out["table_raw_keys"] = sorted(t.keys()) if isinstance(t, dict) else None
                out["table"] = rows[:24] if rows else t
                break


if __name__ == "__main__":
    step("main", main)
    os.makedirs("research", exist_ok=True)
    json.dump(out, open("research/mercs_check.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False, default=str)
