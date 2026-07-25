from pathlib import Path


def test_portfolio_showcase_is_self_contained():
    root = Path(__file__).resolve().parents[1]
    html = (root / "showcase/index.html").read_text(encoding="utf-8")
    css = (root / "showcase/styles.css").read_text(encoding="utf-8")
    javascript = (root / "showcase/app.js").read_text(encoding="utf-8")

    assert "AgendaHub" in html
    assert 'href="styles.css"' in html
    assert 'src="app.js"' in html
    assert "http://" not in html and "https://" not in html
    assert len(css) > 5_000
    assert "demoAppointments" in javascript


def test_readme_references_portfolio_assets():
    root = Path(__file__).resolve().parents[1]
    readme = (root / "README.md").read_text(encoding="utf-8")
    assert "docs/assets/dashboard.png" in readme
    assert "showcase/index.html" in readme
