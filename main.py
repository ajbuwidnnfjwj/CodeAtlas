import argparse
import json
import webbrowser
from importlib.resources import files
from pathlib import Path

import networkx as nx
from pyvis.network import Network

from expressions import EXPRS


def node_name(node: dict) -> str | None:
    return node.get("name") or node.get("referencedDecl", {}).get("name")


def ast_to_graph(ast: dict, *, named_only: bool = False) -> nx.DiGraph:
    """AST 루트와 종류가 EXPRS에 포함된 노드로 그래프를 만든다.

    named_only가 참이면 선언 이름이나 참조 대상 이름이 있는 노드만 남긴다.
    생략된 노드도 탐색하며, 남긴 노드는 가장 가까운 조상 중 그래프에 남긴
    노드에 연결한다. 각 간선의 child_index는 해당 경로에서 처음 만나는
    AST 자식의 인덱스다. Clang ID와 노드 속성은 보존하며,
    ID가 없는 노드는 원래 AST 경로로 구분한다.
    """
    graph = nx.DiGraph()
    stack = [(ast, None, "root", 0)]
    while stack:
        node, parent_id, path, child_index = stack.pop()
        is_root = path == "root"
        keep_node = is_root or node.get("kind") in EXPRS
        if named_only:
            keep_node = keep_node and bool(node_name(node))
        if keep_node:
            node_id = node.get("id") or f"anonymous:{path}"
            attributes = {key: value for key, value in node.items() if key != "inner"}
            graph.add_node(node_id, **attributes)
            if is_root:
                graph.graph["root"] = node_id
            elif parent_id is not None:
                graph.add_edge(parent_id, node_id, child_index=child_index)
            parent_id = node_id

        children = node.get("inner", [])
        for index in reversed(range(len(children))):
            edge_index = index if keep_node else child_index
            stack.append((children[index], parent_id, f"{path}/{index}", edge_index))
    return graph


if __name__ == "__main__":
    project_dir = Path(__file__).resolve().parent
    output_dir = Path("output")
    parser = argparse.ArgumentParser(description="Clang AST Visualization")
    parser.add_argument("input", nargs="?", type=Path, default=project_dir / "examples" / "ast.json")
    parser.add_argument("-o", "--output", type=Path, default=output_dir / "ast.graph.json")
    args = parser.parse_args()

    # Accept UTF-8 files with or without a Windows BOM.
    ast = json.loads(args.input.read_text(encoding="utf-8-sig"))
    graph = ast_to_graph(ast)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(nx.node_link_data(graph, edges="edges"), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Nodes: {graph.number_of_nodes()}, edges: {graph.number_of_edges()}")
    print(f"Saved: {args.output.resolve()}")

    net = Network(directed=True)

    display_graph = ast_to_graph(ast, named_only=True)
    for node_id, attrs in display_graph.nodes(data=True):
        kind = attrs.get("kind", "Unknown")
        name = node_name(attrs)
        type_name = attrs.get("type", {}).get("qualType")
        tooltip = " · ".join(part for part in (kind, name, type_name) if part)
        net.add_node(
            node_id,
            label=name,
            title=tooltip,
            group=kind,
            details=attrs
        )

    for parent, child in display_graph.edges:
        net.add_edge(parent, child)

    html_path = (output_dir / "ast.html").resolve()
    assets = html_path.parent / "ast-assets"
    assets.mkdir(parents=True, exist_ok=True)

    vendor = files("pyvis").joinpath("templates", "lib", "vis-9.1.2")
    for filename in ("vis-network.min.js", "vis-network.css"):
        (assets / filename).write_bytes(vendor.joinpath(filename).read_bytes())

    nodes, edges, *_ = net.get_network_data()
    graph_data = json.dumps({"nodes": nodes, "edges": edges}, ensure_ascii=False, indent=2)
    (assets / "graph-data.js").write_text(f"const astGraph = {graph_data};\n", encoding="utf-8")

    template = project_dir / "templates" / "ast-view.html"
    html_path.write_bytes(template.read_bytes())
    webbrowser.open(html_path.as_uri())
