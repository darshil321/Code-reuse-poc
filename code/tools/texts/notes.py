"""What the agent still has to look at after code came in from another project."""

MOST_RUNS = 4


def to_sort_out(piece, missing, named):
    """named: {file: lines} with the other client's name."""
    notes = [_own_file(one) for one in piece.get("own_files", ())]
    if piece.get("left"):
        notes.append(f"these did not come along: {left_text(piece['left'])}")
    if piece.get("runs"):
        notes.append(runs_text(piece))
    if missing:
        notes.append(f"packages that package.json here does not have: {', '.join(missing)}")
    notes += [_client_name(file, lines, piece["project"]) for file, lines in named.items()]
    if not notes:
        return "Nothing to sort out: every import leads to a file or package that is here."
    return "To sort out:\n- " + "\n- ".join(notes)


def _client_name(file, lines, project):
    places = ", ".join(map(str, lines))
    return f"{file} line {places} names {project}: another client must not be named in this code"


def _own_file(one):
    name = f"`{one['name']}` from '{one['module']}'"
    if one["here"]:
        return f"{name}: this project has {' and '.join(one['here'])}"
    there = f", there {one['there'][0]}" if one["there"] else ""
    return f"{name}: not in this project{there}. Bring it too, or do without"


def left_text(left):
    return ", ".join(f"`{name}` from '{module}'" if name != module else f"'{module}'" for name, module in left)


def runs_text(piece):
    return f"Its file also does this when it is loaded, which does not come along: {'; '.join(f'`{line}`' for line in piece['runs'][:MOST_RUNS])}"
