"""build.paras: bullets after a lead-in line become a real list (Dec. 2, 2026 audit)."""
import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _paras():
    src = (ROOT / "build.py").read_text()
    start = src.index("def paras(")
    end = src.index("\ndef ", start + 10)
    ns = {"e": __import__("html").escape}
    exec(src[start:end], ns)
    return ns["paras"]


def test_leadin_then_bullets():
    out = _paras()("Winners:\n- One\n- Two\n\nLast paragraph.")
    assert out == "<p>Winners:</p><ul><li>One</li><li>Two</li></ul><p>Last paragraph.</p>"


def test_all_bullets_and_plain():
    p = _paras()
    assert p("- A\n- B") == "<ul><li>A</li><li>B</li></ul>"
    assert p("Just text\nwrapped") == "<p>Just text\nwrapped</p>"
