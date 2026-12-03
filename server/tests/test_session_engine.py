"""An engine per session (engines/per_session.py). The rest of Harness stays on
its active engine; the session's engine takes over at its next message and catches up like a global switch."""
from __future__ import annotations

import json

from maxxing import config, engines
from maxxing.engines import per_session

from test_engines import _calls, _claude, _key, _notes, _turns, oc  # noqa: F401  (fixture)
from conftest import wait_idle


def test_one_session_moves_to_another_engine_and_back(client, topic, oc, mx):  # noqa: F811
    _key()
    s = client.post("/api/sessions", json={"path": topic, "message": "the code word is MANGO"}).json()
    other = client.post("/api/sessions", json={"path": topic, "message": "I stay on Claude"}).json()
    wait_idle(client, s["id"]); wait_idle(client, other["id"])
    claude_first = _claude(mx)[0]["argv"]
    client.patch(f"/api/sessions/{s['id']}", json={"model": "claude-opus-5-5"})
    r = client.put(f"/api/sessions/{s['id']}/engine", json={"engine": "opencode"})
    assert r.status_code == 200, r.text
    got = r.json()
    assert got["engine_choice"] == "opencode" and got["engine_next"] == "opencode" and got["model"] == ""
    assert engines.active(config.load_config()) == "claude-code"          # Harness itself did not move
    assert client.get(f"/api/sessions/{other['id']}").json()["engine_next"] == "claude-code"
    client.post(f"/api/sessions/{s['id']}/messages", json={"text": "on opencode"})
    _turns(client, s["id"], 2)
    p = _calls(oc)[-1]["prompt"]
    assert "OpenCode takes this conversation over" in p and "MANGO" in p
    assert any("OpenCode takes this conversation over" in n for n in _notes(client, s["id"]))
    r = client.post(f"/api/sessions/{s['id']}/ask", json={"question": "what?"})
    assert r.status_code == 409 and r.json()["error"] == "engine_unsupported"   # greyed/refused like a global switch
    n_oc = len(_calls(oc))
    client.post(f"/api/sessions/{other['id']}/messages", json={"text": "still claude"})
    _turns(client, other["id"], 2)
    assert len(_calls(oc)) == n_oc                                        # the other session never touched OpenCode
    config.set_secret("claude_oauth_token", "tok")
    back = client.put(f"/api/sessions/{s['id']}/engine", json={"engine": ""}).json()
    assert back["engine_choice"] == "" and back["engine_next"] == "claude-code"
    assert back["model"] == "claude-opus-5-5"                             # its Claude model came back
    client.post(f"/api/sessions/{s['id']}/messages", json={"text": "back on claude"})
    _turns(client, s["id"], 3)
    last = [c for c in _claude(mx) if "back on claude" in c["prompt"]][-1]
    assert last["argv"][last["argv"].index("--resume") + 1] == claude_first[claude_first.index("--session-id") + 1]
    assert "[USER] on opencode" in last["prompt"]


def test_an_engine_that_is_not_ready_is_refused_with_why(client, topic, mx):
    s = client.post("/api/sessions", json={"path": topic}).json()
    r = client.put(f"/api/sessions/{s['id']}/engine", json={"engine": "nope"})
    assert r.status_code == 409 and r.json()["error"] == "bad_engine"
    r = client.post("/api/sessions", json={"path": topic, "message": "x", "engine": "nope"})
    assert r.status_code == 409


def test_a_new_session_with_its_engine(client, topic, oc, mx):  # noqa: F811
    _key()
    s = client.post("/api/sessions", json={"path": topic, "message": "hello", "engine": "opencode"}).json()
    assert s["engine_choice"] == "opencode"
    wait_idle(client, s["id"])
    assert _calls(oc) and not _claude(mx)


def test_a_topic_or_project_can_name_its_engine(mx):
    ws = config.load_config()["workspace"]
    from pathlib import Path
    t = Path(ws) / "projects" / "p" / "topics" / "t"
    t.mkdir(parents=True)
    cfg = config.load_config()
    meta = {"path": "projects/p/topics/t"}
    assert per_session.of_session(cfg, meta) == "claude-code"
    (Path(ws) / "projects" / "p" / ".maxxing.json").write_text(json.dumps({"engine": "codex"}))
    assert per_session.of_session(cfg, meta) == "codex"                   # the project's
    (t / ".maxxing.json").write_text(json.dumps({"emoji": "x", "engine": "opencode"}))
    assert per_session.of_session(cfg, meta) == "opencode"                # the topic's, nearer
    assert per_session.of_session(cfg, {**meta, "engine": "claude-code"}) == "claude-code"   # the session's first
    assert per_session.of_session(cfg, {"path": "../etc"}) == "claude-code"
