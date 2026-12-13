import json
from pathlib import Path

import networkx as nx


def load_ast(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save_graph(graph: nx.DiGraph, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = nx.node_link_data(graph, edges="edges")
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved: {path.resolve()}")


def save_script(path: Path, variable: str, **data) -> None:
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    path.write_text(f"const {variable} = {payload};\n", encoding="utf-8")
