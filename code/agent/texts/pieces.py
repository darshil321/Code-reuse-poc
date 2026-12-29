"""Code of another project, and what bring_here would do with it."""

from agent.texts.notes import left_text, runs_text

MOST_LINES_ALONG = 200  # of the files that come along; with more only their names are said
BRING = (
    "If this does the job, call bring_here: it writes this code into your project{all_of_it}, with imports that fit and everything you want changed. "
    "It is in use there, so keep it as it is and do not type it again to make it shorter or prettier. Put all that this project needs differently into `changes` of that one call: they reach every file."
)


def taken(piece):
    """The code of the asked piece, and what else belongs to it."""
    also = (
        f"\n(The file also exports {', '.join(piece['also'])}. Its path without a #name brings all of it.)"
        if piece["also"]
        else ""
    )
    return f"[{piece['project']}] {piece['path']}, {piece['lines']} lines with what it needs from its file, long comments shortened:\n{piece['code']}{also}"


def offer(piece):
    """What bring_here would do with a piece of another project."""
    along, tests = piece["parts"][1:], piece.get("tests")
    notes = [_advice(along)]
    if along and not along_code(piece):
        notes.append(f"These come along: {'; '.join(map(part_line, along))}.")
    if tests:
        notes.append(f"Its own tests, {tests['lines']} lines, come too when you give tests_to.")
    if piece.get("used_here"):
        notes.append(f"Taken from this project, which has the same code: {_pairs(piece['used_here'])}.")
    if piece.get("differs"):
        notes.append(
            f"This project has something else under the same name: {_pairs(piece['differs'])}. "
            "To use that instead, replace the import through `changes`."
        )
    if piece.get("left"):
        notes.append(f"These do not come along: {left_text(piece['left'])}.")
    if piece.get("runs"):
        notes.append(runs_text(piece))
    return "\n".join(notes)


def along_code(piece):
    """The code of the files that come along, when it is not too long."""
    along = piece.get("parts", ())[1:]
    if not along or sum(part["lines"] for part in along) > MOST_LINES_ALONG:
        return ""
    return "\nThese files come along:\n" + "\n".join(f"--- {part_line(part)}\n{part['code']}" for part in along)


def _advice(along):
    files = f"the {len(along)} files it needs" if len(along) > 1 else "the file it needs"
    return BRING.format(all_of_it=f" together with {files}" if along else "")


def _pairs(found):
    return ", ".join(f"`{name}` ({path})" for name, path in found.items())


def written(parts):
    """The files that bring_here made."""
    return "\n".join(f"- {_written(part)}" for part in parts)


def _written(part):
    return f"{part['to']} is there already with the same code" if part["is_there"] else part_line(part)


def part_line(part):
    return f"{part['to']}, {part['lines']} lines" + (f" ({', '.join(part['names'])})" if part["names"] else "")
