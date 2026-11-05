"""Copilot LLM layer (mocked HTTP), help bot, entity extraction, bulk parsing and the graph logic. No database."""
import json

import httpx
import pytest

from app.api.routes.insight import parse_bulk
from app.services import copilot_llm as llm, copilot_service as cs, graph_service as gs, help_bot

SECRET = "AIza-secret-key-1234567890"


def reply(status=200, body=None, headers=None):
    return httpx.Response(status, json=body if body is not None else {}, headers=headers or {})


def gemini_ok(text):
    return reply(200, {"candidates": [{"content": {"parts": [{"text": text}]}}], "usageMetadata": {"promptTokenCount": 5, "candidatesTokenCount": 7}})


def groq_ok(text):
    return reply(200, {"choices": [{"message": {"content": text}}], "usage": {"prompt_tokens": 3, "completion_tokens": 4}})


@pytest.fixture(autouse=True)
def env(monkeypatch):
    for name in list(__import__("os").environ):
        if name.startswith(("GEMINI_", "GROQ_", "COPILOT_")):
            monkeypatch.delenv(name)
    llm.reset_for_tests()
    return monkeypatch


def enable(env, gemini=("g1",), groq=()):
    env.setenv("COPILOT_LLM_ENABLED", "true")
    for i, k in enumerate(gemini, 1):
        env.setenv(f"GEMINI_API_KEY_{i}", k)
    for i, k in enumerate(groq, 1):
        env.setenv(f"GROQ_API_KEY_{i}", k)


def test_off_by_default_and_without_keys(env):
    assert llm.enabled() is False
    env.setenv("COPILOT_LLM_ENABLED", "true")
    assert llm.enabled() is False            # enabled flag alone is not enough
    ok, parsed, meta = llm.generate_json("s", "u")
    assert (ok, parsed) == (False, None) and "disabled" in meta["error"]


def test_gemini_success_sends_key_in_header_and_tracks_tokens(env):
    enable(env, gemini=(SECRET,))
    seen = {}

    def post(url, headers, body, timeout):
        seen.update(url=url, headers=headers, body=body, timeout=timeout)
        return gemini_ok('{"answer": "ok"}')

    env.setattr(llm, "_post", post)
    ok, parsed, meta = llm.generate_json("sys", "user")
    assert ok and parsed == {"answer": "ok"} and meta["provider"] == "gemini" and meta["key"] == "GEMINI_1"
    assert seen["headers"]["x-goog-api-key"] == SECRET and SECRET not in seen["url"] and 0 < seen["timeout"] <= llm.TOTAL_DEADLINE
    assert seen["body"]["generationConfig"]["responseMimeType"] == "application/json"
    assert SECRET not in json.dumps(meta) and SECRET not in json.dumps(llm.status())
    assert llm.status()["usage"]["gemini/gemini-2.5-flash"] == {"calls": 1, "prompt_tokens": 5, "completion_tokens": 7}


def test_rate_limit_rotates_to_the_next_key_then_provider(env):
    enable(env, gemini=("g1", "g2"), groq=("q1",))
    calls = []

    def post(url, headers, body, timeout):
        key = headers.get("x-goog-api-key") or headers["Authorization"]
        calls.append(key)
        return reply(429, headers={"retry-after": "30"}) if key in ("g1", "g2") else groq_ok('{"answer": "from groq"}')

    env.setattr(llm, "_post", post)
    ok, parsed, meta = llm.generate_json("s", "u")
    assert ok and meta["provider"] == "groq" and calls[:2] == ["g1", "g2"]
    calls.clear()
    llm.generate_json("s", "u")
    assert "g1" not in calls and "g2" not in calls     # cooling down: not hammered again


def test_rejected_key_is_skipped_for_every_model(env):
    enable(env, gemini=("bad", "good"))
    calls = []

    def post(url, headers, body, timeout):
        calls.append((headers["x-goog-api-key"], url))
        return reply(401) if headers["x-goog-api-key"] == "bad" else gemini_ok('{"a": 1}')

    env.setattr(llm, "_post", post)
    ok, parsed, meta = llm.generate_json("s", "u")
    assert ok and sum(1 for k, _ in calls if k == "bad") == 1
    llm.generate_json("s", "u")
    assert sum(1 for k, _ in calls if k == "bad") == 1


