ROOT_KIND = "TranslationUnitDecl"

DECL_KINDS = set([
    "FunctionDecl",
    "CXXMethodDecl",
    "CXXConstructorDecl",
    "CXXDestructorDecl",
    "VarDecl",
    "ParmVarDecl",
    "FieldDecl",
    "CXXRecordDecl",
    "EnumDecl",
    "EnumConstantDecl",
])

STMT_KINDS = set([
    "DeclStmt",
    "CompoundStmt",
    "ReturnStmt",
    "IfStmt",
    "SwitchStmt",
    "CaseStmt",
    "DefaultStmt",
    "ForStmt",
    "CXXForRangeStmt",
    "WhileStmt",
    "DoStmt",
    "BreakStmt",
    "ContinueStmt",
    "CXXTryStmt",
    "CXXCatchStmt",
])

EXPR_KINDS = set([
    "CallExpr",
    "CXXMemberCallExpr",
    "CXXConstructExpr",
    "CXXTemporaryObjectExpr",
    "LambdaExpr",
    "DeclRefExpr",
    "MemberExpr",
    "ArraySubscriptExpr",
    "BinaryOperator",
    "CompoundAssignOperator",
    "UnaryOperator",
    "ConditionalOperator",
    "CXXOperatorCallExpr",
    "CXXRewrittenBinaryOperator",
    "CStyleCastExpr",
    "CXXStaticCastExpr",
    "CXXDynamicCastExpr",
    "CXXReinterpretCastExpr",
    "CXXConstCastExpr",
    "CXXNewExpr",
    "CXXDeleteExpr",
    "IntegerLiteral",
    "FloatingLiteral",
    "StringLiteral",
    "CharacterLiteral",
    "CXXBoolLiteralExpr",
    "CXXNullPtrLiteralExpr",
    "InitListExpr",
    "CXXThrowExpr",
])


EXPRS = set([
    ROOT_KIND ,*DECL_KINDS, *STMT_KINDS, *EXPR_KINDS
])