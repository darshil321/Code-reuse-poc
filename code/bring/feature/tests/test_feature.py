"""A feature that is spread over several files comes over as a whole and fits together again."""

from testing.sample_repos.features import CN, OLD, bring, loose_ends, written


def test_all_files_come_and_find_each_other():
    result = bring(OLD)
    files = written(result)
    assert set(files) == {
        f"src/cart/{name}" for name in ("Cart.tsx", "Badge.tsx", "rules.ts", "money.ts", "types.ts", "cn.ts")
    }
    cart = files["src/cart/Cart.tsx"]
    for line in (
        "import { useMemo } from 'react'",
        "import { money } from './money'",
        "import { type Money } from './types'",
        "import Badge from './Badge'",
        "import * as rules from './rules'",
        "import { cn } from './cn'",
    ):
        assert line in cart, line
    assert (
        "unrelated" not in cart
        and "other" not in files["src/cart/money.ts"]
        and "Unused" not in files["src/cart/types.ts"]
    )
    assert loose_ends(result) == [] and not result.left


def test_the_same_function_here_is_used_instead():
    here = {"package.json": "{}", "src/lib/cn.ts": CN}
    result = bring(OLD, here)
    assert "import { cn } from '../lib/cn'" in written(result)["src/cart/Cart.tsx"]
    assert (
        "src/cart/cn.ts" not in written(result)
        and result.used_here == {"cn": "src/lib/cn.ts"}
        and loose_ends(result, here.items()) == []
    )


def test_a_different_function_of_the_same_name_is_not_taken_for_it():
    result = bring(OLD, {"package.json": "{}", "src/lib/cn.ts": CN.replace("' '", "'-'")})
    assert "src/cart/cn.ts" in written(result) and result.differs == {"cn": "src/lib/cn.ts"} and not result.used_here


def test_the_way_this_project_imports_it_is_kept():
    here = {
        "package.json": "{}",
        "tsconfig.json": '{"compilerOptions": {"paths": {"@/*": ["./src/*"]}}}',
        "src/lib/cn.ts": CN,
        "src/a.ts": "import { cn } from '@/lib/cn'\nexport const a = () => cn('a')\n",
    }
    assert "import { cn } from '@/lib/cn'" in written(bring(OLD, here))["src/cart/Cart.tsx"]


def test_what_the_agent_replaces_itself_is_left_alone():
    result = bring(OLD, leave=["import { cn } from '~/lib/cn'"])
    assert "import { cn } from '~/lib/cn'" in written(result)["src/cart/Cart.tsx"] and "src/cart/cn.ts" not in written(
        result
    )
