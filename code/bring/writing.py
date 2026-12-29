"""Change code and write it into new files, all of them or none."""

from pathlib import Path


def changed(codes, changes):
    """The codes after every {old, new}. An `old` that is in none of them is an error: the agent expected something else."""
    for change in changes:
        if not change["old"]:
            raise ValueError("an empty text cannot be changed")
        if not any(change["old"] in code for code in codes):
            raise ValueError(f"not in the code: {change['old']!r}. Nothing was written")
        codes = [code.replace(change["old"], change["new"]) for code in codes]
    return codes


def write(root, files):
    """Create new files, (path, code) pairs, inside the project: all of them or none. Never replaces a file."""
    targets = [(Path(root).resolve() / inside(root, to), code) for to, code in files]
    if len({str(target).lower() for target, _ in targets}) < len(targets):
        raise ValueError("two files would get the same place. Nothing was written")
    there = next((to for (to, _), (target, _) in zip(files, targets, strict=True) if target.exists()), None)
    if there:
        raise ValueError(
            f"{there} is there already. Give a new file, or read the code with show_existing and edit the file yourself"
        )
    _create(targets)


def inside(root, to):
    """A path as it is written from the top of the project. One that leads out of it is an error."""
    base = Path(root).resolve()
    target = (base / to).resolve()
    if (
        not to
        or target == base
        or base not in target.parents
        or ".git" in map(str.lower, target.relative_to(base).parts)
    ):
        raise ValueError(f"{to!r} is not a file inside this project")
    return target.relative_to(base).as_posix()


def _create(targets):
    made = []
    try:
        for target, code in targets:
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, "x", encoding="utf8") as handle:
                made.append(target)
                handle.write(code)
    except OSError as problem:
        for target in made:
            target.unlink()
        raise ValueError(f"{problem}. Nothing was written") from problem
