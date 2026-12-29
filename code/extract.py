"""Tree-sitter extraction: symbols, calls, imports for TS/JS, Go, Python, Java. Other languages: languages.py."""
import re, hashlib
import languages, sharing
import tree_sitter as T
import tree_sitter_typescript as _ts, tree_sitter_go as _go, tree_sitter_python as _py, tree_sitter_java as _ja

LANGS = {"ts": T.Language(_ts.language_typescript()), "tsx": T.Language(_ts.language_tsx()),
         "go": T.Language(_go.language()), "py": T.Language(_py.language()), "java": T.Language(_ja.language())}
PARSERS = {k: T.Parser(v) for k, v in LANGS.items()}
EXT = {".ts": "ts", ".mts": "ts", ".cts": "ts", ".tsx": "tsx", ".js": "tsx", ".jsx": "tsx", ".mjs": "tsx",
       ".go": "go", ".py": "py", ".java": "java", ".ipynb": "py", ".vue": "ts", ".svelte": "ts", **languages.ENDINGS}
FAMILY = {**{name: name for name in languages.LANGUAGES}, "c": "cpp", "ts": "typescript", "tsx": "typescript", "go": "go", "py": "python", "java": "java"}
SKIP = re.compile(r"(^|/)(node_modules|vendor|third_party|dist|build/(?!lib)|\.yarn|__snapshots__|testdata|storybook-static)/|"
                  r"(^|/)(Pods|DerivedData|\.dart_tool|\.terraform|\.ipynb_checkpoints)/|\.(g|freezed)\.dart$|\.Designer\.cs$|"
                  r"\.min\.js$|\.pb\.go$|\.pb\.gw\.go$|zz_generated|_pb2(_grpc)?\.py|\.d\.ts$|\.gen\.(ts|go)$|_gen\.(ts|go)$|\.generated\.|/generated/|/migrations/\d")
TEST = re.compile(r"(^|/)(tests?|__tests__|__mocks__|e2e|e2e-tests?|test_utils?|test-utils|testing|testutils?|fixtures|mocks?|integration-tests|functional_tests|cypress|playwright|scout)(/|$)|"
                  r"\.(test|spec|stories|story|cy|mock|mocks)\.[a-z]+$|_test\.go$|(^|/)test_[^/]*\.py$|_test\.py$|conftest\.py$|Tests?\.(java|kt|php|cs|swift)$|_(spec|test)\.(rb|dart|rs)$|(^|/)(spec|\w+Tests)/|(^|/)test/")
TESTCASE = re.compile(r"\.(test|spec|stories|story|cy)\.[a-z]+$|_test\.go$|(^|/)test_[^/]*\.py$|_test\.py$|Tests?\.(java|kt|php|cs|swift)$|_(spec|test)\.(rb|dart|rs)$")

def lang_of(path):
    i = path.rfind(".")
    return EXT.get(path[i:]) if i > 0 else None

def parse(path, src):
    """The syntax tree of what languages.readable() leaves of a file."""
    lg = lang_of(path)
    return (languages.parser(lg) if lg in languages.LANGUAGES else PARSERS[lg]).parse(src)

def file_component(path, src):
    """A .vue or .svelte file is itself one component, named after the file."""
    name = sharing.file_name(path)
    return dict(name=name, kind="class", parent=None, exported=True, line=1, end=src.count(b"\n") + 1, sig=f"<{name}> component",
        doc="", hash=body_hash(src.decode("utf8", "replace")), b0=0, b1=len(src))

def txt(n, src): return src[n.start_byte:n.end_byte].decode("utf8", "replace")

CALLQ = {
 "ts": "(call_expression function: (_) @f) (new_expression constructor: (_) @f)",
 "tsx": "(call_expression function: (_) @f) (new_expression constructor: (_) @f) (jsx_opening_element name: (_) @f) (jsx_self_closing_element name: (_) @f)",
 "go": "(call_expression function: (_) @f)", "py": "(call function: (_) @f)",
 "java": "(method_invocation) @f (object_creation_expression type: (_) @f)"}
