"""Read from the shared index who calls and imports what."""

from google.cloud.spanner_v1 import param_types as types

TEXT, TEXTS = types.STRING, types.Array(types.STRING)
SURE_CALLS = "kind = 'calls' and certainty != 'guess' and lower(file) not like '%test%'"


class Links:
    def __init__(self, database):
        self._database = database

    def calls_of(self, id_):
        def places(which):
            sql = f"select file, line, certainty from links where target = @id and {which} order by kind, file, line, id limit 60"
            return [tuple(row.values()) for row in self._rows(sql, "file, line, certainty", id=id_)]

        return places(SURE_CALLS) or places("true")

    def links_to(self, targets, most):
        columns = "target, caller, symbol, file, line, kind"
        sql = f"""select l.target, l.caller, concat(f.path, '#', f.name) as symbol, l.file, l.line, l.kind
                  from links l left join functions f on f.id = l.caller
                  where l.target in unnest(@targets) and l.certainty != 'guess'
                  order by l.file, l.line, l.id limit {most}"""
        return self._rows(sql, columns, targets=targets)

    def _rows(self, sql, columns, **values):
        kinds = {name: TEXTS if isinstance(value, list) else TEXT for name, value in values.items()}
        with self._database.snapshot() as snapshot:
            found = list(snapshot.execute_sql(sql, values or None, kinds or None))
        return [dict(zip(columns.split(", "), row)) for row in found]
