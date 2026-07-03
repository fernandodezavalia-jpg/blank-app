"""Carga del registro de fuentes (sources.yaml).

Parser YAML mínimo y sin dependencias: el archivo usa solo un subset
(mapas anidados por indentación, escalares y comentarios), así que no
hace falta PyYAML.
"""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SOURCES_FILE = Path(__file__).resolve().parent / "sources.yaml"


def _parse_simple_yaml(text: str) -> dict:
    root: dict = {}
    stack = [(-1, root)]
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].rstrip() if not raw.lstrip().startswith("#") else ""
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        key, _, value = line.strip().partition(":")
        value = value.strip().strip('"').strip("'")
        while stack and indent <= stack[-1][0]:
            stack.pop()
        parent = stack[-1][1]
        if value == "":
            child: dict = {}
            parent[key] = child
            stack.append((indent, child))
        else:
            if value.lower() in ("true", "false"):
                parent[key] = value.lower() == "true"
            else:
                parent[key] = value
    return root


def load_sources(only_active: bool = True) -> dict:
    """Devuelve {nombre_fuente: config} desde sources.yaml."""
    data = _parse_simple_yaml(SOURCES_FILE.read_text(encoding="utf-8"))
    sources = data.get("sources", {})
    if only_active:
        sources = {k: v for k, v in sources.items() if v.get("activa", True)}
    return sources


def snapshot_path(cfg: dict) -> Path:
    return BASE_DIR / cfg["snapshot"]