QUERIES = {k: T.Query(LANGS[k], v) for k, v in CALLQ.items()}

def clean_doc(s):
    s = re.sub(r"^\s*(/\*\*?|\*/|\*|//+|#+)\s?", "", s, flags=re.M)
    s = re.sub(r"\*/\s*$", "", s)
    return re.sub(r"[ \t]+", " ", s).strip()[:1200]

def prev_comment(n, src, kinds=("comment", "line_comment", "block_comment")):
    out, p, line = [], n.prev_sibling, n.start_point[0]
    while p is not None and p.type in kinds and line - p.end_point[0] <= 1:
        out.append(txt(p, src)); line = p.start_point[0]; p = p.prev_sibling
    return clean_doc("\n".join(reversed(out)))

def sig(n, src):
    b = n.child_by_field_name("body")
    e = b.start_byte if b is not None else min(n.end_byte, n.start_byte + 400)
    return re.sub(r"\s+", " ", src[n.start_byte:e].decode("utf8", "replace")).strip(" {:")[:400]

def body_hash(s): return hashlib.sha1(re.sub(r"\s+", "", s).encode()).hexdigest()[:16]

def extract(path, src):
    lg = lang_of(path)
    if not lg: return None
    src = languages.readable(path, src)
    root = parse(path, src).root_node
    if lg in languages.LANGUAGES:
        return dict(path=path, lang=FAMILY[lg], syms=languages.symbols(lg, root, src), imports=[], reexports=[], default=None, calls=languages.calls(lg, root, src))
    syms, imports, reexp, named_exports, default = [], [], [], set(), None
    def add(name, kind, node, span, doc, exported, parent=None, signode=None):
        t = txt(span, src)
        syms.append(dict(name=name, kind=kind, parent=parent, exported=exported, line=span.start_point[0]+1,
            end=span.end_point[0]+1, sig=sig(signode or node, src), doc=doc, hash=body_hash(t), b0=span.start_byte, b1=span.end_byte))
    if lg in ("ts", "tsx"):
        def decl(d, span, exp, doc):
            ty = d.type
            if ty in ("function_declaration", "generator_function_declaration", "function_signature"):
                n = d.child_by_field_name("name"); add(txt(n, src) if n else sharing.file_name(path), "function", d, span, doc, exp)
            elif ty in ("lexical_declaration", "variable_declaration"):
                for v in d.named_children:
                    if v.type != "variable_declarator": continue
                    old_imports = sharing.required(v, src)
                    if old_imports is not None: imports.extend(old_imports); continue
                    n, val = v.child_by_field_name("name"), v.child_by_field_name("value")
                    if n is None or n.type != "identifier": continue
                    k = "const"; sn = v
                    if val is not None and val.type in ("arrow_function", "function_expression", "function"): k = "function"; sn = val
                    elif val is not None and val.type == "call_expression": k = "value_fn"
                    elif not exp: continue
                    add(txt(n, src), k, v, span, doc, exp, signode=sn)
                    if k == "function": syms[-1]["sig"] = (txt(n, src) + " = " + syms[-1]["sig"])[:400]
            elif ty in ("class_declaration", "abstract_class_declaration"):
                n = d.child_by_field_name("name"); cn = txt(n, src) if n else sharing.file_name(path)
                add(cn, "class", d, span, doc, exp)
                b = d.child_by_field_name("body")
                for m in (b.named_children if b else []):
                    if m.type == "method_definition":
                        mn = txt(m.child_by_field_name("name"), src); s0 = txt(m, src)[:40]
                        if mn != "constructor": add(mn, "method", m, m, prev_comment(m, src), exp and not re.match(r"(private|protected|#)", s0) and mn[0] != "#", cn)
                    elif m.type == "public_field_definition":
                        v = m.child_by_field_name("value")
                        if v is not None and v.type == "arrow_function":
                            add(txt(m.child_by_field_name("name"), src), "method", m, m, prev_comment(m, src), exp, cn)
        for n in root.named_children:
            if n.type == "export_statement":
                s = n.child_by_field_name("source"); d = n.child_by_field_name("declaration"); before = len(syms)
                if s is not None:
                    mod = txt(s, src).strip("'\"`"); names = []
                    for c in n.named_children:
                        if c.type == "export_clause":
                            for sp in c.named_children:
                                if sp.type == "export_specifier":
                                    a = sp.child_by_field_name("name"); b = sp.child_by_field_name("alias")
                                    names.append((txt(a, src), txt(b or a, src)))
                    reexp.append((mod, names or None))
                elif d is not None:
                    decl(d, n, True, prev_comment(n, src))
                    if any(c.type == "default" for c in n.children) and len(syms) > before: default = syms[before]["name"]
                else:
                    for c in n.named_children:
                        if c.type == "export_clause":
                            for sp in c.named_children:
                                a = sp.child_by_field_name("name"); b = sp.child_by_field_name("alias")
                                if a is not None: named_exports.add(txt(a, src))
                                if b is not None and txt(b, src) == "default": default = txt(a, src)
                        elif c.type in sharing.FUNCTIONS:
                            default = sharing.file_name(path); add(default, "function", c, n, prev_comment(n, src), True)
                        elif c.type in ("identifier", "call_expression"):
                            default = sharing.wrapped_name(c, src)
                            if default: named_exports.add(default)
            elif n.type == "import_statement":
                s = n.child_by_field_name("source")
                if s is None: continue
                mod = txt(s, src).strip("'\"`")
                for c in n.named_children:
                    if c.type != "import_clause": continue
                    for x in c.named_children:
                        if x.type == "identifier": imports.append((mod, "default", txt(x, src)))
                        elif x.type == "namespace_import": imports.append((mod, "*", txt(x.named_children[0], src)))
                        elif x.type == "named_imports":
                            for sp in x.named_children:
                                a = sp.child_by_field_name("name"); b = sp.child_by_field_name("alias")
                                if a is not None: imports.append((mod, txt(a, src), txt(b or a, src)))
            elif n.type == "expression_statement":
                for shared, value in sharing.assigned(n, src):
                    if value.type in sharing.FUNCTIONS: add(shared or sharing.file_name(path), "function", value, n, prev_comment(n, src), True)
                    known = txt(value, src) if value.type == "shorthand_property_identifier" else sharing.wrapped_name(value, src)
                    if known: named_exports.add(known)
                    if shared is None: default = known or (syms[-1]["name"] if value.type in sharing.FUNCTIONS else None)
            else: decl(n, n, False, prev_comment(n, src))
        for s in syms:
            if s["name"] in named_exports and not s["parent"]: s["exported"] = True
    elif lg == "go":
        for n in root.named_children:
            if n.type == "function_declaration":
                nm = txt(n.child_by_field_name("name"), src); add(nm, "function", n, n, prev_comment(n, src), nm[0].isupper())
            elif n.type == "method_declaration":
                nm = txt(n.child_by_field_name("name"), src); r = re.findall(r"\w+", txt(n.child_by_field_name("receiver"), src))
                rt = [x for x in r if x[0].isalpha()]; p = rt[1] if len(rt) > 1 else (rt[0] if rt else "")
                add(nm, "method", n, n, prev_comment(n, src), nm[0].isupper() and p[:1].isupper(), p)
            elif n.type == "import_declaration":
                st = [n]
                while st:
                    x = st.pop()
                    if x.type == "import_spec":
                        pth = txt(x.child_by_field_name("path"), src).strip('"`'); a = x.child_by_field_name("name")
                        imports.append((pth, "*", txt(a, src) if a else pth.rsplit("/", 1)[-1]))
                    else: st.extend(x.named_children)
    elif lg == "py":
        def pydoc(f):
            b = f.child_by_field_name("body")
            if b and b.named_children:
                e = b.named_children[0]
                if e.type == "expression_statement" and e.named_children and e.named_children[0].type == "string": e = e.named_children[0]
                if e.type == "string": return clean_doc(txt(e, src).strip("rbuf").strip("\"'"))
            return ""
        def pydecl(n, parent=None, pexp=True):
            span = n
            if n.type == "decorated_definition": n = n.child_by_field_name("definition")
            if n is None: return
            if n.type == "function_definition":
                nm = txt(n.child_by_field_name("name"), src)
                if parent and nm.startswith("__"): return
                add(nm, "method" if parent else "function", n, span, pydoc(n) or prev_comment(span, src), pexp and not nm.startswith("_"), parent)
            elif n.type == "class_definition" and not parent:
                nm = txt(n.child_by_field_name("name"), src); e = not nm.startswith("_")
                add(nm, "class", n, span, pydoc(n), e)
                for m in n.child_by_field_name("body").named_children: pydecl(m, nm, e)
        def walk(n):
            for c in n.named_children:
                if c.type in ("function_definition", "class_definition", "decorated_definition"): pydecl(c)
                elif c.type in ("if_statement", "try_statement", "block", "else_clause", "except_clause"): walk(c)
        walk(root)
        st = [root]
        while st:
            x = st.pop()
            if x.type == "import_from_statement":
                m = x.child_by_field_name("module_name"); mod = txt(m, src)
                for c in x.children_by_field_name("name"):
                    if c.type == "aliased_import": imports.append((mod, txt(c.child_by_field_name("name"), src), txt(c.child_by_field_name("alias"), src)))
                    else: imports.append((mod, txt(c, src), txt(c, src)))
            elif x.type == "import_statement":
                for c in x.named_children:
                    if c.type == "aliased_import": imports.append((txt(c.child_by_field_name("name"), src), "*", txt(c.child_by_field_name("alias"), src)))
                    else: imports.append((txt(c, src), "*", txt(c, src)))
            elif x.type not in ("expression_statement", "string"): st.extend(x.named_children)
    elif lg == "java":
        def cls(n, outer=None):
            nm = txt(n.child_by_field_name("name"), src); pub = "public" in txt(n, src)[:200].split("{")[0]
            if not outer: add(nm, "class", n, n, prev_comment(n, src), pub)
            b = n.child_by_field_name("body")
            for m in (b.named_children if b else []):
                if m.type == "method_declaration":
                    h = txt(m, src).split("{")[0]
                    add(txt(m.child_by_field_name("name"), src), "method", m, m, prev_comment(m, src), pub and "public" in h, nm)
                elif m.type in ("class_declaration", "interface_declaration"): cls(m, nm)
        for n in root.named_children:
            if n.type in ("class_declaration", "interface_declaration", "enum_declaration"): cls(n)
            elif n.type == "import_declaration":
                t = re.sub(r"^import\s+(static\s+)?|;$", "", txt(n, src).strip()).strip(); imports.append((t.rsplit(".", 1)[0], t.rsplit(".", 1)[-1], t.rsplit(".", 1)[-1]))
    if path.endswith((".vue", ".svelte")): syms.append(file_component(path, src))
    calls = []
    for _, cap in T.QueryCursor(QUERIES[lg]).matches(root):
        for n in cap.get("f", []):
            if n.type == "method_invocation":
                o = n.child_by_field_name("object"); s = (txt(o, src)[-60:] + "." if o else "") + txt(n.child_by_field_name("name"), src)
            else: s = txt(n, src)
            s = re.sub(r"\s+", "", s)
            if len(s) > 90: s = s[-90:]
            if re.search(r"[\w$]$", s): calls.append((s, n.start_point[0]+1, n.start_byte))
    return dict(path=path, lang=FAMILY[lg], syms=syms, imports=imports, reexports=reexp, default=default, calls=calls)
