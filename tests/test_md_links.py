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


def test_links_to_our_own_pages_render():
    """Jan. 1, 2027: links that start with a slash printed as raw code in six stories."""
    out = _paras()("Semolina closed ([our story](/story/2026-12-31-x.html)).\n\n- EsterEv ([Buzz](/buzz/2026-12-28.html)).")
    assert '(<a href="/story/2026-12-31-x.html" rel="noopener">our story</a>)' in out
    assert '<a href="/buzz/2026-12-28.html" rel="noopener">Buzz</a>' in out
    assert "](" not in out
    assert "<a" not in _paras()("[x](//evil.example/a)")


def test_site_check_fails_on_raw_link_code(tmp_path):
    import subprocess
    import sys
    d = tmp_path / "docs"
    (d / "story").mkdir(parents=True)
    (d / "story" / "a.html").write_text("<figure></figure><p>Closed ([our story](/story/b.html)).</p>")
    (d / "story" / "b.html").write_text('<figure></figure><p>Fine (<a href="/story/a.html">our story</a>).</p><script>var x="[a](/b)"</script>')
    r = subprocess.run([sys.executable, str(ROOT / "scripts/site_check.py"), str(d)], capture_output=True, text=True)
    assert r.returncode == 1
    assert "raw link code shows on story/a.html" in r.stdout
    assert "raw link code shows on story/b.html" not in r.stdout
