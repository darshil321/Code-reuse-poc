"""python3 -m optional.scip_tsconfig REPO    write tsconfig.scip.json into a repo (delete it afterwards).

It names the source folder of every package of the repo, so SCIP can link across packages without npm install."""

import json
import sqlite3
import sys

from settings import conf

OPTIONS = {
    "target": "es2022",
    "module": "esnext",
    "moduleResolution": "bundler",
    "jsx": "react-jsx",
    "allowJs": False,
    "skipLibCheck": True,
    "noEmit": True,
    "baseUrl": ".",
    "types": [],
    "resolveJsonModule": True,
    "strict": False,
}


def main():
    repo = sys.argv[1]
    root, packages = conf.root(repo), _packages(repo)
    paths = {}
    for name, folder in packages:
        with open(f"{root}/{folder}/package.json") as handle:
            paths.update(_paths(name, folder, json.load(handle)))
    config = {
        "include": [f"{folder}/src" for _, folder in packages],
        "exclude": ["**/*.stories.tsx", "**/node_modules"],
        "compilerOptions": {**OPTIONS, "paths": paths},
    }
    with open(f"{root}/tsconfig.scip.json", "w") as handle:
        json.dump(config, handle)
    print(len(paths))


def _packages(repo):
    query = "select name,root from component where kind='npm' and root!=''"
    return sqlite3.connect(conf.db(repo)).execute(query).fetchall()


def _paths(name, folder, manifest):
    """{what can be imported from a package: [file]}"""
    main_file = str(manifest.get("main", ""))
    entry = main_file if main_file.startswith("src") else "src/index.ts"
    paths = {name: [f"./{folder}/{entry}"]}
    for inside, file in (manifest.get("exports") or {}).items():
        if inside not in (".", "./package.json") and isinstance(file, str):
            paths[name + inside[1:]] = [f"./{folder}/{file.lstrip('./')}"]
    return {f"{name}/*": [f"./{folder}/src/*"], **paths}


if __name__ == "__main__":
    main()
