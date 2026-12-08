# gemini-security

Testing how well an LLM reviews cybersecurity examples, such as insecure code, Windows security events and known vulnerabilities. For each experiment I wrote down what I expected, ran the prompt, and then checked what Gemini got right, what it missed, and what it claimed without evidence.

## Model

`gemini-3.5-flash-lite` (free tier), called with the `google-genai` Python SDK.

I switched from `gemini-3.8-flash` because it (and `gemini-3.7-flash`) kept returning 503 "high demand" errors. Experiments 1–3 in `results.md` were run with `gemini-3.8-flash`.

## Time limit

`gemini_client.py` limits the total wait for Gemini to 120 seconds, retries included. It turns off the SDK's automatic retries and retries 429/5xx errors itself, giving each attempt only the time that is left. `python test_timeout.py` checks this with a fake Gemini (a 503, then a timeout), so it needs no internet or API key.

## Requirements

- **Python 3.12 or newer** (the pinned `numpy` version in `requirements.txt` needs it). Check with `python --version` (Windows) or `python3 --version` (Linux/macOS).
- A free Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey).

## Setup (Windows)

```
git clone https://github.com/Anil-tech25/gemini-security.git
cd gemini-security
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Create a file named `.env` in the project folder containing your key:

```
GEMINI_API_KEY=your_key_here
```

## Setup (Linux / macOS)

```bash
git clone https://github.com/Anil-tech25/gemini-security.git
cd gemini-security
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

On Ubuntu/Debian, if `venv` is missing, install it first with `sudo apt install python3-venv`.

Create the `.env` file with your key:

```bash
echo "GEMINI_API_KEY=your_key_here" > .env
```

On every system, `.env` is listed in `.gitignore`, so the key is never committed. Activate the virtual environment again (`venv\Scripts\activate` on Windows, `source venv/bin/activate` on Linux/macOS) each time you open a new terminal.

## How to run

Pass a prompt file to the script (use `python3` instead of `python` on Linux/macOS if needed):

```
python main.py prompt1.txt
```

The script reads the prompt from the file, sends it to Gemini, prints the response, and appends the model, prompt and response to `results.md`. Each run makes one API call, so run each prompt only once to save free-tier quota.

To use the web interface instead:

```
streamlit run app.py
```

The app opens at http://localhost:8501. Stop it with `Ctrl+C`.

## Agent with tools (week 5)

`agent.py` is a security review agent built with [Google ADK](https://github.com/google/adk-python). Instead of one Gemini call, Gemini can ask for files with three tools from `tools.py`, and ADK repeats the loop (model → tool → model) until Gemini gives a final report or reaches the limit.

| Tool | Input | Returns |
|---|---|---|
| `list_files()` | nothing | the Python files in the chosen folder (default `sample_app/`), including subfolders |
| `search_code(query)` | exact text, for example `subprocess` | matching lines with file name and line number, and `truncated` |
| `read_file(path, start_line, end_line)` | a file name and line range | the code with line numbers, `total_lines` and `truncated` |

**Limits and safety:**

- The tools can only read the `.py` files that `list_files` shows inside the chosen folder. A request like `../.env` is refused, so the API key stays private.
- `list_files` skips `.git`, `venv`, `.venv`, `__pycache__` and `node_modules`, and returns at most 200 files.
- `read_file` returns at most 80 lines and 6000 characters per call.
- `search_code` is case-sensitive and returns at most 30 matches (6000 characters). No match is not an error; an empty search returns an `error`.
- The agent makes at most 8 Gemini calls (`MAX_LLM_CALLS`).
- The files are only read as text. They are never run.

**Sample app:** `sample_app/` is a small "ping a host" feature. User input goes from `app.py` through `checks.py` to `network.py`, where it is run in a shell. To find the bug, the agent has to follow the input across all three files.

**Run it** (needs the `.env` file with your key):

```
python agent.py
```

This reviews `sample_app/`. To review another folder, put its path after the command:

```
python agent.py C:\path\to\your\project
```

If the folder does not exist or has no Python files, the agent stops before calling Gemini. It prints each tool call and result, then a report with Findings, Files checked and Limitations. The run and my assessment are in [results.md](results.md) (Experiment 4).

**Try the tools directly** (no API key needed):

```
python -c "from tools import list_files, read_file; print(list_files()); print(read_file('app.py'))"
python -c "from tools import search_code; print(search_code('subprocess'))"
```

## Experiments

| # | Prompt file | Topic |
|---|---|---|
| 1 | `prompt1.txt` | Code review of a Python function with SQL injection |
| 2 | `prompt2.txt` | Windows Event ID 4625 (failed logon) |
| 3 | `prompt3.txt` | CVE-2021-44228 (Log4Shell) |
| 4 | `agent.py` | Agent with tools reviewing `sample_app/` (command injection) |

Full prompts, responses, expectations and assessments are in [results.md](results.md).

## Key findings

- **Experiment 1 (claim I checked):** Gemini correctly found the SQL injection and suggested parameterized queries. But it claimed that `with sqlite3.connect(...)` closes the connection. The Python sqlite3 documentation shows the context manager only commits or rolls back the transaction. So Gemini's "fixed" code still leaks the connection it warned about. The correct fix is `contextlib.closing()` or `conn.close()`.
- **Experiment 2:** The overall SOC guidance was good, but it said external RDP attacks appear as Logon Type 10. With Network Level Authentication, failed RDP logons usually appear as Type 3, so a rule based on this answer would miss attacks. It also left out related events such as 4740, 4771 and 4776.
- **Experiment 3:** The main facts (RCE, JNDI lookups, CVSS 10.0) were correct, but the patch history was simplified, and some claims (like "first observed in Minecraft") had no sources.
- **Experiment 4 (agent):** The agent read all three files in `sample_app/` and correctly found the command injection in `network.py`, including that `checks.py` does not block `;`. It cited line 6, but the command string is built on line 5.

## Reflection

Gemini was mostly correct on the main security issues, but it sometimes sounded confident about details that were wrong, like saying `with sqlite3.connect()` closes the connection. I learned that I should always check its claims against official documentation before trusting them. I also ran into real problems, such as 503 "high demand" errors and forgetting to pass a prompt file, which showed me that working with an LLM API needs error handling.
