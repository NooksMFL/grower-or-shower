"""Read-only: confirm Meta Mercenaries (club 7) and list its recent matches.

Saves research/mercs_check.json with public match facts only.
"""
import json, os, sys
from datetime import datetime, timezone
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


def side(m, s):
    return {
        "name": pick(m, f"{s}SquadName", f"{s}Squad.club.name", f"{s}Squad.name", f"{s}Club.name", f"{s}.name", f"{s}TeamName"),
        "club_id": pick(m, f"{s}Squad.club.id", f"{s}Club.id", f"{s}ClubId", f"{s}.club.id"),
        "score": pick(m, f"{s}Score", f"score.{s}", f"{s}.score", f"{s}Goals"),
    }


def summary(m):
    return {"id": m.get("id"), "status": pick(m, "status", "matchStatus", "state"),
            "date": pick(m, "startDate", "date", "kickoff", "scheduledAt", "startedAt"),
            "competition": pick(m, "competition.name", "competitionName", "type"),
            "home": side(m, "home"), "away": side(m, "away")}


def main():
    c = MFLClient.from_env(min_interval=1.5)
    out = {"checked_at": datetime.now(timezone.utc).isoformat(), "attempts": []}
    try:
        club = c.get(f"/clubs/{CID}")
        out["club"] = {k: club.get(k) for k in ("id", "name", "city", "country", "division", "status")}
        out["club"]["stadium"] = (club.get("stadium") or {}).get("name") if isinstance(club.get("stadium"), dict) else club.get("stadium")
        squads = [s.get("id") for s in club.get("squads") or [] if isinstance(s, dict)]
        out["squad_ids"] = squads
    except MFLError as e:
        out["club_error"] = str(e); squads = []
    # Official reference (guide.playmfl.com/llms.txt): keep only match-related lines.
    try:
        import requests, re as _re
        doc = requests.get("https://guide.playmfl.com/llms.txt", timeout=20, headers={"User-Agent": "NooksMFL-tools/1.0"})
        out["doc_status"] = doc.status_code
        lines = doc.text.splitlines()
        links = [l for l in lines if _re.search(r"match|openapi|squad|club", l, _re.I)][:80]
        out["doc_lines"] = links
        for l in lines:
            m = _re.search(r"\((https?://[^)]+(openapi|api)[^)]*)\)", l, _re.I)
            if m and "doc_api_url" not in out: out["doc_api_url"] = m.group(1)
    except Exception as e:
        out["doc_error"] = type(e).__name__
    tries = []
    for sid in squads[:2]:
        tries += [("/matches", {"squadId": sid, "limit": 15}), ("/matches", {"squadId": sid, "past": "true", "limit": 15})]
    tries += [("/matches", {"clubId": CID, "limit": 15})]
    for sid in squads[:2]:
        tries += [(f"/squads/{sid}/matches", None), ("/matches/feed", {"squadId": sid, "limit": 25}),
                  ("/matches/feed", {"squadIds": sid, "limit": 25})]
    tries += [(f"/clubs/{CID}/matches", None), (f"/clubs/{CID}/matches/history", None),
              (f"/clubs/{CID}/schedule", None), ("/matches/feed", {"clubIds": CID, "limit": 25})]
    matches = []
    for path, params in tries:
        rec = {"route": path, "params": params}
        try:
            rows = [r for r in unwrap_list(c.request("GET", path, params=params)) if isinstance(r, dict)]
            rec["total"] = len(rows)
            rows = [r for r in rows if CID in (side(r, "home")["club_id"], side(r, "away")["club_id"])]
            rec["count"] = len(rows)
            if rows:
                rec["first_keys"] = sorted(rows[0].keys())[:50]
                if not matches:
                    matches = rows
        except MFLError as e:
            rec["error"] = str(e)
            if e.stop:
                out["attempts"].append(rec); break
        out["attempts"].append(rec)
        if matches:
            break
    matches.sort(key=lambda m: pick(m, "startDate", "date") or 0, reverse=True)
    out["matches"] = [summary(m) for m in matches[:15]]
    done = [m for m in matches if str(pick(m, "status", "matchStatus", "state") or "").upper() in ("ENDED", "FINISHED", "COMPLETED", "FULL_TIME", "PLAYED")]
    if done:
        try:
            detail = c.get(f"/matches/{done[0]['id']}")
            out["latest_detail_keys"] = sorted(detail.keys())[:80] if isinstance(detail, dict) else None
            out["latest_detail"] = detail
        except MFLError as e:
            out["latest_detail_error"] = str(e)
    os.makedirs("research", exist_ok=True)
    json.dump(out, open("research/mercs_check.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False, default=str)
    print(json.dumps({"club": out.get("club"), "matches": len(out["matches"])}))


if __name__ == "__main__":
    main()
