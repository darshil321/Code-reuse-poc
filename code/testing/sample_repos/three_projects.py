"""Three projects: two that read the address of a visitor, and one that does not."""

IP = """/** The visitor's real address, behind a proxy. */
export function clientIp(request: Request): string {
  return request.headers.get('x-forwarded-for') ?? '';
}
"""


SLUG = "export function makeSlug(title: string) {\n  return title.toLowerCase();\n}\n"
QUESTION = {
    "todo": "log the visitor address",
    "names": ["clientIp", "getClientIp"],
    "phrases": ["real address behind a proxy"],
}


THREE = {"first": {"lib/ip.ts": IP}, "second": {"src/net.ts": IP.replace("??", "||")}, "third": {"slug.ts": SLUG}}


def places(results):
    return [(result["project"], result["symbol"]) for result in results]
