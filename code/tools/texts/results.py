"""Search results for the MCP tool find_existing."""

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


def results(found, advice, elsewhere=False):
    if not found:
        return "nothing found"
    label = found[0]["match"]
    return "\n".join(
        [f"MATCH: {label}. {advice[label]}", *(result(place, one, elsewhere) for place, one in enumerate(found, 1))]
    )


def result(place, one, elsewhere):
    where = f"[{one['project']}] " if elsewhere else ""
    doc = " ".join(one["doc"].split())[:DOC]
    lines = [f"{place}. {where}{one['symbol']} ({_facts(one)})", f"   {one['signature'][:SIGNATURE]}"]
    lines += [f"   {doc}"] if doc else []
    lines += [f"   {one['import']}"] if one["import"] else []
    return "\n".join(lines)


def _facts(one):
    facts = [f"{one['lines']} lines", f"used in {one['used_by_files']} files"]
    facts += ["tested"] if one["has_test"] else []
    facts += [] if one["exported"] else ["NOT exported"]
    return ", ".join(facts)
