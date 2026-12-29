"""What uses a function, step by step: its callers, the callers of those, and so on."""

SURE_CALLS = """select src_file,line,confidence from edge where dst_symbol=? and kind='calls'
                and confidence!='guess' and src_file not like '%test%' limit 60"""
ANY_LINK = "select src_file,line,confidence from edge where dst_symbol=? limit 20"
MOST_USES = 200


def uses(links_to, symbol, depth):
    """Places that call or import a function, nearest first: {symbol, file, line, kind, steps}.

    links_to(symbols): the links that end at any of them, as dictionaries that also have `target` and `caller`.
    """
    found, seen, reached = [], {symbol}, [symbol]
    for steps in range(1, depth + 1):
        links = links_to(reached)[: MOST_USES - len(found)]
        found += [_use(link, steps) for link in links]
        reached = sorted({link["caller"] for link in links} - seen - {None})
        seen.update(reached)
        if not reached or len(found) >= MOST_USES:
            break
    return found


def _use(link, steps):
    line = link["line"] or None  # not known for every import
    return {"symbol": link["symbol"], "file": link["file"], "line": line, "kind": link["kind"], "steps": steps}


def links_in_database(query, targets):
    """The links of one project's own database. A link that is only a guess by name is left out."""
    sql = f"""select e.dst_symbol, e.src_symbol, s.path||'#'||s.name, e.src_file, e.line, e.kind
              from edge e left join symbol s on s.id=e.src_symbol
              where e.dst_symbol in ({",".join("?" * len(targets))}) and e.confidence!='guess'
              order by e.src_file, e.line, e.id limit {MOST_USES}"""
    names = ("target", "caller", "symbol", "file", "line", "kind")
    return [dict(zip(names, values)) for values in query(sql, *targets)]
