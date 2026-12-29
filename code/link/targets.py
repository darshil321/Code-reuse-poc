"""The files that one entry of `exports` or `imports` in a package.json may mean."""

from link.json_text import as_texts

CONDITIONS = ("source", "development", "types", "import", "module", "require", "node", "browser", "default")
MAX_CONDITIONS = 10  # an entry of `exports` can have conditions inside conditions


def targets(value, depth=MAX_CONDITIONS):
    """Every file an entry of `exports` or `imports` may mean, the source first and the built file last."""
    if not depth:
        return []
    if isinstance(value, dict):
        known = [value[condition] for condition in CONDITIONS if condition in value]
        others = [target for condition, target in value.items() if condition not in CONDITIONS]
        return [text for target in known + others for text in targets(target, depth - 1)]
    if isinstance(value, list):
        return [text for target in value for text in targets(target, depth - 1)]
    return as_texts(value)
