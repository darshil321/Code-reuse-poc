"""Code under vendor/ that is in truth the own one."""

import sqlite3

from testing.indexing import index_repo
from testing.repos import make_repo


def test_in_house_vendor_code_is_indexed_and_the_rest_is_not(own_home, tmp_path):
    function = "package {0}\n\n// {1} reads a list.\nfunc {1}(s string) string {{\n\treturn s\n}}\n"
    index_repo(
        make_repo(
            tmp_path / "repo",
            {
                "go.mod": "module k8s.io/kubernetes\n",
                "vendor/k8s.io/utils/cpuset/cpuset.go": function.format("cpuset", "Parse"),
                "vendor/github.com/other/lib/lib.go": function.format("lib", "Foreign"),
                "pkg/a/a.go": 'package a\n\nimport "k8s.io/utils/cpuset"\n\nfunc Use() string {\n\treturn cpuset.Parse("1")\n}\n',
            },
        ),
        "kube",
    )
    rows = dict(sqlite3.connect(own_home / "dbs/kube.db").execute("select name,users from symbol"))
    assert rows == {"Parse": 1, "Use": 0}
