"""Render one release's user-facing notes. No Git, network, packaging or publishing."""
import argparse
import json
import re
from pathlib import Path


START = "<!-- ship-release:latest -->"
END = "<!-- /ship-release:latest -->"
LEVEL = {"internal": 0, "fix": 1, "feature": 2, "breaking": 3}
SEMVER = r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}"


def compute(base, explicit, changes):
    if not isinstance(changes, list) or not changes:
        raise ValueError("changes must be a non-empty list")
    lines = []
    level = 0
    for c in changes:
        if not isinstance(c, dict) or c.get("kind") not in LEVEL:
            raise ValueError("unknown change kind")
        if c["kind"] == "internal":
            continue
        line = c.get("note")
        if not isinstance(line, str) or not line.strip() or len(line.splitlines()) != 1:
            raise ValueError("each visible change needs one line of release notes")
        if "<!--" in line or "-->" in line:
            raise ValueError("release-control markers are not allowed in notes")
        if line.strip() not in lines:
            lines.append(line.strip())
        level = max(level, LEVEL[c["kind"]])
    if not lines:
        return None, ""
    if explicit is not None:
        if not re.fullmatch(SEMVER, explicit):
            raise ValueError("--target must be stable x.y.z; use the project renderer otherwise")
        target = explicit
    else:
        if not re.fullmatch(SEMVER, base):
            raise ValueError("--current must be the verified stable x.y.z baseline")
        parts = list(map(int, base.split(".")))
        idx = 3 - level
        parts[idx] += 1
        parts[idx + 1:] = [0] * (2 - idx)
        target = ".".join(map(str, parts))
    return target, "## " + target + "\n\n" + "\n".join("- " + s for s in lines)


def near_top(text, block):
    # Preserve the project title and the rest of its content.
    m = re.match(r"\A(#[ \t]+[^\n]*)(?:\n|\Z)", text)
    return ((m[1] + "\n\n") if m else "") + block + "\n\n" + (text[m.end():] if m else text).lstrip("\n")


def latest_block(raw, notes):
    a, b = START.encode(), END.encode()
    if raw.count(a) != 1 or raw.count(b) != 1 or raw.index(a) >= raw.index(b):
        raise ValueError("README needs exactly one ordered latest-release marker pair")
    prefix, tail = raw.split(a)
    old, suffix = tail.split(b)
    newline = b"\r\n" if old.startswith(b"\r\n") else b"\n"
    return prefix + a + newline + notes.encode().replace(b"\n", newline) + newline + b + suffix


def render(text, notes, version, is_readme):
    if is_readme:
        block = START + "\n" + notes + "\n" + END
        if START not in text and END not in text:
            return near_top(text, block)
        if text.count(START) != 1 or text.count(END) != 1 or text.index(END) < text.index(START):
            raise ValueError("ambiguous README latest-release block")
        return text[:text.index(START)] + block + text[text.index(END) + len(END):]
    releases = list(re.finditer(r"(?m)^##[ \t]+(.+?)[ \t]*$", text))
    for i, h in enumerate(releases):
        if re.fullmatch(r"\[?v?" + re.escape(version) + r"\]?(?:$|[ \t]+[-–].*)", h[1]):
            end = releases[i + 1].start() if i + 1 < len(releases) else len(text)
            if text[h.start():end].strip() != notes:
                raise ValueError("changelog already contains different notes for " + version)
            return text
    first = next((h.start() for h in releases if h[1].strip("[] ").lower() != "unreleased"), len(text))
    before, after = text[:first].rstrip("\n"), text[first:].lstrip("\n")
    return (before + "\n\n" if before else "") + notes + ("\n\n" + after if after else "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--current", help="last published stable version, e.g. 1.2.3")
    group.add_argument("--target", help="stable version already selected by the project's own release engine")
    parser.add_argument("--changes", type=Path, required=True, help='UTF-8 JSON array, e.g. [{"kind":"fix","note":"修复更新提示重复弹出"}]; kinds: fix, feature, breaking, internal')
    parser.add_argument("--repo", type=Path, help="source tree containing README.md; --write creates or updates CHANGELOG.md and README.md")
    parser.add_argument("--write", action="store_true", help="apply managed docs (default: preview only)")
    parser.add_argument("--notes-file", type=Path, help="also write exact release body to a new UTF-8 staging file, or reuse identical file")
    a = parser.parse_args()
    try:
        v, notes = compute(a.current, a.target, json.loads(a.changes.read_text(encoding="utf-8-sig")))
        if v is None:
            print('{"release":false}')
            return
        writes = []
        if a.write:
            if not a.repo or not (a.repo / "README.md").is_file():
                raise ValueError("--write requires --repo with an existing README.md")
            for name in ("README.md", "CHANGELOG.md"):
                p = a.repo / name
                if p.is_symlink():
                    raise ValueError("refusing to rewrite symlink: " + str(p))
                raw = p.read_bytes() if p.exists() else b""
                if name == "README.md" and (START.encode() in raw or END.encode() in raw or (a.repo / ".ship-release.json").exists()):
                    updated = latest_block(raw, notes)
                    if updated != raw:
                        writes.append((p, updated))
                    continue
                bom = b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b""
                text = raw.decode("utf-8-sig").replace("\r\n", "\n")
                result = render(text, notes, v, name == "README.md")
                if result != text:
                    if b"\r\n" in raw:
                        result = result.replace("\n", "\r\n")
                    writes.append((p, bom + result.encode("utf-8")))
        if a.notes_file:
            data = (notes + "\n").encode("utf-8")
            if a.notes_file.exists():
                if a.notes_file.read_bytes() != data:
                    raise ValueError("conflicting notes file")
            elif a.repo and a.notes_file.resolve() in [(a.repo / n).resolve() for n in ("README.md", "CHANGELOG.md")]:
                raise ValueError("notes staging file must be separate")
            else:
                writes.append((a.notes_file, data))
        for path, data in writes:
            path.write_bytes(data)
        print(json.dumps({"release": True, "version": v, "notes": notes}, ensure_ascii=True))
    except (ValueError, OSError) as e:
        parser.exit(2, str(e) + "\n")


if __name__ == "__main__":
    main()
