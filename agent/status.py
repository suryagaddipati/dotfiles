"""Program Status Protocol reporter (OSC 7501).

Writing an escape sequence to stdout lets Rex display the agent's state
(working / blocked / done) in the session UI, including on the iPhone app.
See https://www.superlogical.com/rex/docs/build/program-status
"""
from __future__ import annotations

import base64
import sys

_ESC = "\x1b"


def _b64(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def report(state: str, title: str = "", msg: str = "", kind: str = "", progress: int | None = None,
           app: str = "rex-agent"):
    parts = [f"state={state}"]
    if title:
        parts.append(f"title={_b64(title)}")
    if msg:
        parts.append(f"msg={_b64(msg)}")
    if kind:
        parts.append(f"kind={kind}")
    if progress is not None:
        parts.append(f"progress={max(0, min(100, int(progress)))}")
    if app:
        parts.append(f"app={_b64(app)}")
    sys.stdout.write(f"{_ESC}]7501;{':'.join(parts)}{_ESC}\\")
    sys.stdout.flush()


def working(msg: str = "", progress: int | None = None):
    report("working", msg=msg, progress=progress)


def blocked(msg: str, kind: str = "permission"):
    report("blocked", msg=msg, kind=kind)


def idle(msg: str = ""):
    report("idle", msg=msg)


def done(msg: str = ""):
    report("done", msg=msg)


def error(msg: str):
    report("error", msg=msg)
