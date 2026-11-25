# Copilot instructions

## Project guidance

- The Python application lives in the repository root. Use `README.md` for the
  project overview and layout, and `docs/development.md` as the source of truth
  for setup and run/test commands. Refer to those documents instead of
  duplicating their content here.
- Keep changes focused and follow existing Python and Flet patterns, along with
  the architecture and Python constraints in `README.md` and `pyproject.toml`.
- Before creating a source or test file, search for the existing owner in
  `docs/architecture.md` and extend it if the responsibility remains cohesive.
  Add a new owner only for a distinct responsibility or a justified module
  split; update the ownership map when runtime ownership changes. CI requires
  every runtime Python module to have exactly one map entry.
- When moving a responsibility, migrate its callers and remove the old
  implementation in the same change. Do not leave parallel implementations or
  entry points unless a documented compatibility wrapper is required.
- Add or update focused tests for behavior changes. Update the canonical
  documentation when setup, project layout, or developer workflows change.
- Prefer behavior-focused tests; use mocks only at external boundaries, not to
  assert implementation details or mock calls alone.
- Treat tests as the executable acceptance criteria: when requirements change,
  update or retire affected tests with an explanation; never weaken tests only
  to make an implementation pass. Run the full test discovery command in
  `docs/development.md`, not just a remembered subset.
- Before finishing, check whether README, developer docs, tests, and the
  changelog are affected. Regenerate the README project tree with
  `python scripts/update_project_tree.py`; CI verifies it is current.
- Record user-visible changes in `CHANGELOG.md`. Keep implementation rationale
  and requirement traceability in the linked issue and pull request rather than
  duplicating it in permanent documentation.
- Log meaningful state transitions, I/O boundaries, and handled failures with
  useful context; do not add a log entry to every function or log sensitive
  URLs and file paths.
- Declare dependencies in `pyproject.toml`; avoid introducing a dependency
  when the existing stack can handle the change. Regenerate and commit
  `uv.lock` when dependencies change.
- When changing Python support or dependencies, keep the CI version matrix and
  setup guidance in `docs/development.md` aligned with `pyproject.toml`.
- Do not add generated caches, build output, or package metadata to source
  control; follow `.gitignore`.
- Preserve unrelated user changes. Do not stage, commit, or push unless asked.
