"""Repository scanner to ensure no secrets or real connection strings are committed."""

import os
import re

PATTERNS = [
    ("Google API Key (AIza)", re.compile(r"AIza[0-9A-Za-z-_]{35}")),
    ("PostgreSQL URI with password", re.compile(r"postgres(?:ql)?://[^:\s]+:[^@\s]+@[^\s\"\']+")),
    ("Google Gemini Key (AQ.)", re.compile(r"AQ\.[0-9A-Za-z-_]{40,}")),
]

IGNORED_DIRS = {"node_modules", ".venv", ".git", "dist", "__pycache__", ".pytest_cache"}
IGNORED_FILES = {".env", "backend/.env", "cvscreener.db", "backend/cvscreener.db"}

DUMMY_SUBSTRINGS = [
    "ep-xyz",
    "ep-cool-sample",
    "username:password",
    "AIzaSyB3...",
    "user:pass@",
    "fake_user:fake_pass",
    "your-gemini-api-key-here",
    "placeholder",
    "<user>",
    "<password>",
    "<endpoint>",
]


def scan_repo():
    findings = []
    root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

    for root, dirs, files in os.walk(root_dir):
        dirs[:] = [d for d in dirs if d not in IGNORED_DIRS]
        for file in files:
            rel_file = os.path.relpath(os.path.join(root, file), root_dir).replace("\\", "/")
            if rel_file in IGNORED_FILES or file.endswith(".pyc") or file.endswith(".db"):
                continue

            filepath = os.path.join(root, file)
            try:
                with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                    for line_num, line in enumerate(f, 1):
                        for label, pat in PATTERNS:
                            m = pat.search(line)
                            if m:
                                val = m.group(0)
                                if any(dummy in val for dummy in DUMMY_SUBSTRINGS):
                                    continue
                                findings.append({
                                    "file": rel_file,
                                    "line": line_num,
                                    "type": label,
                                    "preview": val[:6] + "..." + val[-4:]
                                })
            except Exception:
                pass

    print(f"Total sensitive secret findings in commit candidate files: {len(findings)}")
    for f in findings:
        print(f" [!] {f['file']}:{f['line']} ({f['type']}): {f['preview']}")
    return len(findings)


if __name__ == "__main__":
    scan_repo()
