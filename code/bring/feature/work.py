"""What is known about a feature while it is being put together."""

import re
from dataclasses import dataclass, field


@dataclass
class Work:
    there: object  # the Files of the project it comes from
    here: object  # the Files of the project it goes to
    exported: object  # from a name to the files here that export it
    leave: tuple  # texts with imports that somebody else takes care of
    wanted: dict = field(default_factory=dict)  # {file there: names, or None for the whole file}
    pieces: dict = field(default_factory=dict)  # {file there: its Piece}
    places: dict = field(default_factory=dict)  # {file there: path here}
    chosen: dict = field(default_factory=dict)  # {(file, name) there: a Source, or None when it does not come}
    used: dict = field(default_factory=dict)  # {name: file here} of what this project has word for word
    differs: dict = field(
        default_factory=dict
    )  # {name: file here} of what is called the same here and is something else
    left: dict = field(default_factory=dict)  # {(name, module): True} of what does not come

    def is_left(self, module):
        """Whether somebody else takes care of this import."""
        is_in = re.compile(rf"(?<![\w./@~-]){re.escape(module)}(?![\w./-])")
        return any(is_in.search(text) for text in self.leave)

    def used_files(self):
        """{file there: file here} of what is taken from this project."""
        return {target: source.file for (target, _), source in self.chosen.items() if source and source.is_here}
