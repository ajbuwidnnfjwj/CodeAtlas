import networkx as nx

from callgraph import BODY_KINDS, CALL_KINDS, referenced_id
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
            graph.nodes[child].get("kind") in BODY_KINDS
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
        if attrs.get("kind") not in CALL_KINDS:
            continue
        callees = [
            child for child, edge in graph[node_id].items() if edge["child_index"] == 0
        ]
        if len(callees) != 1:
            continue
        callee = callees[0]
        declaration = referenced_id(graph.nodes[callee])
        if declaration in definitions:
            call_targets[callee] = definitions[declaration]
    return main_id, call_targets
