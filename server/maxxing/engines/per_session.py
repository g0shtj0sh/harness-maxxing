"""An engine per session (and per topic / agent), on top of the engine of the whole of Harness.

Harness runs every turn on ONE engine (`engines.active`, Settings -> Engine). This module lets a session pick its own:
- the session's choice (meta `engine`, set from the chat's model menu: PUT /api/sessions/<id>/engine);
- else the `engine` of the nearest `.maxxing.json` above the session's folder (the topic, its project, an agent folder);
- else the active engine of Harness.
The switch itself is Harness's own: each engine keeps its thread of the session and catches up on what it missed
(runner `_switch_thread`), the session shows a line when it takes over. What the chosen engine cannot do is refused
with the reason by the runner, as for the active engine - never moved to another engine.
Stdlib only: imported by the turn runner.
"""
from __future__ import annotations

import json
from pathlib import Path

from maxxing import engines

FILE = ".maxxing.json"


def _from_folders(cfg: dict, path: str) -> str:
    """The `engine` of the nearest .maxxing.json from the session's folder up to (not including) the workspace."""
    root = Path(cfg.get("workspace") or "/").resolve()
    rel = (path or "").strip("/")
    if not rel:
        return ""
    cur = (root / rel).resolve()
    if cur != root and root not in cur.parents:
        return ""
    while cur != root and root in cur.parents:
        f = cur / FILE
        if f.is_file():
            try:
                e = str((json.loads(f.read_text()) or {}).get("engine") or "").strip()
            except (OSError, ValueError, AttributeError):
                e = ""
            if e:
                return e
        cur = cur.parent
    return ""


def inherited(cfg: dict, meta: dict) -> str:
    """The engine a session gets without a choice of its own: its folders' (topic, project, agent), else Harness's."""
    e = _from_folders(cfg, str(meta.get("path") or ""))
    return e if e and engines.usable(e) else engines.active(cfg)


def of_session(cfg: dict, meta: dict) -> str:
    """The engine the next turn of this session runs on."""
    own = str(meta.get("engine") or "").strip()
    return own if own and engines.usable(own) else inherited(cfg, meta)


def public(meta: dict) -> dict:
    """Fields added to the API's Session: the session's own choice ("" = none) and the engine of its next turn."""
    try:
        from maxxing import config
        cfg = config.load_config()
        return {"engine_choice": str(meta.get("engine") or ""), "engine_next": of_session(cfg, meta),
                "engine_inherited": inherited(cfg, meta)}
    except Exception:  # noqa: BLE001 - never breaks the session list
        return {"engine_choice": "", "engine_next": "", "engine_inherited": ""}


def check(engine: str) -> str:
    """Normalized choice ("" = back to the default); ValueError(code, message) when it cannot run turns now."""
    engine = (engine or "").strip()
    if not engine:
        return ""
    from maxxing.api import engines as api_engines
    api_engines.check_switch(engine)               # unknown, planned, not installed, not signed in: refused with why
    return engine


def set_engine(sid: str, engine: str) -> dict:
    """Choose the engine of one session ("" = back to the default) -> the API Session. ValueError(code, message): the
    engine cannot run turns now; KeyError: no such session. Each engine keeps the model chosen for it in the
    session (`engine_models`): coming back to an engine gives its model back; an effort level the new engine does
    not have goes back to its default."""
    from maxxing import bus, config
    from maxxing.sessions import service, store
    if not store.is_valid_id(sid) or store.read_cached(sid) is None:
        raise KeyError(sid)
    engine = check(engine)
    cfg = config.load_config()
    with store.edit(sid) as m:
        before = of_session(cfg, m)
        if engine:
            m["engine"] = engine
        else:
            m.pop("engine", None)
        after = of_session(cfg, m)
        if after != before:
            models = dict(m.get("engine_models") or {})
            models[before] = m.get("model") or ""
            m["model"] = str(models.pop(after, "") or "")
            m["engine_models"] = models
            if m.get("effort") and m["effort"] not in engines.caps(after)["effort"]:
                m["effort"] = ""
    bus.invalidate("sessions")
    return service.get_session(sid) or {}
