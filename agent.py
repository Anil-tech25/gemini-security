"""Security review agent built with Google ADK.

Run with:  python agent.py                  reviews sample_app/
      or:  python agent.py C:/path/to/folder  reviews that folder

Gemini uses list_files, search_code and read_file to look through the folder,
then writes a short security report.
"""
import asyncio
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from google.adk.agents import Agent, RunConfig
from google.adk.runners import InMemoryRunner

from tools import list_files, read_file, search_code, set_folder

load_dotenv()  # reads GEMINI_API_KEY from .env
os.environ.setdefault("GOOGLE_API_KEY", os.environ.get("GEMINI_API_KEY", ""))  # ADK looks for this name

MODEL = "gemini-3.5-flash-lite"  # free-tier model
MAX_LLM_CALLS = 8  # the most times we call Gemini, so the loop can't run forever

INSTRUCTION = """You review Python code for security problems.
Use list_files to see the files, search_code to find risky code
(for example "subprocess" or "execute("), then read_file to read the code around it.
When code calls a function from another file, read that file too before you decide.
Only report problems you can see in the code. For each one, give the file name,
line number, the evidence and a fix.
End with three short parts: Findings, Files checked, and Limitations."""

agent = Agent(
    name="security_reviewer",
    model=MODEL,
    instruction=INSTRUCTION,
    tools=[list_files, search_code, read_file],
)


async def main(folder):
    async with InMemoryRunner(agent=agent) as runner:
        await runner.run_debug(
            f"Review the Python files in the folder '{folder}' for security problems. "
            "Start with list_files.",
            verbose=True,  # prints each tool request and result
            run_config=RunConfig(max_llm_calls=MAX_LLM_CALLS),
        )


if __name__ == "__main__":
    # Use the folder typed after the command, or sample_app if none was typed
    if len(sys.argv) > 1:
        folder = sys.argv[1]
    else:
        folder = "sample_app"

    if not Path(folder).is_dir():
        print(f"Folder not found: {folder}")
        sys.exit(1)
    set_folder(folder)
    if not list_files()["files"]:
        print(f"No Python files found in: {folder}")
        sys.exit(1)
    asyncio.run(main(folder))