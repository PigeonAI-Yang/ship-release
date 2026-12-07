import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from ship import latest_block
from release_notes import compute, START, END

v, notes = compute("0.0.0", None, [{"kind":"feature", "note":"公开首版"}])
assert v == "0.1.0"
assert compute("1.9.9", None, [{"kind":"fix","note":"修复"}])[0] == "1.9.10"
assert compute("1.9.9", None, [{"kind":"internal"}]) == (None, "")
prefix = b"\xef\xbb\xbf# Text\r\n\n  " + START.encode()
suffix = END.encode() + "\n末尾  \r\n".encode()
out = latest_block(prefix + b"\r\nplaceholder\r\n" + suffix, notes)
assert out.startswith(prefix) and out.endswith(suffix)
assert latest_block(out, notes) == out
try:
    latest_block(b"no markers", notes)
except ValueError:
    pass
else:
    raise AssertionError("missing protection for editorial copy")
print("Version selection and byte-preserving README update passed.")
