"""find_existing.py as a command."""

TIMEOUT = "src/async/withTimeout.ts#withTimeout"


def test_find_existing_command(run, tmp_path):
    draft = tmp_path / "draft.ts"
    draft.write_text("Promise.race([promise, late])")
    status, output = run(
        "find_existing.py",
        "shop",
        "deadline",
        "--names",
        "withTimeout",
        "--phrases",
        "stop waiting",
        "--draft-file",
        str(draft),
    )
    assert status == 0 and TIMEOUT in output
    assert "Promise.race" in run("find_existing.py", "shop", "--show", TIMEOUT)[1]
    status, output = run("find_existing.py", "nope", "x")
    assert status == 1 and "not indexed" in output and "Traceback" not in output
