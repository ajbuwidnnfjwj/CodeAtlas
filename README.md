# CodeAtlas

CodeAtlas는 Clang이 생성한 AST JSON을 NetworkX 방향 그래프로 변환하고, 브라우저에서 탐색할 수 있는 트리형 화면을 생성합니다. 그래프를 확대하거나 이동할 수 있고, 노드를 클릭하면 오른쪽 패널에서 이름, 타입, 소스 위치 등 해당 노드의 AST 속성을 JSON으로 확인할 수 있습니다.

## 함수 호출 트리

`uv run main.py`를 실행하면 기본으로 `output/calls.html`이 열립니다. 함수만 노드로 두고 "어떤 함수가 어떤 함수를 부르는지"를 `main`을 루트로 하는 트리로 그립니다. 노드를 클릭하면 함수 이름, 타입, 정의 위치가 보이고, 더블클릭하면 그 아래 가지를 접거나 펼칩니다.

- 오른쪽의 **트리 / DAG** 버튼으로 보기를 전환합니다. 트리에서는 같은 함수를 각 호출자 아래에 표시하고, DAG에서는 여러 호출자가 같은 함수 노드를 공유합니다. 가지 접기는 트리에서만 가능합니다.
- 한 함수 안에서 같은 함수를 여러 번 부르면 간선에 `×2`처럼 횟수를 적습니다. DAG에서 순환을 만드는 호출은 `↩` 표시가 있는 별도 잎으로 나타납니다.
- 재귀나 상호 재귀로 이미 경로에 있는 함수를 다시 부르면 빨간 점선 노드로 표시하고 더 펼치지 않습니다.
- 일반 함수, 멤버 함수, 연산자 오버로드, 생성자, 템플릿 인스턴스, 직접 호출한 람다를 셉니다. 람다는 `lambda (line N)`으로 표시합니다. 다른 함수에 인자로 넘긴 람다나 함수 포인터·가상 함수를 통한 간접 호출은 아직 따라가지 않습니다.
- 표준 라이브러리 같은 외부 함수는 기본으로 숨깁니다. `--include-library`를 붙이면 회색 잎 노드로 보여 줍니다.
- 예전 AST 트리 화면은 `uv run main.py --view ast`로 열 수 있습니다. 두 화면 파일은 실행할 때마다 함께 생성됩니다.

여러 경우를 담은 예제는 [examples/calls.cpp](examples/calls.cpp)입니다.

```powershell
uv run main.py examples/calls-ast.json
```

## AST 트리 화면

브라우저 그래프는 `main` 함수 가지에서 시작합니다. 파란색 호출 노드를 클릭하면 해당 호출 아래에 함수 정의의 가지가 펼쳐집니다. 같은 함수를 여러 곳에서 호출하면 각 호출 위치에서 따로 펼칠 수 있습니다. 브라우저에는 선언 이름이나 참조 대상 이름이 있는 노드만 표시됩니다.

[uv](https://docs.astral.sh/uv/)와 Python 3.12 이상을 사용합니다. 저장소 루트에서 다음 명령을 실행하세요. `uv`가 NetworkX와 PyVis 의존성을 설치합니다.

```powershell
uv run main.py
```

기본 입력은 [examples/ast.json](examples/ast.json)입니다. 실행하면 `output/ast.html`이 기본 브라우저에서 열리고, `output/ast.graph.json`에는 Python에서 다시 불러올 수 있는 그래프가 저장됩니다. 브라우저가 자동으로 열리지 않으면 `output/ast.html`을 직접 여세요.

## 내 C++ 파일을 그래프로 보기

기존 Clang AST JSON이 있다면 두 번째 명령부터 실행하세요. C++ 소스에서 AST를 만들려면 `clang++`가 필요합니다. 아래 예시의 `my.cpp`를 실제 소스 경로로 바꾸세요.

```powershell
clang++ -Xclang -ast-dump=json -fsyntax-only my.cpp | Set-Content -Path my-ast.json -Encoding utf8
uv run main.py my-ast.json -o output/my-ast.graph.json
```

`-o`는 NetworkX 그래프 JSON의 저장 경로를 지정합니다. 브라우저용 HTML과 데이터는 매번 `output/ast.html`과 `output/ast-assets/`에 생성됩니다. HTML과 에셋 폴더를 나란히 두면 인터넷 연결 없이 열 수 있습니다.

## 그래프 구조와 Python 사용법

- Clang AST의 `inner` 관계를 부모에서 자식으로 향하는 간선으로 변환합니다. 간선의 `child_index`는 원본 AST의 자식 순서를 나타냅니다.
- 같은 Clang `id`를 가진 노드는 하나로 공유합니다. ID가 없는 노드는 AST 안의 경로로 구분합니다.
- `kind`, `type`, `loc`, `referencedDecl` 등은 노드 속성으로 저장합니다. `referencedDecl`은 참조 대상 정보를 담는 속성입니다.

저장한 그래프를 읽어 루트의 자식 노드를 확인할 수 있습니다.

```python
import json
from pathlib import Path

import networkx as nx

data = json.loads(Path("output/ast.graph.json").read_text(encoding="utf-8"))
graph = nx.node_link_graph(data, edges="edges")
root = graph.graph["root"]

for child in graph.successors(root):
    print(graph.nodes[child].get("kind"), graph.nodes[child].get("name", ""))
```

## 파일 구성

| 경로 | 역할 |
| --- | --- |
| [main.py](main.py) | CLI 옵션을 읽고 분석, 저장, 화면 생성과 브라우저 실행을 조율합니다. |
| [ast_graph.py](ast_graph.py) | AST를 NetworkX 그래프로 변환하고 호출 위치에 연결할 함수 정의를 찾습니다. |
| [storage.py](storage.py) | AST JSON을 읽고 그래프 JSON과 화면용 데이터 파일을 저장합니다. |
| [renderer.py](renderer.py) | 두 화면의 노드와 간선을 구성하고 HTML과 정적 리소스를 준비합니다. |
| [callgraph.py](callgraph.py) | AST에서 함수 정의와 호출 관계를 찾아 `main`을 루트로 하는 호출 트리를 만듭니다. |
| [templates/call-tree.html](templates/call-tree.html) | 함수 호출 트리 화면을 정의합니다. |
| [examples/](examples/) | 샘플 C++ 소스와 해당 Clang AST JSON을 담습니다. |
| [templates/ast-view.html](templates/ast-view.html) | 트리 배치, 화면 스타일, 노드 선택 동작을 정의합니다. |
| `output/` | 실행할 때 생성되는 HTML(`calls.html`, `ast.html`), 그래프 JSON(`calls.graph.json`, `ast.graph.json`), 브라우저용 에셋을 담습니다. |

노드를 클릭했을 때 표시할 항목을 바꾸려면 `templates/ast-view.html`의 `network.on("select", ...)` 안에서 `node.details`를 출력하는 부분을 편집하세요. 그런 다음 `uv run main.py`를 다시 실행하면 변경한 화면이 생성됩니다.