def test_malformed_json_falls_through_to_the_next_model(env):
    enable(env)
    texts = iter(["not json at all", '```json\n{"answer": "fenced"}\n```'])
    env.setattr(llm, "_post", lambda *a: gemini_ok(next(texts)))
    ok, parsed, meta = llm.generate_json("s", "u")
    assert ok and parsed == {"answer": "fenced"} and meta["model"] == "gemini-2.5-flash-lite"


def test_timeout_and_server_errors_fail_cleanly_to_none(env):
    enable(env)

    def boom(*a):
        raise httpx.ReadTimeout("slow")

    env.setattr(llm, "_post", boom)
    assert llm.generate_json("s", "u")[0] is False
    llm.reset_for_tests()
    env.setattr(llm, "_post", lambda *a: reply(503))
    ok, parsed, meta = llm.generate_json("s", "u")
    assert (ok, parsed) == (False, None) and "503" in meta["error"]


def test_provider_order_and_model_overrides(env):
    enable(env, gemini=("g",), groq=("q",))
    env.setenv("COPILOT_LLM_PROVIDERS", "groq,gemini")
    env.setenv("GROQ_MODELS", "my-model")
    seen = []
    env.setattr(llm, "_post", lambda url, h, b, t: seen.append(b.get("model")) or groq_ok('{"x": 1}'))
    llm.generate_json("s", "u")
    assert seen == ["my-model"]


def test_grounding_rejects_invented_numbers_and_safety_claims():
    facts = '{"records": [{"total": 12, "high": 3}]}'
    assert llm.grounded("You have 12 analyses and 3 are high risk.", facts)
    assert not llm.grounded("You have 15 analyses.", facts)
    assert not llm.grounded("This link is safe to open.", facts)
    assert not llm.grounded("It seems legitimate.", facts)
    assert not llm.grounded("", facts) and not llm.grounded("x" * 2000, facts)


def test_llm_phrasing_is_used_only_when_valid_and_never_changes_facts(env):
    enable(env)
    envelope = lambda: {"question": "summary", "language": "en", "intent": "summary", "mode": "rules", "answer": "You have 12 analyses: 3 high risk.", "records": [{"total": 12, "high": 3}]}
    env.setattr(llm, "_post", lambda *a: gemini_ok('{"answer": "Of your 12 analyses, 3 are high risk."}'))
    assert cs.phrase_with_llm(envelope(), [])["mode"] == "llm"
    env.setattr(llm, "_post", lambda *a: gemini_ok('{"answer": "You have 99 analyses."}'))
    out = cs.phrase_with_llm(envelope(), [])
    assert out["mode"] == "rules" and out["answer"] == "You have 12 analyses: 3 high risk."
    env.setattr(llm, "_post", lambda *a: gemini_ok('{"answer": "All of them are completely safe."}'))
    assert cs.phrase_with_llm(envelope(), [])["mode"] == "rules"


def test_llm_never_sees_raw_contact_details(env):
    enable(env)
    sent = []
    env.setattr(llm, "_post", lambda url, h, b, t: sent.append(json.dumps(b)) or gemini_ok('{"answer": "ok"}'))
    cs.phrase_with_llm({"question": "q", "language": "en", "intent": "hubs", "mode": "rules", "answer": "a",
                        "records": [{"label": "9876543210"}, {"label": "victim.name@gmail.com"}]}, [])
    assert "9876543210" not in sent[0] and "victim.name@gmail.com" not in sent[0]


# --- entities, intents, help bot, bulk parsing ---------------------------------------------------------------

def test_entity_extraction():
    text = "check http://evil.example/x?a=1, call 98765 43210, pay pay.me@ybl or mail a@b.co ref SK-AB12CD34 job 123e4567-e89b-12d3-a456-426614174000"
    kinds = dict((k, v) for k, v in cs.extract_entities(text))
    assert kinds["url"] == "http://evil.example/x?a=1" and kinds["phone"].replace(" ", "") == "9876543210"
    assert kinds["upi"] == "pay.me@ybl" and kinds["email"] == "a@b.co" and kinds["report"] == "SK-AB12CD34" and kinds["job"].startswith("123e4567")
    assert cs.extract_entities("how many scams did I see") == []
    assert cs.extract_entities("what do you know about smoke-kyc.example") == [("url", "smoke-kyc.example")]
    assert cs.extract_entities("mail a@b.co and see http://x.example/p") == [("url", "http://x.example/p"), ("email", "a@b.co")]   # no double counting
    assert cs.extract_entities("e.g. the 3.5 version, i.e. fine") == []


