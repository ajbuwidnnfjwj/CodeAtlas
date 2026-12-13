ROOT_KIND = "TranslationUnitDecl"

DECL_KINDS = {
    "FunctionDecl", "CXXMethodDecl", "CXXConstructorDecl", "CXXDestructorDecl", "VarDecl",
    "ParmVarDecl", "FieldDecl", "CXXRecordDecl", "EnumDecl", "EnumConstantDecl",
}

STMT_KINDS = {
    "DeclStmt", "CompoundStmt", "ReturnStmt", "IfStmt", "SwitchStmt", "CaseStmt",
    "DefaultStmt", "ForStmt", "CXXForRangeStmt", "WhileStmt", "DoStmt", "BreakStmt",
    "ContinueStmt", "CXXTryStmt", "CXXCatchStmt",
}

EXPR_KINDS = {
    "CallExpr", "CXXMemberCallExpr", "CXXConstructExpr", "CXXTemporaryObjectExpr",
    "LambdaExpr", "DeclRefExpr", "MemberExpr", "ArraySubscriptExpr", "BinaryOperator",
    "CompoundAssignOperator", "UnaryOperator", "ConditionalOperator",
    "CXXOperatorCallExpr", "CXXRewrittenBinaryOperator", "CStyleCastExpr",
    "CXXStaticCastExpr", "CXXDynamicCastExpr", "CXXReinterpretCastExpr",
    "CXXConstCastExpr", "CXXNewExpr", "CXXDeleteExpr", "IntegerLiteral",
    "FloatingLiteral", "StringLiteral", "CharacterLiteral", "CXXBoolLiteralExpr",
    "CXXNullPtrLiteralExpr", "InitListExpr", "CXXThrowExpr",
}

EXPRS = {ROOT_KIND} | DECL_KINDS | STMT_KINDS | EXPR_KINDS
