import argparse
import json
import webbrowser
from importlib.resources import files
from pathlib import Path

import networkx as nx
from pyvis.network import Network

def ast_to_graph(ast: dict) -> nx.DiGraph:
    """Convert Clang AST inner relationships to parent-to-child edges.

    Clang IDs identify nodes; anonymous nodes use their AST path. Other
    fields (including declaration references) remain node attributes.
    """
    graph = nx.DiGraph()
    stack = [(ast, None, "root", 0)]
    while stack:
        node, parent_id, path, child_index = stack.pop()
        node_id = node.get("id") or f"anonymous:{path}"
        attributes = {key: value for key, value in node.items() if key != "inner"}
        graph.add_node(node_id, **attributes)
        if parent_id is None:
            graph.graph["root"] = node_id
        else:
            graph.add_edge(parent_id, node_id, child_index=child_index)
        children = node.get("inner", [])
        for index in reversed(range(len(children))):
            stack.append((children[index], node_id, f"{path}/{index}", index))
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

    for node_id, attrs in graph.nodes(data=True):
        print(node_id, attrs)
        kind = attrs.get("kind", "Unknown")
        name = attrs.get("name") or attrs.get("referencedDecl", {}).get("name")
        type_name = attrs.get("type", {}).get("qualType")
        tooltip = " · ".join(part for part in (kind, name, type_name) if part)
        net.add_node(
            node_id,
            label=f"{kind}\n{name}" if name else kind,
            title=tooltip,
            group=kind,
            details=attrs
        )

    for parent, child in graph.edges:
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
