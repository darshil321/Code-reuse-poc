"""C, C++, shell, Terraform and SQL."""

# fmt: off
SYSTEMS = {
    "a.c": ("/* adds */\nchar *add(int a) { return 0; }\nstatic int hidden(void) { return 1; }\nstruct cart *mentioned;\n",
            [("function", "add", None, True, 2, 2, "adds"), ("function", "hidden", None, False, 3, 3, "")]),
    "a.h": ("template <class T> class Cart { int add(int a) { return a; } };\n",
            [("class", "Cart", None, True, 1, 1, ""), ("method", "add", "Cart", True, 1, 1, "")]),
    "a.cpp": ("// first item\nItem& first(Cart& c) { return c.items[0]; }\nconst Item& Cart::last() const { return items.back(); }\n",
              [("function", "first", None, True, 2, 2, "first item"), ("function", "last", None, True, 3, 3, "")]),
    "a.sh": ("#!/bin/bash\n# Deploys one service.\ndeploy_service() {\n  echo hi\n}\n",
             [("function", "deploy_service", None, True, 3, 5, "Deploys one service.")]),
    "a.tf": ('# Uploads.\nresource "aws_s3_bucket" "uploads" {\n  bucket = "x"\n}\nvariable "region" {}\n',
             [("class", "aws_s3_bucket.uploads", None, True, 2, 4, "Uploads.")]),
    "a.sql": ("-- monthly revenue\nCREATE VIEW revenue AS SELECT 1;\n", [("class", "revenue", None, True, 2, 2, "monthly revenue")]),
}
