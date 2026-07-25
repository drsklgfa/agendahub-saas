from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    "README.md",
    "VALIDATION_REPORT.md",
    "RELEASE_MANIFEST.json",
    "LICENSE",
    "CHANGELOG.md",
    "Dockerfile",
    "compose.yaml",
    ".env.example",
    ".github/workflows/ci.yml",
    ".github/workflows/pages.yml",
    ".github/workflows/codeql.yml",
    "showcase/index.html",
    "showcase/styles.css",
    "showcase/app.js",
    "docs/architecture.md",
    "docs/portfolio-guide.md",
    "docs/github-pages.md",
    "docs/assets/login.png",
    "docs/assets/dashboard.png",
    "docs/assets/appointments.png",
    "docs/assets/public-booking.png",
    "docs/assets/showcase.png",
    "app/main.py",
    "tests/test_auth.py",
    "tests/test_demo_seed.py",
    "tests/test_showcase.py",
]


def main() -> None:
    missing = [item for item in REQUIRED if not (ROOT / item).is_file()]
    if missing:
        raise SystemExit(f"Arquivos obrigatórios ausentes: {', '.join(missing)}")

    json.loads((ROOT / "AgendaHub.postman_collection.json").read_text(encoding="utf-8"))

    forbidden = ["SEU-USUARIO", "COLE_AQUI", "TODO: segredo", "example-secret-in-production"]
    text_extensions = {".py", ".js", ".html", ".css", ".md", ".yml", ".yaml", ".json", ".toml"}
    problems: list[str] = []
    for path in ROOT.rglob("*"):
        if (
            not path.is_file()
            or path == Path(__file__).resolve()
            or path.suffix.lower() not in text_extensions
            or ".git" in path.parts
        ):
            continue
        content = path.read_text(encoding="utf-8")
        for marker in forbidden:
            if marker in content:
                problems.append(f"{path.relative_to(ROOT)} contém marcador proibido: {marker}")
    if problems:
        raise SystemExit("\n".join(problems))

    print(f"Integridade do repositório aprovada: {len(REQUIRED)} arquivos obrigatórios encontrados.")


if __name__ == "__main__":
    main()
