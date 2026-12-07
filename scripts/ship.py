"""Release accepted changes from main. Preview is read-only; --publish enables writes."""
import argparse
import hashlib
import json
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path

from release_notes import START, END, compute, render


def run(*cmd):
    return subprocess.check_output(cmd).decode("utf-8").strip()


def get(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def latest_block(raw, notes):
    a, b = START.encode(), END.encode()
    if raw.count(a) != 1 or raw.count(b) != 1 or raw.index(a) >= raw.index(b):
        raise ValueError("README needs exactly one ordered latest-release marker pair")
    prefix, tail = raw.split(a)
    old, suffix = tail.split(b)
    newline = b"\r\n" if old.startswith(b"\r\n") else b"\n"
    return prefix + a + newline + notes.encode().replace(b"\n", newline) + newline + b + suffix


def bundle(folder, config, version, rev):
    name = config["package"]
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
        raise ValueError("invalid package name")
    archive = folder / f"{name}-{version}.zip"
    paths = sorted(set(config["files"]))
    if not paths:
        raise ValueError("empty package")
    with zipfile.ZipFile(archive, "w") as z:
        for path in paths:
            if not re.fullmatch(r"[\w./-]+", path) or any(p in ("", ".", "..") for p in path.split("/")):
                raise ValueError(f"invalid package path: {path}")
            # Read committed bytes, independent of OS line endings or untracked files.
            data = subprocess.check_output(["git", "show", f"{rev}:{path}"])
            entry = zipfile.ZipInfo(name + "/" + path)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, data)
    checksum = folder / (archive.name + ".sha256")
    checksum.write_bytes((hashlib.sha256(archive.read_bytes()).hexdigest() + "  " + archive.name + "\n").encode())
    return [archive, checksum]


def publish(rev, version, notes, config, repo):
    tag = "v" + version
    if tag not in run("git", "tag", "--list").splitlines():
        run("git", "tag", tag, rev)
    if run("git", "rev-parse", tag + "^{commit}") != rev:
        raise ValueError("existing tag differs from the prepared commit")
    run("git", "push", "origin", f"refs/tags/{tag}")
    releases = json.loads(run("gh", "release", "list", "-R", repo, "--limit", "100", "--json", "tagName,isDraft"))
    exists = next((r for r in releases if r["tagName"] == tag), None)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        artifacts = bundle(folder, config, version, rev)
        note_file = folder / "notes.md"
        note_file.write_bytes((notes + "\n").encode())
        if exists is None:
            run("gh", "release", "create", tag, "-R", repo, "--verify-tag", "--draft", "--title", tag, "--notes-file", str(note_file))
        def view():
            return json.loads(run("gh", "release", "view", tag, "-R", repo, "--json", "body,assets,isDraft,url"))
        info = view()
        if info["body"].strip() != notes:
            raise ValueError("remote release notes differ")
        assets = {asset["name"] for asset in info["assets"]}
        wanted = {f.name for f in artifacts}
        if assets - wanted:
            raise ValueError("unexpected remote assets")
        for f in artifacts:
            if f.name not in assets:
                if not info["isDraft"]:
                    raise ValueError("published release incomplete; refusing mutation")
                run("gh", "release", "upload", tag, str(f), "-R", repo)
        check_dir = folder / "download"
        check_dir.mkdir()
        run("gh", "release", "download", tag, "-R", repo, "--dir", str(check_dir))
        if any((check_dir / f.name).read_bytes() != f.read_bytes() for f in artifacts):
            raise ValueError("downloaded assets differ")
        if info["isDraft"]:
            run("gh", "release", "edit", tag, "-R", repo, "--draft=false", "--latest")
        result = view()
        if result["isDraft"] or {a["name"] for a in result["assets"]} != wanted:
            raise ValueError("public readback failed")
        print(result["url"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true")
    write = parser.parse_args().publish
    config = get(".ship-release.json")
    statefile = Path(".release/state.json")
    state = get(statefile) if statefile.exists() else {}
    previous = state.get("processed", {})
    batch = {}
    changes = []
    for f in sorted(Path(".release/changes").glob("*.json")):
        digest = hashlib.sha256(f.read_bytes()).hexdigest()
        batch[f.name] = digest
        if f.name not in previous:
            values = get(f)
            if not isinstance(values, list):
                raise ValueError(f"expected array: {f}")
            changes.extend(values)
    if any(batch.get(k) != v for k, v in previous.items()):
        raise ValueError("a released change record was removed or rewritten")
    version, notes = compute(state.get("version", config["initial_baseline"]), None, changes) if changes else (None, "")
    if not write:
        print(json.dumps({"new_version": version, "notes": notes}, ensure_ascii=True))
        return
    if run("git", "branch", "--show-current") != "main" or run("git", "status", "--porcelain"):
        raise ValueError("publish from a clean main checkout")
    run("git", "fetch", "origin", "main", "--tags")
    if run("git", "rev-parse", "HEAD") != run("git", "rev-parse", "FETCH_HEAD"):
        raise ValueError("source changed; run on the current main")
    repo = run("gh", "repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner")
    if version:
        if state:
            # A previous interrupted release must finish before assigning its successor.
            oldrev = run("git", "log", "-1", "--format=%H", "--", str(statefile))
            oldconfig = json.loads(run("git", "show", oldrev + ":.ship-release.json"))
            publish(oldrev, state["version"], state["notes"], oldconfig, repo)
        history = json.loads(run("gh", "release", "list", "-R", repo, "--limit", "100", "--json", "tagName,isLatest"))
        latest = next((r["tagName"] for r in history if r["isLatest"]), None)
        baseline = state.get("version", config["initial_baseline"])
        if (latest is not None and latest != "v" + baseline) or (latest is None and (state or history)):
            raise ValueError("public release and project version baseline disagree")
        readme = Path("README.md")
        readme.write_bytes(latest_block(readme.read_bytes(), notes))
        log = Path("CHANGELOG.md")
        log.write_bytes(render(log.read_text(encoding="utf-8") if log.exists() else "# 更新日志\n", notes, version, False).encode())
        statefile.write_bytes((json.dumps({"version": version, "notes": notes, "processed": batch}, ensure_ascii=False, indent=2) + "\n").encode())
        run("git", "add", "--", "README.md", "CHANGELOG.md", statefile.as_posix())
        run("git", "commit", "-m", "release: v" + version)
        run("git", "push", "origin", "HEAD:refs/heads/main")
        rev = run("git", "rev-parse", "HEAD")
    elif state:
        version, notes = state["version"], state["notes"]
        rev = run("git", "log", "-1", "--format=%H", "--", str(statefile))
        config = json.loads(run("git", "show", rev + ":.ship-release.json"))
    else:
        print("No user-visible changes to release.")
        return
    publish(rev, version, notes, config, repo)


if __name__ == "__main__":
    main()
