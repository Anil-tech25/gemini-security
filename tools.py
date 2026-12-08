"""The three tools the agent can use: list_files, search_code and read_file.

The agent can only see the Python files inside FOLDER.
It cannot read anything outside it (for example ../.env, which holds the API key).
"""
from pathlib import Path

FOLDER = Path("sample_app")  # the folder to review (agent.py can change it)
SKIP = {".git", "venv", ".venv", "__pycache__", "node_modules"}  # folders to ignore

MAX_FILES = 200    # most files list_files returns
MAX_LINES = 80     # most lines read_file returns
MAX_MATCHES = 30   # most lines search_code returns
MAX_CHARS = 6000   # most characters a tool returns


def set_folder(folder):
    """Choose the folder to review. Only agent.py calls this, not Gemini."""
    global FOLDER
    FOLDER = Path(folder).resolve()


def get_lines(path):
    """Return the lines of one file."""
    return (FOLDER / path).read_text(encoding="utf-8", errors="replace").splitlines()


def list_files() -> dict:
    """List the Python files the agent is allowed to read."""
    root = FOLDER.resolve()
    files = []
    for file in sorted(root.rglob("*.py")):
        name = file.relative_to(root)
        if any(part in SKIP for part in name.parts):
            continue  # ignore venv, .git and similar folders
        if not file.resolve().is_relative_to(root):
            continue  # ignore shortcuts that point outside the folder
        files.append(name.as_posix())  # for example "app.py" or "utils/db.py"
    return {"files": files[:MAX_FILES], "truncated": len(files) > MAX_FILES}


def read_file(path: str, start_line: int = 1, end_line: int = 80) -> dict:
    """Read lines from one file, with line numbers.

    Use a file name exactly as list_files shows it, for example "app.py".
    Returns at most 80 lines and 6000 characters per call.
    """
    if path not in list_files()["files"]:
        return {"error": f"Cannot read '{path}'. Use a file name from list_files."}

    lines = get_lines(path)
    if not lines:
        return {"path": path, "content": "", "total_lines": 0, "truncated": False}
    if start_line < 1 or start_line > len(lines) or end_line < start_line:
        return {"error": f"Bad line range. {path} has {len(lines)} lines; use 1 to {len(lines)}."}

    end = min(end_line, start_line + MAX_LINES - 1, len(lines))
    content = "\n".join(f"{n}: {lines[n - 1]}" for n in range(start_line, end + 1))
    return {
        "path": path,
        "content": content[:MAX_CHARS],
        "total_lines": len(lines),
        "truncated": end < min(end_line, len(lines)) or len(content) > MAX_CHARS,
    }


def search_code(query: str) -> dict:
    """Find lines that contain exact text, for example "subprocess" or "execute(".

    The search is case-sensitive. Returns at most 30 matching lines.
    A match is only a lead: use read_file to see the code around it.
    """
    if not query or len(query) > 200:
        return {"error": "Use a search text of 1 to 200 characters."}

    matches = []
    for path in list_files()["files"]:
        for number, line in enumerate(get_lines(path), start=1):
            if query in line:
                match = {"path": path, "line": number, "text": line.strip()[:300]}
                if len(matches) == MAX_MATCHES or len(str(matches + [match])) > MAX_CHARS:
                    return {"matches": matches, "truncated": True}  # too many, stop here
                matches.append(match)
    return {"matches": matches, "truncated": False}