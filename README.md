# CodeAtlas

CodeAtlas는 Clang이 생성한 AST JSON을 NetworkX 방향 그래프로 변환하고, 브라우저에서 탐색할 수 있는 트리형 화면을 생성합니다. 그래프를 확대하거나 이동할 수 있고, 노드를 클릭하면 오른쪽 패널에서 이름, 타입, 소스 위치 등 해당 노드의 AST 속성을 JSON으로 확인할 수 있습니다.

## 빠른 시작

브라우저 그래프에는 선언 이름이나 참조 대상 이름이 있는 노드만 표시됩니다. 이름 없는 중간 노드를 건너뛰고 가장 가까운 표시 대상 조상에 연결합니다.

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
| [main.py](main.py) | AST를 NetworkX 그래프로 변환하고 브라우저용 파일을 생성합니다. |
| [examples/](examples/) | 샘플 C++ 소스와 해당 Clang AST JSON을 담습니다. |
| [templates/ast-view.html](templates/ast-view.html) | 트리 배치, 화면 스타일, 노드 선택 동작을 정의합니다. |
| `output/` | 실행할 때 생성되는 HTML, 그래프 JSON, 브라우저용 에셋을 담습니다. |

노드를 클릭했을 때 표시할 항목을 바꾸려면 `templates/ast-view.html`의 `network.on("select", ...)` 안에서 `node.details`를 출력하는 부분을 편집하세요. 그런 다음 `uv run main.py`를 다시 실행하면 변경한 화면이 생성됩니다.