def test_intents_in_three_languages():
    assert cs.intent_of("give me a summary") == "summary"
    assert cs.intent_of("show recent high risk items") == "recent"
    assert cs.intent_of("are any linked") == "campaigns"
    assert cs.intent_of("which links are reused") == "hubs"
    assert cs.intent_of("सारांश दिखाओ") == "summary" and cs.intent_of("સારાંશ બતાવો") == "summary"
    assert cs.intent_of("hello") == "help"


def test_question_text_never_reaches_sql(monkeypatch):
    seen = []

    class Cur:
        def fetchall(self): return []
        def fetchone(self): return (0,)

    class Conn:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def execute(self, sql, args=()): seen.append((sql, args)); return Cur()

    monkeypatch.setattr(cs, "connect", lambda: Conn())
    import networkx as nx
    g = nx.Graph()
    g.add_node("job:1", kind="job")
    monkeypatch.setattr(cs.graph_service, "build", lambda *a, **k: g)
    cs.answer("u", "u", "recent high risk'; DROP TABLE analysis_jobs;--")
    assert seen and all("DROP" not in sql and "analysis_jobs;--" not in sql for sql, _ in seen)


def test_help_bot_answers_in_the_chosen_language_and_refuses_to_guess():
    en = help_bot.ask("I gave my OTP to a caller what should I do", "en")
    assert en["matched"] and "1930" in en["answer"] and en["source"] == "faq:shared_otp"
    hi = help_bot.ask("मैंने अपना OTP दे दिया", "hi")
    assert hi["matched"] and hi["source"] == "faq:shared_otp" and "बैंक" in hi["answer"]
    gu = help_bot.ask("કોઈએ ડિજિટલ અરેસ્ટની ધમકી આપી", "gu")
    assert gu["source"] == "faq:digital_arrest"
    none = help_bot.ask("recipe for chocolate cake", "en")
    assert none["matched"] is False and "1930" in none["answer"]
    assert help_bot.ask("what is the helpline number", "en")["source"] == "faq:helpline"
    assert len(help_bot.suggestions("gu")) == 6


def test_bulk_parsing_csv_json_and_limits():
    rows, skipped = parse_bulk("d.csv", b"id,Message,kind\n1,Your KYC expired http://x.example,message\n2,,message\n3,http://a.example/p,\n")
    assert [r["kind"] for r in rows] == ["message", "url"] and skipped == [{"row": 2, "reason": "empty text"}]
    rows, _ = parse_bulk("d.json", json.dumps(["hello there", {"kind": "email", "text": "Dear user"}, {"text": "x"}]).encode())
    assert [r["kind"] for r in rows] == ["message", "email", "message"]
    with pytest.raises(ValueError):
        parse_bulk("d.csv", b"foo,bar\n1,2\n")
    many = ("text\n" + "\n".join(f"m{i}" for i in range(250))).encode()
    rows, skipped = parse_bulk("m.csv", many)
    assert len(rows) == 200 and len(skipped) == 50


# --- graph logic on a synthetic dataset -----------------------------------------------------------------------

def job(i, level, indicators, decision=None, scam=None):
    return (f"{i:08d}-0000-0000-0000-000000000000", "ana", f"2026-10-31 10:{i:02d}", "message", level,
            [{"type": t, "normalized": v} for t, v in indicators], None, decision, scam)


@pytest.fixture
def graph(monkeypatch):
    rows = [job(1, "high", [("url", "http://evil.example/a"), ("phone_candidate", "9876543210")], "confirmed_fraud", "Fake KYC"),
            job(2, "high", [("url", "http://evil.example/a")], None, "Fake KYC"),
            job(3, "low", [("upi_candidate", "pay@ybl")]),
            job(4, "medium", [("phone_candidate", "9876543210"), ("upi_candidate", "pay@ybl")]),
            job(5, "insufficient_evidence", [("url", "http://solo.example/")])]
    monkeypatch.setattr(gs, "fingerprint", lambda *a: ("fixture",))
    monkeypatch.setattr(gs, "_load", lambda owner, rep: (rows, [("c1", "Wave", "open", rows[0][0])], [("SK-0000AAAA", "2026-10-30", "high", "Fake KYC", ["http://evil.example/a", "9876543210"])]))
    gs.clear_cache()
    return gs.build("ana", include_reports=True)


