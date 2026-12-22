"""Read-only check: does MFL expose who was delegated to manage a club?

Runs in GitHub Actions (MFL cannot be reached from Copilot's sandbox).
Writes research/manager_history_probe.json with only status codes, field
names and staff-role summaries (role, person, dates). No tokens, wallets
or full response bodies are saved.
"""
import json, os, re, sys
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mfl import MFLClient, MFLError

CLUBS = {"Meta Mercenaries": 7, "Chennai Super Kings": 5567}
ROUTES = [
    "/clubs/{cid}",
    "/clubs/{cid}?withStaffContracts=true",
    "/clubs/{cid}/staff",
    "/clubs/{cid}/staff-contracts",
    "/clubs/{cid}/history",
    "/clubs/{cid}/managers",
]
ROLE_KEYS = ("title", "role")
DATE_RE = re.compile(r"(date|at|start|end|since|until|from|to)$", re.I)
NAME_KEYS = ("name", "username", "displayName", "nickname")


def person(obj):
    for key in ("user", "manager", "staff", "owner", "account", "profile"):
        v = obj.get(key)
        if isinstance(v, dict):
            n = next((v.get(k) for k in NAME_KEYS if v.get(k)), None)
            if n: return str(n)
    return next((str(obj[k]) for k in NAME_KEYS if obj.get(k)), None)


def staff_rows(node, out, path=""):
    if isinstance(node, dict):
        role = next((node[k] for k in ROLE_KEYS if isinstance(node.get(k), str) and node[k].isupper()), None)
        if role:
            out.append({"at": path or "/", "role": role, "person": person(node),
                        "dates": {k: v for k, v in node.items() if DATE_RE.search(k) and isinstance(v, (str, int))}})
        for k, v in node.items():
            staff_rows(v, out, f"{path}/{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node[:200]):
            staff_rows(v, out, f"{path}[{i}]")


def shape(node):
    if isinstance(node, dict): return sorted(node.keys())[:60]
    if isinstance(node, list): return {"list_length": len(node), "first_item_keys": shape(node[0]) if node else []}
    return type(node).__name__


def main():
    client = MFLClient.from_env(min_interval=2.0)
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "clubs": {}, "stopped": None}
    for club, cid in CLUBS.items():
        rows = report["clubs"][club] = []
        for route in ROUTES:
            path, _, query = route.format(cid=cid).partition("?")
            params = dict(p.split("=") for p in query.split("&")) if query else None
            entry = {"route": route}
            try:
                data = client.request("GET", path, params=params)
                staff = []; staff_rows(data, staff)
                entry.update(status=200, shape=shape(data), staff=staff[:50])
            except MFLError as e:
                entry.update(status=e.status, error=str(e))
                if e.stop:
                    rows.append(entry); report["stopped"] = str(e); break
            rows.append(entry)
        if report["stopped"]: break
    # Round 2: squads and wallet staff contracts (wallets are used, never saved).
    report["round2"] = {}
    if not report["stopped"]:
        for club, cid in CLUBS.items():
            rows = report["round2"][club] = []
            try:
                info = client.request("GET", f"/clubs/{cid}") or {}
            except MFLError as e:
                rows.append({"route": "/clubs/{cid}", "error": str(e)}); continue
            squads = info.get("squads") if isinstance(info.get("squads"), list) else []
            owner = info.get("ownedBy") if isinstance(info.get("ownedBy"), dict) else {}
            rows.append({"squads_shape": shape(squads), "ownedBy_keys": shape(owner)})
            targets = []
            for sq in squads[:3]:
                sid = sq.get("id") if isinstance(sq, dict) else None
                if sid:
                    targets += [(f"/squads/{sid}", None, "/squads/{sid}"), (f"/squads/{sid}/history", None, "/squads/{sid}/history")]
            wallet = owner.get("walletAddress")
            if wallet:
                targets.append(("/clubs", {"walletAddress": wallet, "withStaffContracts": "true"}, "/clubs?walletAddress=<owner>&withStaffContracts=true"))
            for path, params, label in targets:
                entry = {"route": label}
                try:
                    data = client.request("GET", path, params=params)
                    staff = []; staff_rows(data, staff)
                    entry.update(status=200, shape=shape(data), staff=staff[:60])
                except MFLError as e:
                    entry.update(status=e.status, error=str(e))
                    if e.stop:
                        rows.append(entry); report["stopped"] = str(e); break
                rows.append(entry)
            if report["stopped"]: break
    report["signed_in"] = bool(client.access)
    os.makedirs("research", exist_ok=True)
    with open("research/manager_history_probe.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1, ensure_ascii=False)
    print(json.dumps({c: [(r["route"], r.get("status"), len(r.get("staff", []))) for r in v] for c, v in report["clubs"].items()}))


if __name__ == "__main__":
    main()
