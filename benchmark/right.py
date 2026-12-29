"""Which results are a right answer."""

MISSING = 9999


def rank_of(results, answers):
    return next((place for place, result in enumerate(results, 1) if is_right(result, answers)), MISSING)


def is_right(result, answers):
    """An answer kept under vendor/ is listed in the CSV by its import path, so the end of the path decides."""
    path, symbol = result["symbol"].split("#", 1)
    return any(f"/{path}".endswith(f"/{end}") and symbol.split(".")[-1] == name for end, name in answers)


def right_answers(question):
    """'a or b' answers come with 'path:line or path:line'; any one of them counts."""
    paths = [part.strip().rsplit(":", 1)[0] for part in question["right_function_file"].split(" or ")]
    names = [part.strip() for part in question["right_function"].split(" or ")]
    return {(path, name) for path in paths for name in names}
