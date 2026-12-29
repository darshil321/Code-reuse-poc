"""One entry per language. TypeScript, JavaScript, Go, Python and Java are read by parse/scripts and parse/others."""

from collections import namedtuple

# functions, types: node types that define one. calls: query whose @f is what gets called.
Language = namedtuple("Language", "package grammar endings functions types calls private", defaults=("", None))

C_CALLS = "(call_expression function: (_) @f)"
C_TYPES = ("struct_specifier", "class_specifier", "enum_specifier")
# fmt: off
LANGUAGES = {
    "kotlin": Language(
        "tree_sitter_kotlin", "language", (".kt", ".kts"), ("function_declaration",),
        ("class_declaration", "object_declaration", "companion_object"), "(call_expression . (_) @f)", r"\b(private|protected|internal)\b"),
    "swift": Language(
        "tree_sitter_swift", "language", (".swift",), ("function_declaration", "protocol_function_declaration"),
        ("class_declaration", "protocol_declaration"), "(call_expression . (_) @f)", r"\b(private|fileprivate)\b"),
    "dart": Language(
        "tree_sitter_dart", "language", (".dart",), ("function_signature",),
        ("class_definition", "mixin_declaration", "extension_declaration", "enum_declaration"), "", r"\b_\w+\s*\("),
    "php": Language(
        "tree_sitter_php", "language_php", (".php",), ("function_definition", "method_declaration"),
        ("class_declaration", "interface_declaration", "trait_declaration", "enum_declaration"),
        "(function_call_expression function: (_) @f) (member_call_expression name: (_) @f) (scoped_call_expression name: (_) @f)",
        r"\b(private|protected)\b"),
    "ruby": Language(
        "tree_sitter_ruby", "language", (".rb", ".rake"), ("method", "singleton_method"), ("class", "module"),
        "(call method: (_) @f)"),
    "rust": Language(
        "tree_sitter_rust", "language", (".rs",), ("function_item", "function_signature_item"),
        ("struct_item", "enum_item", "trait_item", "impl_item"), C_CALLS, r"^(?!.*\bpub\b)"),
    "csharp": Language(
        "tree_sitter_c_sharp", "language", (".cs",), ("method_declaration", "local_function_statement"),
        ("class_declaration", "interface_declaration", "struct_declaration", "record_declaration", "enum_declaration"),
        "(invocation_expression function: (_) @f)", r"^(?!.*\b(public|internal)\b)"),
    "c": Language("tree_sitter_c", "language", (".c",), ("function_definition",), C_TYPES, C_CALLS, r"^\s*static\b"),
    "cpp": Language(
        "tree_sitter_cpp", "language", (".cc", ".cpp", ".cxx", ".hpp", ".hh", ".h"), ("function_definition",), C_TYPES, C_CALLS,
        r"^\s*static\b"),
    "shell": Language("tree_sitter_bash", "language", (".sh", ".bash", ".zsh"), ("function_definition",), (), "(command_name (word) @f)"),
    "terraform": Language("tree_sitter_hcl", "language", (".tf", ".hcl"), (), ("block",)),
    "sql": Language(
        "tree_sitter_sql", "language", (".sql",), ("create_function", "create_procedure"),
        ("create_view", "create_materialized_view", "create_table"), "(invocation (object_reference) @f)"),
}
# fmt: on
ENDINGS = {ending: name for name, language in LANGUAGES.items() for ending in language.endings}
