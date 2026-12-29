"""Every way to export something is followed."""

import pytest

from testing.sample_repos.features import bring, loose_ends, written


@pytest.mark.parametrize(
    "files, wanted",
    [
        (
            {
                "x.ts": "import { default as go } from './y'\nexport const x = () => go()\n",
                "y.ts": "export default function run() {}\nexport const z = 1\n",
            },
            "import { default as go } from './y'",
        ),
        (
            {
                "x.ts": "import type Go from './y'\nexport const x = (go: Go) => go\n",
                "y.ts": "type Go = 1\nexport default Go\n",
            },
            "import type Go from './y'",
        ),
        (
            {
                "x.ts": "import { Card } from './all'\nexport const x = () => Card\n",
                "all/index.ts": "export { default as Card } from './Card'\n",
                "all/Card.ts": "const Card = 1\nexport default Card\n",
            },
            "import Card from './Card'",
        ),
        (
            {
                "x.ts": "import { b as c } from './y'\nexport const x = () => c\n",
                "y.ts": "const a = 1\nexport { a as b }\n",
            },
            "import { b as c } from './y'",
        ),
        (
            {
                "x.ts": "import { a } from './y'\nexport const x = () => a\n",
                "y.ts": "import { a } from './z'\nexport { a }\n",
                "z.ts": "export const a = 1\n",
            },
            "import { a } from './z'",
        ),
        ({"x.ts": "export const x = () => import('./y')\n", "y.ts": "export const y = 1\n"}, "import('./y')"),
        (
            {"x.ts": "import cfg from './y'\nexport const x = () => cfg\n", "y.ts": "export default { a: 1 }\n"},
            "import cfg from './y'",
        ),
        (
            {
                "x.ts": "import { x as again } from './y'\nexport const x = () => again\n",
                "y.ts": "export * from './x'\nexport * from './z'\n",
                "z.ts": "export const z = 1\n",
            },
            "again",
        ),
        (
            {
                "x.js": "const { y } = require('./y')\nmodule.exports = { x: () => y }\n",
                "y.js": "module.exports = { y: 1 }\n",
            },
            "require('./y')",
        ),
    ],
)
def test_ways_to_share(files, wanted):
    root = next(iter(files))
    whole = root.endswith(".js") or "again" in files[root]
    result = bring(
        {f"a/{path}": text for path, text in files.items()}, None, f"a/{root}", None if whole else ("x",), f"src/{root}"
    )
    assert wanted in written(result)[f"src/{root}"] and loose_ends(result) == []
