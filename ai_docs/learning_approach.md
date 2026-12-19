# Learning Approach

How this `ai_docs/` knowledge base is maintained. The docs are AI-oriented: short, dense, precise and cross-linked. The code in `src/`, `tests/`, the scripts and `pyproject.toml` is the source of truth. When a doc and the code disagree, fix the doc.

## How this knowledge base grows

- The user teaches concepts **incrementally**, giving source file locations and examples.
- I create one `.md` file per concept or feature in `ai_docs/`.
- I link each new doc in [index.md](index.md) (Documented Concepts section, and the "Where to look" table if it answers a common question).
- I move the item from Pending to Documented in [todo.md](todo.md).
- I add any new domain or CV term to [glossary.md](glossary.md).

## Session startup (mandatory)

When a new session starts and someone asks about the code:

1. Read [index.md](index.md) first to orient.
2. Check [todo.md](todo.md) to know what's already documented and what isn't.
3. Read [glossary.md](glossary.md) if terminology is unclear.
4. Read the relevant concept doc, if it exists, before exploring source.
5. Check [known_gaps.md](known_gaps.md) before "fixing" something that looks wrong. Several oddities (the directed angle in `clean_lines`, the vertical-line position thresholds, `+ t`) are deliberate.

## Running things

- `./build.sh` from the repo root runs every check (Ruff lint + format check, strict mypy, pytest). It needs only Python 3.11+, not the dataset. `--skip-tests` skips pytest. To run only the tests, use `.venv/bin/python -m pytest` once `.venv` exists. The system `python3` usually lacks the deps.
- `./run.sh` runs the app. It needs the dataset extracted to `Input/Complete_Dataset/` (from the ~100 MB `Input/Complete_Dataset.zip`), takes a while, and overwrites `Output/`. Run it only when asked.
- If the environment doesn't allow running something (no shell, no dataset), ask the user to run it and paste the results.
- See [dev_environment.md](dev_environment.md) for what each script does.

## Teaching protocol

When the user teaches a concept:

1. Ask clarifying questions if the intent is unclear.
2. Verify claims against the code before writing them down. Record the exact names, values and file paths.
3. Create `ai_docs/<concept>.md` (short, dense, AI-readable) in the format below.
4. Add an entry to `index.md` → Documented Concepts.
5. Move the item in `todo.md` from Pending to Documented.
6. Add new terms to `glossary.md`.

## Doc file format

```
# <Concept Name>

## What it is
One sentence.

## Key files / paths
- `path/to/file` — role

## How it works
Bullet points. No prose padding.

## Gotchas / conventions
- Anything non-obvious
```

## Conventions

- **Links:** use relative Markdown links (`[known_gaps.md](known_gaps.md)`, `../Documentation/Images/X.png`) so they resolve on GitHub and in editors. Some older docs use the wiki-style `[[known_gaps]]`, which means `ai_docs/known_gaps.md` but does not render as a link.
- **Names:** cite code by module and function (`hough_lines.clean_lines`) and constants by name *and* value (`RESIZE_WIDTH = 1080`), so a renamed or retuned constant is easy to grep for in the docs.
- **Python code blocks:** Ruff's formatter also checks `*.md` files, so a ```` ```python ```` block must be Ruff-formatted or `./build.sh` fails. Use unlabeled fences for pseudo-code.
- **Dates:** when recording something that can drift (tool versions, a measured result), note the date it was verified.
