"""One question as one query: every lookup is a part of it, so Spanner is asked once and works on the parts side by side."""

from google.cloud.spanner_v1 import param_types as types

from spanner.store.lookups import IDENTIFIERS, LONGEST, WORDS, ByMeaning, ByName, ByWords

TOKENS = {WORDS: "word_tokens", IDENTIFIERS: "identifier_tokens"}
LEAVES_TO_SEARCH = 100  # more finds more of the right functions, and takes longer


class Question:
    def __init__(self, lookups, scope, approximate):
        """approximate: use the vector indexes. In one repo every vector is compared all the same: that misses nothing."""
        self.values, self.types = {}, {}
        self._approximate, self._scope, self._in_repo = approximate and not scope.only, self._conditions(scope), []
        if scope.only:  # the rows of a repo lie side by side, so only they are read
            self._in_repo = [f"starts_with(id, {self._add('beginning', f'{scope.only}:', types.STRING)})"]
        self.sql = "\nunion all\n".join(self._list(number, lookup) for number, lookup in enumerate(lookups))

    def _conditions(self, scope):
        found = []
        if scope.only:
            found.append(f"repo = {self._add('repo', scope.only, types.STRING)}")
        elif scope.without:
            hidden = self._add("without", sorted(scope.without), types.Array(types.STRING))
            found.append(f"repo not in unnest({hidden})")
        if scope.lang:
            found.append(f"lang = {self._add('lang', scope.lang, types.STRING)}")
        return found

    def _add(self, name, value, kind):
        self.values[name], self.types[name] = value, kind
        return f"@{name}"

    def _list(self, number, lookup):
        write = {ByWords: self._by_words, ByMeaning: self._by_meaning, ByName: self._by_name}[type(lookup)]
        query = f"{write(number, lookup)} limit {LONGEST[type(lookup)]}"
        signal = self._add(f"signal_{number}", lookup.signal, types.STRING)
        return f"select {signal} as signal, place, id from unnest(array({query})) as id with offset as place"

    def _by_words(self, number, lookup):
        tokens, scores = TOKENS[lookup.column], []
        for i, (word, weight) in enumerate(lookup.weights.items()):
            one = self._add(f"word_{number}_{i}", word, types.STRING)
            scores.append(f"{self._add(f'worth_{number}_{i}', float(weight), types.FLOAT64)} * score({tokens}, {one})")
        any_word = self._add(f"words_{number}", " OR ".join(lookup.weights), types.STRING)
        return self._select("functions_by_word", [f"search({tokens}, {any_word})"], f"{' + '.join(scores)} desc, id")

    def _by_meaning(self, number, lookup):
        vector = self._add(f"vector_{number}", [float(x) for x in lookup.vector], types.Array(types.FLOAT32))
        if self._approximate:
            options = f"""options => json '{{"num_leaves_to_search": {LEAVES_TO_SEARCH}}}'"""
            nearest = f"approx_dot_product({lookup.column}, {vector}, {options}) desc"
            return self._select(f"functions_by_{lookup.column}", [], nearest)
        return self._select(None, self._in_repo, f"dot_product({lookup.column}, {vector}) desc, id")

    def _by_name(self, number, lookup):
        keys = self._add(f"names_{number}", sorted(lookup.keys), types.Array(types.STRING))
        most_used = "if(exported, 2, 1) * users desc, id"
        return self._select("functions_by_name", [f"name_key in unnest({keys})"], most_used)

    def _select(self, index, conditions, order):
        hint = f"@{{force_index={index}}}" if index else ""
        where = " and ".join([*conditions, *self._scope]) or "true"
        return f"select id from functions{hint} where {where} order by {order}"