def test_graph_links_jobs_through_shared_indicators(graph):
    assert graph.nodes["url:http://evil.example/a"]["jobs"] == 3        # two jobs plus the citizen report
    assert graph.has_edge("job:00000001-0000-0000-0000-000000000000", "case:c1")
    assert {h["label"] for h in gs.hubs(graph)} >= {"http://evil.example/a", "9876543210"}


def test_campaigns_are_proposals_with_reasons(graph):
    groups = gs.campaigns(graph)
    assert groups and all(g["status"] == "proposed" and "Analyst confirmation" in g["needs"] for g in groups)
    big = groups[0]
    assert big["size"] >= 4 and big["decisions"] == {"confirmed_fraud": 1} and big["scam_types"]["Fake KYC"] >= 2
    assert not any("job:00000005" in item for g in groups for item in g["items"])      # a lone item is not a campaign


def test_ego_resolution_depth_and_caps(graph):
    tree = gs.ego(graph, "evil.example", depth=1)                         # partial link text resolves
    assert tree["found"] and tree["root"] == "url:http://evil.example/a" and tree["depth"] == 1
    assert {n["kind"] for n in tree["nodes"]} == {"url", "job", "report"}
    assert gs.ego(graph, "9876543210", depth=9)["depth"] == 3             # depth is capped
    assert gs.ego(graph, "no-such-thing")["found"] is False
    assert gs.resolve(graph, "+91 98765 43210") is not None


def test_overview_is_bounded(graph):
    ov = gs.overview(graph, cap=5)
    assert len(ov["nodes"]) == 5 and ov["truncated"] and all(e["source"] in {n["id"] for n in ov["nodes"]} for e in ov["edges"])
    assert gs.summary(graph)["indicators_reused"] >= 3


# --- audit follow-ups: grounding, redaction, one time budget, link case -------------------------------------

@pytest.mark.parametrize("claim", [
    "The evidence proves the recipient is the criminal mastermind.",
    "You can trust this link without further checks.",
    "This is definitely the same offender.",
    "Nothing to worry about here.",
    "The sender is guilty of fraud.",
])
def test_grounding_rejects_claims_the_records_cannot_support(claim):
    assert llm.grounded(claim, "{}") is False


def test_grounding_rejects_new_links_but_accepts_ones_from_the_facts():
    facts = '{"records":[{"label":"http://evil.example/a"}]}'
    assert llm.grounded("The link http://evil.example/a appears in 2 analyses.", facts + " 2") is True
    assert llm.grounded("Also see http://other.example/x for the same pattern.", facts) is False
    assert llm.grounded("It points to some-bank-login.com", facts) is False


def test_redaction_hides_numbers_and_mailboxes_in_free_text_and_nested_values():
    text = cs._redact("call 9876543210 or +91 98765 43210, account 123456789012, mail ravi.kumar@example.com")
    assert "9876543210" not in text and "98765 43210" not in text and "123456789012" not in text and "ravi.kumar" not in text
    nested = cs._redact_deep({"a": [{"b": "pay 9876543210"}], "n": 5})
    assert "9876543210" not in json.dumps(nested) and nested["n"] == 5


def test_one_time_budget_stops_after_the_deadline_instead_of_trying_every_key(env):
    enable(env, gemini=("g1", "g2", "g3", "g4"))
    calls = []
    clock = {"now": 1000.0}
    env.setattr(llm.time, "monotonic", lambda: clock["now"])

    def post(url, headers, body, timeout):
        calls.append(timeout)
        clock["now"] += 12.0                      # each attempt "takes" 12 s and times out
        raise httpx.TimeoutException("slow")

    env.setattr(llm, "_post", post)
    ok, parsed, meta = llm.generate_json("s", "u")
    assert not ok and len(calls) == 2 and "budget" in meta["error"]     # 12 s + 12 s passes the 20 s budget
    assert all(t <= llm.TOTAL_DEADLINE for t in calls)


def test_link_paths_keep_their_case_but_hosts_do_not():
    assert gs.node_id("url", "HTTP://Evil.Example/CaseA") == "url:http://evil.example/CaseA"
    assert gs.node_id("url", "http://evil.example/CaseA") != gs.node_id("url", "http://evil.example/casea")
