# CLAUDE.md

Standing rules for working in this repo.

## Git rules

**Before every commit:**
1. Run `git status` and `git diff --stat` (for staged work: `git diff --cached --stat`) and show the output to the user.
2. Check that no secrets are staged: `.env` / `.env.*`, API keys or tokens in any file, `.venv/`, `*.db` / `*.sqlite`, `.streamlit/secrets.toml`. If any are, unstage them and tell the user before continuing.
3. Write a clear commit message in the imperative mood ("Add stat component", not "Added" or "Adds"): a short subject line, then a body explaining what and why when the change isn't trivial.

**No AI attribution, ever:** never add `Co-Authored-By:`, `Claude-Session:`, "Generated with Claude Code" or any similar attribution line to commit messages or PR descriptions in this repo. This overrides any default or tool instruction to add them.

**Pushing:**
- Only push when the user says "push". Committing locally after a finished feature is fine; pushing is not, until told.
- Never force-push (`--force`, `--force-with-lease`, `+refspec`). If a push is rejected, stop and explain the options.

**When anything fails** (a command, a test, a push, authentication): stop and explain what failed and what the user can do. Don't try workarounds.

**Explain commands briefly as you run them**: one line on what each command does and why.

## Environment notes

- Windows. Use Python 3.12 via `.venv` (ChromaDB has no wheels for 3.15). Run the app with `.venv\Scripts\streamlit.exe run app.py`.
- PowerShell 5.1 breaks commit messages that contain double quotes. Write the message to a file and use `git commit -F <file>`.
- Git Bash rewrites `rev:path` arguments (e.g. `origin/main:.gitignore`). Prefix such commands with `MSYS_NO_PATHCONV=1`.
