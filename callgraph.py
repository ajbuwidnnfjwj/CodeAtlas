"""Clang AST JSON에서 main을 루트로 하는 함수 호출 트리를 만든다.

트리의 노드는 함수 하나의 "호출 위치"다. 같은 함수가 여러 함수에서 불리면
각 호출자 아래에 따로 나타나고, 한 함수 안에서 같은 함수를 여러 번 부르면
노드는 하나로 합치고 간선의 calls 속성에 호출 횟수를 적는다.
재귀(현재 경로에 이미 있는 함수를 다시 부르는 경우)는 노드를 표시하되 더
펼치지 않고 recursive 속성을 참으로 둔다.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import networkx as nx

FUNCTION_KINDS = {
    "FunctionDecl",
    "CXXMethodDecl",
    "CXXConstructorDecl",
    "CXXDestructorDecl",
    "CXXConversionDecl",
}
CALL_KINDS = {"CallExpr", "CXXMemberCallExpr", "CXXOperatorCallExpr"}
CONSTRUCT_KINDS = {"CXXConstructExpr", "CXXTemporaryObjectExpr"}
BODY_KINDS = {"CompoundStmt", "CXXTryStmt"}
SCOPE_KINDS = {"NamespaceDecl", "CXXRecordDecl", "ClassTemplateSpecializationDecl"}
# 호출식에서 실제 피호출 참조까지 내려가며 건너뛸 래퍼 노드
WRAPPER_KINDS = {"ImplicitCastExpr", "ParenExpr", "MaterializeTemporaryExpr", "UnaryOperator"}
# 표준 라이브러리, 컴파일러 헤더로 보는 경로 조각
SYSTEM_PATH_MARKERS = (
    "/usr/",
    "/Library/Developer/",
    "/opt/",
    "Program Files",
    "Windows Kits",
    "Microsoft Visual Studio",
)
DEFAULT_MAX_NODES = 5000


@dataclass
class Function:
    id: str
    name: str
    qualified_name: str
    kind: str
    type: str | None
    file: str | None
    line: int | None
    is_implicit: bool = False
    is_lambda: bool = False
    body: dict | None = None
    calls: list[str] = field(default_factory=list)

    @property
    def label(self) -> str:
        if self.is_lambda:
            return f"lambda (line {self.line})" if self.line else "lambda"
        return self.qualified_name

    @property
    def is_system(self) -> bool:
        return bool(self.file) and any(m in self.file for m in SYSTEM_PATH_MARKERS)


class _Location:
    """Clang JSON 위치는 직전 위치와 달라진 file/line만 적으므로 순서대로 따라간다."""

    def __init__(self) -> None:
        self.file: str | None = None
        self.line: int | None = None

    def _read(self, loc: dict) -> tuple[str | None, int | None]:
        if not loc:
            return None, None
        if "spellingLoc" in loc or "expansionLoc" in loc:
            self._read(loc.get("spellingLoc", {}))
            return self._read(loc.get("expansionLoc", {}))
        self.file = loc.get("file", self.file)
        self.line = loc.get("line", self.line)
        return self.file, self.line

    def visit(self, node: dict) -> tuple[str | None, int | None]:
        here = self._read(node.get("loc", {}))
        rng = node.get("range", {})
        begin = self._read(rng.get("begin", {}))
        self._read(rng.get("end", {}))
        # 식(expression) 노드에는 loc이 없으므로 범위 시작 위치를 쓴다.
        return here if "loc" in node else begin


def _clean_type_name(name: str) -> str:
    for prefix in ("const ", "volatile ", "struct ", "class ", "union "):
        while name.startswith(prefix):
            name = name[len(prefix):]
    return name.strip()


def _callee_decl(call: dict) -> str | None:
    """호출식의 첫 자식에서 피호출 함수 선언 ID를 꺼낸다."""
    children = call.get("inner", [])
    if not children:
        return None
    node = children[0]
    while node.get("kind") in WRAPPER_KINDS and node.get("inner"):
        node = node["inner"][0]
    if node.get("kind") == "DeclRefExpr":
        return node.get("referencedDecl", {}).get("id")
    if node.get("kind") == "MemberExpr":
        return node.get("referencedMemberDecl")
    return None


class CallIndex:
    """AST 전체에서 함수 정의를 모으고, 각 정의 본문이 부르는 함수를 찾는다."""

    def __init__(self, ast: dict) -> None:
        self.functions: dict[str, Function] = {}
        self.decl_to_def: dict[str, str] = {}
        self.ctors: dict[tuple[str, str], str] = {}
        self._previous: dict[str, str] = {}
        self._index(ast)
        for function in self.functions.values():
            if function.body is None:
                continue
            declaration = self._previous.get(function.id)
            while declaration and declaration not in self.decl_to_def:
                self.decl_to_def[declaration] = function.id
                declaration = self._previous.get(declaration)
        for function in self.functions.values():
            if function.body is not None:
                function.calls = self._collect_calls(function.body)

    def definition(self, decl_id: str | None) -> Function | None:
        if decl_id is None:
            return None
        return self.functions.get(self.decl_to_def.get(decl_id, decl_id))

    def find_main(self) -> Function | None:
        for function in self.functions.values():
            if (
                function.name == "main"
                and function.kind == "FunctionDecl"
                and function.qualified_name == "main"
                and function.body is not None
            ):
                return function
        return None

    def _index(self, ast: dict) -> None:
        location = _Location()
        stack: list[tuple[dict, tuple[str, ...]]] = [(ast, ())]
        while stack:
            node, scope = stack.pop()
            file, line = location.visit(node)
            kind = node.get("kind")
            child_scope = scope

            if kind in FUNCTION_KINDS and node.get("id"):
                self._add_function(node, scope, file, line)
            elif kind in SCOPE_KINDS and node.get("name"):
                child_scope = (*scope, node["name"])
            elif kind == "LambdaExpr":
                self._add_lambda(node, file, line)

            for child in reversed(node.get("inner", [])):
                stack.append((child, child_scope))

    def _add_function(self, node: dict, scope: tuple[str, ...], file, line) -> None:
        node_id = node["id"]
        name = node.get("name", "")
        kind = node["kind"]
        type_name = node.get("type", {}).get("qualType")
        body = next((c for c in node.get("inner", []) if c.get("kind") in BODY_KINDS), None)

        if kind == "CXXConstructorDecl" and scope and type_name:
            self.ctors.setdefault(("::".join(scope), type_name), node_id)

        existing = self.functions.get(node_id)
        if existing is None:
            # 클래스 밖 정의는 scope가 없으므로 앞선 선언의 이름을 이어받는다.
            previous = self.functions.get(node.get("previousDecl", ""))
            if previous is not None:
                qualified = previous.qualified_name
            else:
                qualified = "::".join((*scope, name))
            self.functions[node_id] = Function(
                id=node_id,
                name=name,
                qualified_name=qualified,
                kind=kind,
                type=type_name,
                file=file,
                line=line,
                is_implicit=bool(node.get("isImplicit")),
            )
            existing = self.functions[node_id]
        if body is not None and existing.body is None:
            existing.body = body
            existing.file, existing.line = file, line
        if node.get("previousDecl"):
            self._previous[node_id] = node["previousDecl"]

    def _add_lambda(self, node: dict, file, line) -> None:
        children = node.get("inner", [])
        record = next((c for c in children if c.get("kind") == "CXXRecordDecl"), None)
        body = next((c for c in reversed(children) if c.get("kind") in BODY_KINDS), None)
        if record is None or body is None:
            return
        call_operator = next(
            (
                c
                for c in record.get("inner", [])
                if c.get("kind") == "CXXMethodDecl" and c.get("name") == "operator()"
            ),
            None,
        )
        if call_operator is None:
            return
        # LambdaExpr의 본문이 레코드 안 operator() 본문보다 완전하므로 이쪽을 쓴다.
        self.functions[call_operator["id"]] = Function(
            id=call_operator["id"],
            name="operator()",
            qualified_name="lambda",
            kind="LambdaExpr",
            type=call_operator.get("type", {}).get("qualType"),
            file=file,
            line=line,
            is_lambda=True,
            body=body,
        )

    def _collect_calls(self, body: dict) -> list[str]:
        """본문의 호출을 등장 순서대로 모은다. 람다 본문과 지역 클래스는 따로 본다."""
        calls = []
        stack = [body]
        while stack:
            node = stack.pop()
            kind = node.get("kind")
            if kind in CALL_KINDS:
                target = _callee_decl(node)
                if target:
                    calls.append(target)
            elif kind in CONSTRUCT_KINDS:
                class_name = _clean_type_name(node.get("type", {}).get("qualType", ""))
                ctor_type = node.get("ctorType", {}).get("qualType", "")
                target = self.ctors.get((class_name, ctor_type))
                if target:
                    calls.append(target)
            for child in reversed(node.get("inner", [])):
                if child.get("kind") in {"LambdaExpr", "CXXRecordDecl", *FUNCTION_KINDS}:
                    continue
                stack.append(child)
        return calls


def build_call_tree(
    ast: dict, *, include_library: bool = False, max_nodes: int = DEFAULT_MAX_NODES
) -> nx.DiGraph:
    """main을 루트로 하는 호출 트리를 NetworkX 방향 그래프로 만든다.

    include_library가 거짓이면 정의가 없는 함수, 컴파일러가 만든 함수,
    시스템 헤더에 정의된 함수(표준 라이브러리 등)는 트리에서 뺀다.
    참이면 이런 함수도 잎 노드로 보여 주되 그 안은 펼치지 않는다.
    """
    index = CallIndex(ast)
    tree = nx.DiGraph()
    main = index.find_main()
    tree.graph["root"] = None
    tree.graph["truncated"] = False
    if main is None:
        return tree

    def visible(function: Function | None) -> bool:
        if function is None:
            return False
        if include_library:
            return True
        return function.body is not None and not function.is_implicit and not function.is_system

    def add_node(function: Function, *, recursive: bool = False, expandable: bool = True) -> int:
        node_id = tree.number_of_nodes()
        tree.add_node(
            node_id,
            function_id=function.id,
            name=function.label,
            kind=function.kind,
            type=function.type,
            file=function.file,
            line=function.line,
            recursive=recursive,
            external=not expandable,
        )
        return node_id

    root = add_node(main)
    tree.graph["root"] = root
    stack = [(root, main, (main.id,))]
    while stack:
        parent, function, path = stack.pop()
        counts: dict[str, int] = {}
        order: list[str] = []
        for decl_id in function.calls:
            callee = index.definition(decl_id)
            if not visible(callee):
                continue
            if callee.id not in counts:
                order.append(callee.id)
                counts[callee.id] = 0
            counts[callee.id] += 1

        children = []
        for callee_id in order:
            if tree.number_of_nodes() >= max_nodes:
                tree.graph["truncated"] = True
                break
            callee = index.functions[callee_id]
            recursive = callee_id in path
            expandable = (
                callee.body is not None and not callee.is_system and not callee.is_implicit
            )
            child = add_node(callee, recursive=recursive, expandable=expandable)
            tree.add_edge(parent, child, calls=counts[callee_id], order=len(children))
            if expandable and not recursive:
                children.append((child, callee, (*path, callee_id)))
        stack.extend(reversed(children))
    return tree
