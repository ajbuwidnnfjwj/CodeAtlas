# Clang C++ AST 노드 참조

Clang의 `-ast-dump=json` 출력에서 `kind`는 노드 종류이고, `inner`는 자식 노드 목록입니다. 함수 호출은 `CallExpr`, 변수 선언은 `VarDecl`, 변수 이름을 사용하는 곳은 `DeclRefExpr`, 기본 이항 연산은 `BinaryOperator`에서 찾을 수 있습니다. 아래 목록은 C++ 소스를 CodeAtlas 그래프로 읽을 때 자주 마주치는 노드를 담습니다. [Clang AST 소개](https://clang.llvm.org/docs/IntroductionToTheClangAST.html)

## 함수 선언과 호출

| 코드에서 찾을 것 | `kind` | 예시 |
| --- | --- | --- |
| 일반 함수 선언·정의 | `FunctionDecl` | `int add(int a, int b)` |
| 멤버 함수 선언·정의 | `CXXMethodDecl` | `struct S { void run(); };`의 `run` |
| 생성자·소멸자 선언·정의 | `CXXConstructorDecl`, `CXXDestructorDecl` | `S(int)`, `~S()` |
| 일반 함수·함수 포인터·정적 멤버 함수 호출 | `CallExpr` | `add(a, b)`, `fp(a)`, `S::run(a)` |
| 비정적 멤버 함수 호출 | `CXXMemberCallExpr` | `obj.run(a)`, `ptr->run(a)` |
| 생성자 호출 | `CXXConstructExpr`, `CXXTemporaryObjectExpr` | 생성자가 있는 `S`의 `S s{1}`, `S{1}` |
| 람다 식 | `LambdaExpr` | `[x] { return x; }` |

일반 함수 호출에서는 `CallExpr`의 첫 번째 자식이 호출 대상 표현식입니다. `add(a, b)`처럼 이름으로 함수를 호출하면 그 표현식 안의 `DeclRefExpr.referencedDecl`에 함수 이름과 선언 ID가 있습니다. 함수 포인터 `fp(a)`에서는 참조 대상이 포인터 변수이므로 이 필드만으로 실행 시 호출되는 함수까지 알 수 없습니다. `obj.run(a)`에서는 `MemberExpr.name`과 `MemberExpr.referencedMemberDecl`로 멤버 이름과 선언 ID를 확인할 수 있습니다. [Clang `CallExpr` API](https://clang.llvm.org/doxygen/classclang_1_1CallExpr.html), [Clang JSON 덤퍼 구현](https://clang.llvm.org/doxygen/JSONNodeDumper_8cpp_source.html)

## 변수 선언과 참조

| 코드에서 찾을 것 | `kind` | 예시 |
| --- | --- | --- |
| 지역·전역 변수 선언 | `VarDecl` | `int x = 1;`의 `x` |
| 함수 매개변수 선언 | `ParmVarDecl` | `int f(int x)`의 `x` |
| 비정적 데이터 멤버 선언 | `FieldDecl` | `struct S { int x; };`의 `x` |
| 블록 안의 선언문 | `DeclStmt` | `int a = 1, b = 2;` 전체. 자식으로 `VarDecl` 두 개가 붙음 |
| 변수·매개변수·함수 이름 참조 | `DeclRefExpr` | `return x;`의 `x`, `&f`의 `f` |
| 멤버 접근 | `MemberExpr` | `obj.x`, `ptr->x` |
| 기본 배열 첨자 접근 | `ArraySubscriptExpr` | 배열이나 포인터에 대한 `a[i]` |
| 클래스·구조체·공용체 선언 | `CXXRecordDecl` | `class S`, `struct S`, `union S` |
| 열거형과 열거자 선언 | `EnumDecl`, `EnumConstantDecl` | `enum Color { Red };`의 `Color`, `Red` |

`int x = 1;`의 초기화 표현식 `IntegerLiteral`은 `VarDecl` 아래에 붙습니다. 선언 이후의 `x = 1;`은 `opcode`가 `=`인 `BinaryOperator`로 표현됩니다. [LLVM 선언 노드 정의](https://github.com/llvm/llvm-project/blob/main/clang/include/clang/Basic/DeclNodes.td), [LLVM 문장·표현식 노드 정의](https://github.com/llvm/llvm-project/blob/main/clang/include/clang/Basic/StmtNodes.td)

## 연산과 값

| 코드에서 찾을 것 | `kind` | 예시 |
| --- | --- | --- |
| 기본 이항 연산과 대입 | `BinaryOperator` | `a + b`, `a == b`, `a && b`, `a = b` |
| 기본 복합 대입 | `CompoundAssignOperator` | `a += b`, `a *= b` |
| 기본 단항 연산 | `UnaryOperator` | `++x`, `!x`, `&x`, `*p` |
| 조건 연산 | `ConditionalOperator` | `ok ? a : b` |
| 오버로드된 연산자 호출 | `CXXOperatorCallExpr` | 사용자 정의 `operator+`를 호출하는 `a + b` |
| C++20 비교 연산 재작성 | `CXXRewrittenBinaryOperator` | `operator==`로 처리하는 `a != b` |
| 명시적 형 변환 | `CStyleCastExpr`, `CXXStaticCastExpr`, `CXXDynamicCastExpr`, `CXXReinterpretCastExpr`, `CXXConstCastExpr` | `(int)x`, `static_cast<int>(x)`, `dynamic_cast<S*>(p)` |
| 객체 할당·해제 | `CXXNewExpr`, `CXXDeleteExpr` | `new S`, `delete p` |
| 리터럴 | `IntegerLiteral`, `FloatingLiteral`, `StringLiteral`, `CharacterLiteral`, `CXXBoolLiteralExpr`, `CXXNullPtrLiteralExpr` | `42`, `3.14`, `"hi"`, `'x'`, `true`, `nullptr` |
| 초기화 목록 | `InitListExpr` | `int a[] = {1, 2};`의 `{1, 2}` |

`BinaryOperator`, `CompoundAssignOperator`, `UnaryOperator`는 `opcode`에 실제 연산 기호를 담습니다. 같은 `a + b`라도 기본 타입의 덧셈에는 `BinaryOperator`, 오버로드된 `operator+` 호출에는 `CXXOperatorCallExpr`가 나옵니다. [Clang AST 매처 레퍼런스](https://clang.llvm.org/docs/LibASTMatchersReference.html#traversal-matchers), [Clang JSON 덤퍼 구현](https://clang.llvm.org/doxygen/JSONNodeDumper_8cpp_source.html)

## 블록과 제어 흐름

| 코드에서 찾을 것 | `kind` | 예시 |
| --- | --- | --- |
| 블록 | `CompoundStmt` | 함수 본문의 `{ ... }` |
| 반환 | `ReturnStmt` | `return x;` |
| 조건 분기 | `IfStmt` | `if (ok) { ... } else { ... }` |
| 다중 분기 | `SwitchStmt`, `CaseStmt`, `DefaultStmt` | `switch (x)`, `case 1:`, `default:` |
| 반복 | `ForStmt`, `CXXForRangeStmt`, `WhileStmt`, `DoStmt` | `for (...)`, `for (auto x : xs)`, `while (...)`, `do { ... } while (...)` |
| 반복·분기 제어 | `BreakStmt`, `ContinueStmt` | `break;`, `continue;` |
| 예외 처리 | `CXXTryStmt`, `CXXCatchStmt`, `CXXThrowExpr` | `try`, `catch`, `throw` |

[LLVM 문장·표현식 노드 정의](https://github.com/llvm/llvm-project/blob/main/clang/include/clang/Basic/StmtNodes.td)

## CodeAtlas 예제

저장소 루트에서 다음 명령을 실행하면 예제 소스의 AST를 JSON으로 출력할 수 있습니다. [예제 C++ 소스](../examples/test.cpp)

```sh
clang++ -Xclang -ast-dump=json -fsyntax-only examples/test.cpp
```

`int c = add(a, b);`의 실제 트리에는 함수 이름과 인수를 감싸는 `ImplicitCastExpr`가 있습니다. 아래에서 `→`는 `referencedDecl`이 가리키는 선언을 표시합니다. [저장소의 예제 AST JSON](../examples/ast.json)

```text
DeclStmt
└─ VarDecl c
   └─ CallExpr
      ├─ ImplicitCastExpr (FunctionToPointerDecay)
      │  └─ DeclRefExpr → FunctionDecl add
      ├─ ImplicitCastExpr (LValueToRValue)
      │  └─ DeclRefExpr → VarDecl a
      └─ ImplicitCastExpr (LValueToRValue)
         └─ DeclRefExpr → VarDecl b
```

같은 예제에서 `return a + b;`는 `ReturnStmt` 아래에 `BinaryOperator`를 두며, 그 노드의 `opcode`는 `+`입니다. 두 피연산자의 `DeclRefExpr.referencedDecl.kind`는 `ParmVarDecl`입니다. [저장소의 예제 AST JSON](../examples/ast.json)

## 소스 파일과 노드 위치

- `kind`로 코드의 역할을 확인하고 `loc` 또는 `range.begin`의 소스 위치로 파일을 확인합니다. Clang JSON은 직전에 출력한 위치와 파일명이 같으면 `file`을 생략할 수 있습니다. 예제 JSON의 `main` 선언도 `loc.file`이 생략된 경우입니다. [Clang 소스 위치 출력 구현](https://clang.llvm.org/doxygen/JSONNodeDumper_8cpp_source.html#l00276), [예제 AST JSON](../examples/ast.json)
- 매크로가 펼쳐진 코드를 호출한 파일에 귀속하려면 `expansionLoc`을 봅니다. 토큰이 원래 적힌 위치가 필요하면 `spellingLoc`을 봅니다. [Clang 매크로 위치 출력 구현](https://clang.llvm.org/doxygen/JSONNodeDumper_8cpp_source.html#l00313)
- `ImplicitCastExpr`는 Clang이 삽입한 형 변환입니다. 예제에서는 인수에 해당하는 `DeclRefExpr`가 그 아래 있으므로, 화면에서 변환 노드를 숨기더라도 자식까지 순회해야 변수 참조를 찾을 수 있습니다. [Clang AST 소개](https://clang.llvm.org/docs/IntroductionToTheClangAST.html)
