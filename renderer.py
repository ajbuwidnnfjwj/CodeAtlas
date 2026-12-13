from importlib.resources import files
from pathlib import Path

import networkx as nx
from pyvis.network import Network

from ast_graph import ast_to_graph, find_function_branches, node_name
from storage import save_script


def _write_ast_data(ast: dict, graph: nx.DiGraph, assets: Path) -> None:
    net = Network(directed=True)

    main_id, call_targets = find_function_branches(graph)
    # 화면에서는 변수 선언(지역 변수, 매개변수, 멤버 변수)과 변수를 쓰는 부분을 뺀다.
    display_graph = ast_to_graph(ast, named_only=True, hide_variables=True)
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
            callTarget=call_targets.get(node_id),
            details=attrs
        )

    for parent, child in display_graph.edges:
        net.add_edge(parent, child)

    nodes, edges, *_ = net.get_network_data()
    save_script(assets / "graph-data.js", "astGraph", main=main_id, nodes=nodes, edges=edges)


def _write_call_data(call_tree: nx.DiGraph, assets: Path) -> None:
    tree_nodes = []
    for node_id, attrs in call_tree.nodes(data=True):
        location = f"{attrs['file']}:{attrs['line']}" if attrs.get("file") else None
        tooltip = " · ".join(
            part for part in (attrs["name"], attrs.get("type"), location) if part
        )
        if attrs["recursive"]:
            tooltip += " · 재귀 호출"
        tree_nodes.append({
            "id": node_id,
            "label": attrs["name"],
            "name": attrs["name"],
            "title": tooltip,
            "recursive": attrs["recursive"],
            "external": attrs["external"],
            "details": attrs,
        })
    tree_edges = [
        {"from": caller, "to": callee, **({"label": f"×{attrs['calls']}"} if attrs["calls"] > 1 else {})}
        for caller, callee, attrs in call_tree.edges(data=True)
    ]
    save_script(
        assets / "call-tree-data.js", "callTree",
        **call_tree.graph, nodes=tree_nodes, edges=tree_edges,
    )


def render_views(ast: dict, graph: nx.DiGraph, call_tree: nx.DiGraph, output_dir: Path) -> None:
    project_dir = Path(__file__).resolve().parent
    assets = output_dir / "ast-assets"
    assets.mkdir(parents=True, exist_ok=True)

    vendor = files("pyvis").joinpath("templates", "lib", "vis-9.1.2")
    for filename in ("vis-network.min.js", "vis-network.css"):
        (assets / filename).write_bytes(vendor.joinpath(filename).read_bytes())

    _write_ast_data(ast, graph, assets)
    _write_call_data(call_tree, assets)
    for filename, template in [("ast.html", "ast-view.html"), ("calls.html", "call-tree.html")]:
        (output_dir / filename).write_bytes((project_dir / "templates" / template).read_bytes())
