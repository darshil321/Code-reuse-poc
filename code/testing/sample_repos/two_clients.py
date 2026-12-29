"""Projects of two clients: the stars of a review go from the old one to the new one."""

STARS = """import { z } from 'zod'
import { round } from './numbers'
import { cn } from '~/lib/cn'

const FULL = 5

/** The stars of a review. */
export function starRow(score: number) {
  return cn('oldclient-stars', z.string().parse('★'.repeat(round(score, FULL))))
}

export const unrelated = 1

export function starText(score: number) {
  return `${score} of ${FULL} stars`
}
"""
OLD = {
    "package.json": '{"name": "old", "dependencies": {"zod": "4"}}',
    "app/stars.ts": STARS,
    "app/numbers.ts": "export function round(value: number, most: number) {\n  return Math.min(most, Math.round(value))\n}\n",
    "app/stars.test.ts": "import { expect, test } from 'vitest'\nimport { starRow } from './stars'\n\ntest('stars', () => expect(starRow(1)).toBe('★'))\n",
    "app/lib/cn.ts": "export function cn(...names: string[]) {\n  return names.join(' ')\n}\n",
}
NEW = {
    "package.json": '{"name": "new"}',
    "src/lib/cn.ts": "export function cn(...parts: string[]) {\n  return parts.filter(Boolean).join(' ')\n}\n",
    "src/card.ts": "import { cn } from '@/lib/cn'\nexport function card(open: boolean) {\n  return cn('card', open ? 'open' : '')\n}\n",
}
ASK = {"need": "show a review score as stars", "names": ["starRow", "ratingStars"], "phrases": ["stars of a review"]}
PLACE = "app/stars.ts#starRow"
