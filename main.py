import argparse
import json
import webbrowser
from importlib.resources import files
from pathlib import Path

import networkx as nx
from pyvis.network import Network

from callgraph import build_call_tree
from expressions import EXPRS


def node_name(node: dict) -> str | None:
    return node.get("name") or node.get("referencedDecl", {}).get("name")


VARIABLE_DECL_KINDS = {"VarDecl", "ParmVarDecl", "FieldDecl"}


def is_variable_node(node: dict) -> bool:
    """변수 선언이거나, 식 안에서 변수를 쓰는(참조하는) 노드인지 판단한다."""
    kind = node.get("kind")
    if kind in VARIABLE_DECL_KINDS:
        return True
    if kind == "DeclRefExpr":
        return node.get("referencedDecl", {}).get("kind") in VARIABLE_DECL_KINDS
    if kind == "MemberExpr":
        # 멤버 함수 참조는 남기고 멤버 변수 참조만 뺀다.
        return node.get("type", {}).get("qualType") != "<bound member function type>"
    return False


def ast_to_graph(
    ast: dict, *, named_only: bool = False, hide_variables: bool = False
) -> nx.DiGraph:
    """AST 루트와 종류가 EXPRS에 포함된 노드로 그래프를 만든다.

    named_only가 참이면 선언 이름이나 참조 대상 이름이 있는 노드만 남긴다.
    hide_variables가 참이면 변수 선언과 변수를 쓰는 노드는 남기지 않는다.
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
        keep_node = is_root or (
            node.get("kind") in EXPRS and not (hide_variables and is_variable_node(node))
        )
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


def find_function_branches(graph: nx.DiGraph) -> tuple[str | None, dict[str, str]]:
    """main의 정의와 각 호출 위치에서 펼칠 함수 정의를 찾는다."""
    definitions = {}
    main_id = None
    for node_id, attrs in graph.nodes(data=True):
        if attrs.get("kind") not in {"FunctionDecl", "CXXMethodDecl"}:
            continue
        has_body = any(
            graph.nodes[child].get("kind") in {"CompoundStmt", "CXXTryStmt"}
            for child in graph.successors(node_id)
        )
        if not has_body:
            continue
        if (
            attrs.get("name") == "main"
            and attrs.get("mangledName", "main") == "main"
            and graph.has_edge(graph.graph["root"], node_id)
        ):
            main_id = node_id
        declaration = node_id
        while declaration and declaration not in definitions:
            definitions[declaration] = node_id
            declaration = graph.nodes.get(declaration, {}).get("previousDecl")

    call_targets = {}
    for node_id, attrs in graph.nodes(data=True):
        if attrs.get("kind") not in {"CallExpr", "CXXMemberCallExpr", "CXXOperatorCallExpr"}:
            continue
        callees = [
            child for child, edge in graph[node_id].items() if edge["child_index"] == 0
        ]
        if len(callees) != 1:
            continue
        callee = callees[0]
        reference = graph.nodes[callee]
        if reference.get("kind") == "DeclRefExpr":
            declaration = reference.get("referencedDecl", {}).get("id")
        elif reference.get("kind") == "MemberExpr":
            declaration = reference.get("referencedMemberDecl")
        else:
            continue
        if declaration in definitions:
            call_targets[callee] = definitions[declaration]
    return main_id, call_targets


if __name__ == "__main__":
    project_dir = Path(__file__).resolve().parent
    output_dir = Path("output")
    parser = argparse.ArgumentParser(description="Clang AST Visualization")
    parser.add_argument("input", nargs="?", type=Path, default=project_dir / "examples" / "ast.json")
    parser.add_argument("-o", "--output", type=Path, default=output_dir / "ast.graph.json")
    parser.add_argument(
        "--view",
        choices=("calls", "ast"),
        default="calls",
        help="브라우저에서 열 화면: calls는 함수 호출 트리, ast는 기존 AST 트리 (기본값: calls)",
    )
    parser.add_argument(
        "--include-library",
        action="store_true",
        help="호출 트리에 표준 라이브러리 등 외부 함수도 잎 노드로 표시",
    )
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

    html_path = (output_dir / "ast.html").resolve()
    assets = html_path.parent / "ast-assets"
    assets.mkdir(parents=True, exist_ok=True)

    vendor = files("pyvis").joinpath("templates", "lib", "vis-9.1.2")
    for filename in ("vis-network.min.js", "vis-network.css"):
        (assets / filename).write_bytes(vendor.joinpath(filename).read_bytes())

    nodes, edges, *_ = net.get_network_data()
    graph_data = json.dumps(
        {"main": main_id, "nodes": nodes, "edges": edges}, ensure_ascii=False, indent=2
    )
    (assets / "graph-data.js").write_text(f"const astGraph = {graph_data};\n", encoding="utf-8")

    template = project_dir / "templates" / "ast-view.html"
    html_path.write_bytes(template.read_bytes())

    # main을 루트로 하는 함수 호출 트리
    call_tree = build_call_tree(ast, include_library=args.include_library)
    call_tree_path = output_dir / "calls.graph.json"
    call_tree_path.write_text(
        json.dumps(nx.node_link_data(call_tree, edges="edges"), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Call tree nodes: {call_tree.number_of_nodes()}")
    print(f"Saved: {call_tree_path.resolve()}")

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
    tree_data = json.dumps(
        {
            "root": call_tree.graph["root"],
            "truncated": call_tree.graph["truncated"],
            "nodes": tree_nodes,
            "edges": tree_edges,
        },
        ensure_ascii=False,
        indent=2,
    )
    (assets / "call-tree-data.js").write_text(f"const callTree = {tree_data};\n", encoding="utf-8")
    calls_html_path = output_dir.resolve() / "calls.html"
    calls_html_path.write_bytes((project_dir / "templates" / "call-tree.html").read_bytes())

    webbrowser.open((calls_html_path if args.view == "calls" else html_path).as_uri())
