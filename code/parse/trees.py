"""From source to a syntax tree."""

import tree_sitter
import tree_sitter_go
import tree_sitter_java
import tree_sitter_python
import tree_sitter_typescript

from parse.file_kinds import language_of
from parse.table.grammar import parser
from parse.table.languages import LANGUAGES

GRAMMARS = {
    "ts": tree_sitter.Language(tree_sitter_typescript.language_typescript()),
    "tsx": tree_sitter.Language(tree_sitter_typescript.language_tsx()),
    "go": tree_sitter.Language(tree_sitter_go.language()),
    "py": tree_sitter.Language(tree_sitter_python.language()),
    "java": tree_sitter.Language(tree_sitter_java.language()),
}
PARSERS = {name: tree_sitter.Parser(grammar) for name, grammar in GRAMMARS.items()}


def parse(path, source):
    """The syntax tree of what readable() leaves of a file."""
    language = language_of(path)
    return (parser(language) if language in LANGUAGES else PARSERS[language]).parse(source)
