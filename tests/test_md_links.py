"""Dec. 22, 2026: [label](url) links in story bodies render as real links, not raw text."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _paras():
    src = (ROOT / "build.py").read_text()
    start = src.index("def paras(")
    end = src.index("\ndef ", start + 10)
    ns = {}
    exec(src[start:end], ns)
    return ns["paras"]


def test_markdown_links_in_paragraphs_and_bullets():
    paras = _paras()
    out = paras("Opened in 2018, [Milwaukee Record reported](https://example.com/a?b=1&c=2).\n\n"
                "Hours:\n- Honeypie: closed Dec. 25 ([Honeypie](https://example.com/hp)).")
    assert '<a href="https://example.com/a?b=1&amp;c=2" rel="noopener">Milwaukee Record reported</a>' in out
    assert '<li>Honeypie: closed Dec. 25 (<a href="https://example.com/hp" rel="noopener">Honeypie</a>).</li>' in out
    assert "](http" not in out


def test_plain_text_still_escaped():
    paras = _paras()
    assert paras("Fish & chips <b>") == "<p>Fish &amp; chips &lt;b&gt;</p>"
