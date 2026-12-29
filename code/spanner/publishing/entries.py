"""Projects of the shared index as a whole: what is there, who may see it, and taking one out."""

from settings import conf


def show(reader):
    for entry in sorted(reader.repos(), key=lambda entry: entry["name"]):
        state = f"{entry['functions']:>9} functions  {entry['commit'][:10]}" if entry["build"] else "not complete yet"
        print(f"{entry['name']:<30} {state}{'  private' if entry['is_private'] else ''}")


def follow_privacy(reader, writer, shared_again=None):
    """Hide what is private on this machine. shared_again: a project that may be shown to people working on others."""
    private = conf.private()
    for entry in reader.repos():
        name, was_private = entry["name"], entry["is_private"]
        is_private = name in private or (was_private and name != shared_again)
        if is_private != was_private:
            writer.write_repo({**entry, "is_private": is_private})


def take_out(reader, writer, name):
    entry = next((entry for entry in reader.repos() if entry["name"] == name), None)
    if entry is None:
        raise conf.UnknownRepo(f"{name} is not in the shared index")
    writer.write_repo({**entry, "build": None})  # nobody finds it from here on, also when this stops halfway
    writer.delete("links", sorted(writer.link_keys(name)))
    writer.delete("functions", sorted((id_,) for id_ in writer.digests(name)))
    writer.forget_repo(name)
    print("taken out of the shared index:", name)
