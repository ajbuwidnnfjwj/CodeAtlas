import argparse
import webbrowser
from pathlib import Path

from ast_graph import ast_to_graph
from callgraph import build_call_tree
from renderer import render_views
from storage import load_ast, save_graph

# 기존 from main import ... 사용자를 위한 재노출
from ast_graph import find_function_branches as find_function_branches
from ast_graph import is_variable_node as is_variable_node
from ast_graph import node_name as node_name
from storage import save_script as save_script

OUTPUT_DIR = Path("output")


def parse_args() -> argparse.Namespace:
    project_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="Clang AST Visualization")
    parser.add_argument("input", nargs="?", type=Path, default=project_dir / "examples" / "ast.json")
    parser.add_argument("-o", "--output", type=Path, default=OUTPUT_DIR / "ast.graph.json")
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
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    ast = load_ast(args.input)
    graph = ast_to_graph(ast)
    print(f"Nodes: {graph.number_of_nodes()}, edges: {graph.number_of_edges()}")
    save_graph(graph, args.output)

    call_tree = build_call_tree(ast, include_library=args.include_library)
    print(f"Call tree nodes: {call_tree.number_of_nodes()}")
    save_graph(call_tree, OUTPUT_DIR / "calls.graph.json")

    render_views(ast, graph, call_tree, OUTPUT_DIR)
    webbrowser.open((OUTPUT_DIR / f"{args.view}.html").resolve().as_uri())


if __name__ == "__main__":
    main()
