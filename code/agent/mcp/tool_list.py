"""The tools as the agent sees them."""

TEXT = {"type": "string"}
TEXTS = {"type": "array", "items": TEXT}
REPO = {**TEXT, "description": "indexed name of the project you work in; only needed outside its folder"}


def _tool(name, description, required, **properties):
    return {
        "name": name,
        "description": description,
        "inputSchema": {"type": "object", "required": required, "properties": properties},
    }


TOOLS = [
    _tool(
        "find_existing",
        "Search all functions, classes, hooks and components of this project and of every other project of the organisation. "
        "Use it before writing something new of about 25 lines or more. Describe the job in general words, not in this feature's own.",
        ["need", "names", "phrases"],
        need={**TEXT, "description": "what is needed, one sentence"},
        names={**TEXTS, "description": "3 to 5 names such a function might have"},
        phrases={**TEXTS, "description": "2 general descriptions of the job"},
        file={**TEXT, "description": "path of the file you are editing"},
        draft_code={
            **TEXT,
            "description": "only for a second try after a weak match: a few lines of how the code might look",
        },
        repo=REPO,
    ),
    _tool(
        "bring_here",
        "Write code of another project into this one: a function, component or whole feature, together with the other files of its project that it needs. "
        "Imports are made to fit. Far cheaper than typing it. Says what still needs care.",
        ["project", "symbol", "to"],
        project={**TEXT, "description": "the project in [brackets]"},
        symbol={**TEXT, "description": "path#name of a result, or only the path for the whole file"},
        to={
            **TEXT,
            "description": "path of the new file, from the top of this project. Files that come along are put next to it",
        },
        tests_to={**TEXT, "description": "path for its tests, when they should come too"},
        changes={
            "type": "array",
            "description": "all texts to replace, in every file, before they are written: names, or what this project needs differently. "
            "An import you replace here does not come along",
            "items": {"type": "object", "required": ["old", "new"], "properties": {"old": TEXT, "new": TEXT}},
        },
        repo=REPO,
    ),
    _tool(
        "show_existing",
        "Read a result with the helpers it needs from its file.",
        ["symbol"],
        symbol={**TEXT, "description": "path#name of a result, or only the path for the whole file"},
        project={**TEXT, "description": "the project in [brackets]; leave it out for this project"},
        repo=REPO,
    ),
    _tool(
        "who_uses",
        "What calls or imports a function, and with steps what uses those in turn. "
        "For questions about how code hangs together, and before a change: these places may break.",
        ["symbol"],
        symbol={**TEXT, "description": "path#name of a result"},
        steps={"type": "integer", "description": "1 to 4, usually 1: the places that use it directly"},
        project={**TEXT, "description": "the project in [brackets]; leave it out for this project"},
        repo=REPO,
    ),
    _tool(
        "check_file",
        "Only when the user asks for it or a to-do is locked: does the file as it is on disk call the function you committed to, and is a new function in it a near copy of an existing one.",
        ["path"],
        path=TEXT,
        must_call={**TEXT, "description": "path#name"},
        repo=REPO,
    ),
]
