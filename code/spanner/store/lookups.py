"""What one question looks up. Every lookup gives one ranked list."""

from collections import namedtuple

# Functions that use any of these words. weights: {word: what one use of it is worth}.
ByWords = namedtuple("ByWords", "signal column weights")
# Functions whose vector points the same way.
ByMeaning = namedtuple("ByMeaning", "signal column vector")
# Functions with one of these names, however it is spelled.
ByName = namedtuple("ByName", "signal keys")

WORDS, IDENTIFIERS = "words", "identifiers"
ABOUT, CODE = "about", "code"

# Where to look. only: one repo, or None for all but those in `without`. lang: one language, or None.
Scope = namedtuple("Scope", "only without lang", defaults=(None, (), None))

# How many functions a list has. By words there are more, because they are put in their final order afterwards.
LONGEST = {ByWords: 300, ByMeaning: 200, ByName: 50}
