"""Link graph over stored analyses (NetworkX): which links, numbers, handles and files recur across cases.

Bipartite by construction: a *job* node (one analysed item) is joined to every *indicator* node it contained
(url, email, phone, upi, qr payment, file hash); a *case* node is joined to its jobs. Two jobs are related when
they share an indicator. Everything is exact matching on values we already extracted: a link between nodes shows
reuse, never who is behind it, and a "campaign" is only ever a PROPOSAL for an analyst to confirm or reject.

Owner scoping is applied when the graph is built: a normal user's graph contains only their own jobs and cases;
administrators may also include consented citizen reports (the "district view"). All SQL is parameterised.
"""
from __future__ import annotations

import re
import threading
from collections import Counter

import networkx as nx
from networkx.algorithms import community

from app.core.database import connect

INDICATOR_TYPES = {"url": "url", "email_candidate": "email", "phone_candidate": "phone", "upi_candidate": "upi",
                   "qr_upi_payment": "upi", "file_sha256": "file"}
MAX_JOBS = 2000
MAX_REPORTS = 2000
MAX_EGO_NODES, MAX_EGO_EDGES, MAX_DEPTH = 150, 400, 3
CACHE_SIZE = 64

_lock = threading.Lock()
_cache: dict[tuple, nx.Graph] = {}
_URL = re.compile(r"^https?://", re.I)
_PHONE = re.compile(r"^(?:\+?91[ -]?)?[6-9]\d{9}$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
_UPI = re.compile(r"^[A-Za-z0-9._-]{2,64}@[A-Za-z]{2,20}$")


def _kind_of(value: str) -> str:
    """Best guess for a free-text indicator (citizen reports store plain strings)."""
    v = value.strip()
    if _URL.match(v):
        return "url"
    if _PHONE.match(v.replace(" ", "")):
        return "phone"
    if _EMAIL.match(v) and "." in v.rsplit("@", 1)[1]:
        return "email"
    if _UPI.match(v):
        return "upi"
    if re.fullmatch(r"[0-9a-f]{64}", v, re.I):
        return "file"
    return "other"


def _norm(kind: str, value: str) -> str:
    v = value.strip()
    if kind == "phone":
        digits = re.sub(r"\D", "", v)
        return digits[-10:] if len(digits) >= 10 else digits
    if kind == "url":
        # Scheme and host are case-insensitive; the path and query are not, so /CaseA and /casea stay different links.
        match = re.match(r"^(https?)://([^/?#]*)(.*)$", v, re.I | re.S)
        if match:
            return f"{match.group(1).lower()}://{match.group(2).lower()}{match.group(3)}"
    return v.casefold()


def node_id(kind: str, value: str) -> str:
    return f"{kind}:{_norm(kind, value)}"


def fingerprint(owner: str | None, include_reports: bool) -> tuple:
    from app.services import case_store, public_store   # tables this module reads; creating them is idempotent
    case_store.ensure_schema()
    if include_reports:
        public_store.ensure_schema()
    with connect() as c:
        where, args = ("WHERE owner=%s", (owner,)) if owner else ("", ())
        jobs = c.execute(f"SELECT count(*), max(updated_at) FROM analysis_jobs {where}", args).fetchone()
        dec = c.execute("SELECT count(*), max(created_at) FROM decisions").fetchone()
        links = c.execute("SELECT count(*) FROM case_jobs").fetchone()[0]
        reports = c.execute("SELECT count(*), max(created_at) FROM citizen_reports").fetchone() if include_reports else (0, None)
    return (owner, include_reports, tuple(jobs), tuple(dec), links, tuple(reports))


def _load(owner: str | None, include_reports: bool) -> tuple[list, list, list]:
    where, args = ("AND j.owner=%s", (owner,)) if owner else ("", ())
    with connect() as c:
        jobs = c.execute(
            f"""SELECT j.id, j.owner, j.created_at, j.request->>'kind', j.result->'risk_assessment'->>'risk_level',
                       j.result->'observed_indicators', j.result->'media'->>'file_sha256',
                       (SELECT d.decision FROM decisions d WHERE d.job_id=j.id ORDER BY d.created_at DESC LIMIT 1),
                       j.result->'components'->'intent'->'predictions'->0->>'label'
                FROM analysis_jobs j WHERE j.status='succeeded' {where} ORDER BY j.created_at DESC LIMIT {MAX_JOBS}""", args).fetchall()
        cases = c.execute(
            f"""SELECT cs.id, cs.title, cs.status, cj.job_id FROM case_jobs cj JOIN cases cs ON cs.id=cj.case_id
                {"WHERE cs.owner=%s" if owner else ""}""", args).fetchall()
        reports = []
        if include_reports:
            reports = c.execute(
                f"SELECT reference, created_at, risk_level, scam_type, indicators FROM citizen_reports ORDER BY created_at DESC LIMIT {MAX_REPORTS}").fetchall()
    return jobs, cases, reports


def _add_indicator(g: nx.Graph, owner_node: str, kind: str, value: str) -> None:
    if not value or kind == "other":
        return
    nid = node_id(kind, value)
    if nid not in g:
        g.add_node(nid, kind=kind, label=value.strip()[:120], jobs=0)
    if not g.has_edge(owner_node, nid):
        g.add_edge(owner_node, nid, weight=1)
        g.nodes[nid]["jobs"] += 1


def build(owner: str | None, include_reports: bool = False) -> nx.Graph:
    """The graph for this scope, cached until the underlying data changes. `owner=None` means everyone's data
    and must only be requested for administrators."""
    key = fingerprint(owner, include_reports)
    with _lock:
        hit = _cache.get(key)
    if hit is not None:
        return hit
    jobs, cases, reports = _load(owner, include_reports)
    g = nx.Graph()
    for jid, jowner, created, kind, level, indicators, sha, decision, intent in jobs:
        n = f"job:{jid}"
        g.add_node(n, kind="job", label=f"{kind or 'item'} · {str(created)[:16]}", risk=level or "insufficient_evidence",
                   decision=decision, scam_type=intent, owner=jowner, job_kind=kind, at=str(created)[:10])
        for ind in indicators or []:
            k = INDICATOR_TYPES.get(ind.get("type"))
            if k:
                _add_indicator(g, n, k, ind.get("normalized") or ind.get("value") or "")
        if sha:
            _add_indicator(g, n, "file", sha)
    for cid, title, status, jid in cases:
        n = f"case:{cid}"
        if n not in g:
            g.add_node(n, kind="case", label=title[:80], status=status)
        if f"job:{jid}" in g:
            g.add_edge(n, f"job:{jid}", weight=1)
    for ref, created, level, scam, indicators in reports:
        n = f"report:{ref}"
        g.add_node(n, kind="report", label=f"{ref} · {str(created)[:10]}", risk=level or "insufficient_evidence", scam_type=scam, at=str(created)[:10])
        for v in indicators or []:
            _add_indicator(g, n, _kind_of(str(v)), str(v))
    with _lock:
        if len(_cache) >= CACHE_SIZE:
            _cache.pop(next(iter(_cache)))
        _cache[key] = g
    return g


def clear_cache() -> None:
    with _lock:
        _cache.clear()


def resolve(g: nx.Graph, text: str) -> str | None:
    """Map what a person typed (job id, reference, URL, number, handle, hash, or part of a link) to a node."""
    t = text.strip()
    if not t:
        return None
    low = t.casefold()
    for candidate in (t, f"job:{t}", f"report:{t.upper()}", f"case:{t}", *[node_id(k, t) for k in ("url", "email", "phone", "upi", "file")]):
        if candidate in g:
            return candidate
    matches = [(n, d) for n, d in g.nodes(data=True) if d.get("kind") not in ("job", "case", "report") and low in str(d.get("label", "")).casefold()]
    return max(matches, key=lambda m: m[1].get("jobs", 0))[0] if matches else None


def _public(g: nx.Graph, n: str, depth: int | None = None) -> dict:
    d = g.nodes[n]
    out = {"id": n, "kind": d.get("kind"), "label": d.get("label"), "degree": g.degree(n)}
    for k in ("risk", "decision", "scam_type", "status", "jobs"):
        if d.get(k) is not None:
            out[k] = d[k]
    if depth is not None:
        out["hop"] = depth
    return out


def ego(g: nx.Graph, entity: str, depth: int = 2) -> dict:
    """Neighbourhood of one node, breadth-first, capped in hops, nodes and edges (reports when truncated)."""
    node = resolve(g, entity)
    if node is None:
        return {"found": False, "root": entity, "nodes": [], "edges": [], "truncated": False}
    depth = max(1, min(depth, MAX_DEPTH))
    dist = nx.single_source_shortest_path_length(g, node, cutoff=depth)
    ordered = sorted(dist, key=lambda n: (dist[n], -g.degree(n)))
    keep = ordered[:MAX_EGO_NODES]
    keep_set = set(keep)
    edges = [{"source": u, "target": v, "weight": d.get("weight", 1)} for u, v, d in g.subgraph(keep_set).edges(data=True)]
    return {"found": True, "root": node, "depth": depth, "nodes": [_public(g, n, dist[n]) for n in keep], "edges": edges[:MAX_EGO_EDGES],
            "truncated": len(ordered) > len(keep) or len(edges) > MAX_EGO_EDGES}


def hubs(g: nx.Graph, top: int = 10) -> list[dict]:
    """Indicators that appear in the most analyses: the reused links, numbers and handles."""
    ranked = sorted((n for n, d in g.nodes(data=True) if d.get("kind") not in ("job", "case", "report") and d.get("jobs", 0) >= 2),
                    key=lambda n: (-g.nodes[n]["jobs"], n))
    return [{**_public(g, n), "analyses": g.nodes[n]["jobs"]} for n in ranked[:top]]


def campaigns(g: nx.Graph, top: int = 10) -> list[dict]:
    """PROPOSED groups: connected sets of analyses that share at least one indicator. Large groups are split by
    modularity. An analyst must confirm; nothing here establishes a campaign by itself."""
    work = nx.Graph(g)
    work.remove_nodes_from([n for n, d in g.nodes(data=True) if d.get("kind") == "case"])   # case grouping is the analyst's, not evidence
    groups = []
    for comp in nx.connected_components(work):
        parts = [set(comp)]
        if len(comp) > 60:
            parts = [set(p) for p in community.greedy_modularity_communities(work.subgraph(comp))]
        groups.extend(parts)
    out = []
    for i, nodes in enumerate(groups):
        items = [n for n in nodes if g.nodes[n].get("kind") in ("job", "report")]
        shared = [n for n in nodes if g.nodes[n].get("kind") not in ("job", "case", "report") and
                  sum(1 for m in g.neighbors(n) if m in nodes) >= 2]
        if len(items) < 2 or not shared:
            continue
        levels = Counter(g.nodes[n].get("risk") for n in items)
        decisions = Counter(g.nodes[n].get("decision") for n in items if g.nodes[n].get("decision"))
        types = Counter(g.nodes[n].get("scam_type") for n in items if g.nodes[n].get("scam_type"))
        shared.sort(key=lambda n: -g.nodes[n].get("jobs", 0))
        out.append({
            "id": f"candidate-{i + 1}", "status": "proposed", "size": len(items),
            "items": [n for n in items][:50], "shared_indicators": [_public(g, n) for n in shared[:8]],
            "risk_levels": dict(levels), "decisions": dict(decisions), "scam_types": dict(types),
            "reasons": [f"{len(items)} analyses share {len(shared)} indicator(s), for example {g.nodes[shared[0]]['label']}"],
            "needs": "Analyst confirmation. Shared indicators show reuse, not who is behind it.",
        })
    out.sort(key=lambda c: (-c["size"], c["id"]))
    return out[:top]


def summary(g: nx.Graph) -> dict:
    kinds = Counter(d.get("kind") for _, d in g.nodes(data=True))
    return {"nodes": g.number_of_nodes(), "edges": g.number_of_edges(), "by_kind": dict(kinds),
            "indicators_reused": sum(1 for _, d in g.nodes(data=True) if d.get("jobs", 0) >= 2)}


def overview(g: nx.Graph, cap: int = 150) -> dict:
    """A drawable slice of the whole graph: reused indicators and the analyses around them first, then the best
    connected remaining nodes, up to `cap` nodes."""
    keep: dict[str, None] = {}
    reused = sorted((n for n, d in g.nodes(data=True) if d.get("kind") not in ("job", "case", "report") and d.get("jobs", 0) >= 2),
                    key=lambda n: (-g.nodes[n]["jobs"], n))
    for n in reused:
        for m in [n, *g.neighbors(n)]:
            if len(keep) < cap:
                keep[m] = None
    for n in sorted((n for n in g.nodes if g.degree(n) > 0), key=lambda n: (-g.degree(n), n)):
        if len(keep) >= cap:
            break
        keep.setdefault(n, None)
    nodes = list(keep)
    edges = [{"source": u, "target": v, "weight": d.get("weight", 1)} for u, v, d in g.subgraph(nodes).edges(data=True)]
    return {"nodes": [_public(g, n) for n in nodes], "edges": edges[:MAX_EGO_EDGES], "truncated": g.number_of_nodes() > len(nodes)}
