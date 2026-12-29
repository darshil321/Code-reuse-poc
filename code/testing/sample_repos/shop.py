"""The files of a small shop, which most tests index."""

FILES = {
    "package.json": '{"name": "shop"}',
    "src/async/withTimeout.ts": """/** Stops waiting for a promise after a deadline. */
export async function withTimeout<T>(promise: Promise<T>, ms: number): Promise<T> {
  let timer: any;
  const late = new Promise<never>((_, reject) => {
    timer = setTimeout(() => reject(new Error('timed out')), ms);
  });
  return Promise.race([promise, late]).finally(() => clearTimeout(timer));
}
""",
    "src/money/formatPrice.ts": """export function formatPrice(amount: number, currency: string): string {
  const formatter = new Intl.NumberFormat('en', { style: 'currency', currency });
  return formatter.format(amount);
}
""",
    "src/cart/total.ts": """import { formatPrice } from '../money/formatPrice';
import { withTimeout } from '../async/withTimeout';
export async function cartTotal(load: () => Promise<number>) {
  const amount = await withTimeout(load(), 500);
  return formatPrice(amount, 'EUR');
}
""",
    "src/cart/row.ts": """import { formatPrice } from '../money/formatPrice';
export function cartRow(amount: number) {
  return formatPrice(amount, 'EUR');
}
""",
    "tools/slug.py": '''def make_slug(title):
    """Turn a title into a URL part."""
    return "-".join(title.lower().split())
''',
}
