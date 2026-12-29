"""What the server finds, as short text for a coding agent: every word here is paid for and read in each search."""
OWN, OTHERS = 5, 3
MOST_LINES = {"strong": 260, "likely": 260, "weak": 100}  # longer code of the first result is not sent unasked
MOST_LINES_ALONG = 200  # of the files that come along; with more only their names are said
MOST_RUNS = 4
DOC = 160
SIGNATURE = 200
OWN_ADVICE = {
    "strong": "The first one very likely does the job: import it.",
    "likely": "The first one may do the job. Go by its signature and comment.",
    "weak": "No clear winner. If none of these fits by name and signature, there is probably none.",
}
OTHERS_ADVICE = {
    "strong": "The first one very likely does the job.",
    "likely": "The first one may do the job.",
    "weak": "No clear winner. Read one with show_existing only if its name and signature fit.",
}
BRING = (
    "If this does the job, call bring_here: it writes this code into your project{all_of_it}, with imports that fit and everything you want changed. "
    "It is in use there, so keep it as it is and do not type it again to make it shorter or prettier. Put all that this project needs differently into `changes` of that one call: they reach every file."
)


def result(place, one, elsewhere):
    where = f"[{one['project']}] " if elsewhere else ""
    doc = " ".join(one["doc"].split())[:DOC]
    facts = f"{one['lines']} lines, used in {one['used_by_files']} files" + (", tested" if one["has_test"] else "") + ("" if one["exported"] else ", NOT exported")
    return "\n".join(filter(None, [
        f"{place}. {where}{one['symbol']} ({facts})", f"   {one['signature'][:SIGNATURE]}", doc and f"   {doc}", one["import"] and f"   {one['import']}",
    ]))


def results(found, advice, elsewhere=False):
    if not found:
        return "nothing found"
    label = found[0]["match"]
    return "\n".join([f"MATCH: {label}. {advice[label]}", *(result(place, one, elsewhere) for place, one in enumerate(found, 1))])


def part_line(part):
    return f"{part['to']}, {part['lines']} lines" + (f" ({', '.join(part['names'])})" if part["names"] else "")


def _pairs(found):
    return ", ".join(f"`{name}` ({path})" for name, path in found.items())


def taken(piece):
    """The code of the asked piece, and what else belongs to it."""
    also = f"\n(The file also exports {', '.join(piece['also'])}. Its path without a #name brings all of it.)" if piece["also"] else ""
    return f"[{piece['project']}] {piece['path']}, {piece['lines']} lines with what it needs from its file, long comments shortened:\n{piece['code']}{also}"


def along_code(piece):
    """The code of the files that come along, when it is not too long."""
    along = piece.get("parts", ())[1:]
    if not along or sum(part["lines"] for part in along) > MOST_LINES_ALONG:
        return ""
    return "\nThese files come along:\n" + "\n".join(f"--- {part_line(part)}\n{part['code']}" for part in along)


def offer(piece):
    """What bring_here would do with a piece of another project."""
    along, tests = piece["parts"][1:], piece.get("tests")
    notes = [BRING.format(all_of_it=f" together with the {len(along)} files it needs" if len(along) > 1 else " together with the file it needs" if along else "")]
    if along and not along_code(piece):
        notes.append(f"These come along: {'; '.join(map(part_line, along))}.")
    if tests:
        notes.append(f"Its own tests, {tests['lines']} lines, come too when you give tests_to.")
    if piece.get("used_here"):
        notes.append(f"Taken from this project, which has the same code: {_pairs(piece['used_here'])}.")
    if piece.get("differs"):
        notes.append(f"This project has something else under the same name: {_pairs(piece['differs'])}. To use that instead, replace the import through `changes`.")
    if piece.get("left"):
        notes.append(f"These do not come along: {_left(piece['left'])}.")
    if piece.get("runs"):
        notes.append(_runs(piece))
    return "\n".join(notes)


def _runs(piece):
    return f"Its file also does this when it is loaded, which does not come along: {'; '.join(f'`{line}`' for line in piece['runs'][:MOST_RUNS])}"


def _left(left):
    return ", ".join(f"`{name}` from '{module}'" if name != module else f"'{module}'" for name, module in left)


def _own_file(one):
    name = f"`{one['name']}` from '{one['module']}'"
    if one["here"]:
        return f"{name}: this project has {' and '.join(one['here'])}"
    there = f", there {one['there'][0]}" if one["there"] else ""
    return f"{name}: not in this project{there}. Bring it too, or do without"


def written(piece):
    """The files that bring_here made."""
    return "\n".join(f"- {part['to']} is there already with the same code" if part["is_there"] else f"- {part_line(part)}" for part in piece["parts"])


def to_sort_out(piece, missing, named):
    """What the agent still has to look at after code came in from another project. named: {file: lines} with the other client's name."""
    notes = [_own_file(one) for one in piece.get("own_files", ())]
    if piece.get("left"):
        notes.append(f"these did not come along: {_left(piece['left'])}")
    if piece.get("runs"):
        notes.append(_runs(piece))
    if missing:
        notes.append(f"packages that package.json here does not have: {', '.join(missing)}")
    notes += [f"{file} line {', '.join(map(str, lines))} names {piece['project']}: another client must not be named in this code" for file, lines in named.items()]
    return "To sort out:\n- " + "\n- ".join(notes) if notes else "Nothing to sort out: every import leads to a file or package that is here."
