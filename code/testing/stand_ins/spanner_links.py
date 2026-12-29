"""Who calls and imports what, in the stand-in for Spanner."""


class FakeLinks:
    def calls_of(self, id_):
        links = [link for link in self.tables["links"].values() if link["target"] == id_]
        return [(link["file"], link["line"], link["certainty"]) for link in list(filter(_is_sure, links)) or links]

    def links_to(self, targets, most):
        links = [link for link in self.tables["links"].values() if link["target"] in targets]
        links = [{**link, "symbol": self._symbol(link["caller"])} for link in links if link["certainty"] != "guess"]
        return sorted(links, key=lambda link: (link["file"], link["line"], link["id"]))[:most]

    def _symbol(self, id_):
        return next((f"{row['path']}#{row['name']}" for row in self.functions([id_])), None)


def _is_sure(link):
    return link["kind"] == "calls" and link["certainty"] != "guess" and "test" not in link["file"].lower()
