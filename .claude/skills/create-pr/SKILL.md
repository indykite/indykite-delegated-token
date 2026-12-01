---
name: create-pr
description: >-
  Open a GitHub pull request for this repo — the gh command, the Conventional Commits title, the commit titles that
  release-please reads, filling the body from the repo PR template, the Jira link format the GitHub-Jira integration parses, and
  which CI jobs run for which change. Use when asked to create, open or update a PR.
argument-hint: "[ENG ticket, or what the PR does]"
---

# Opening a pull request

Two preconditions, do not work around either:

1. **Never push.** The user pushes. If the branch has no upstream yet, say so and stop.
2. Create the PR only when explicitly asked.

Then:

- `gh pr create --base master --head <branch>`. **Draft or ready is the user's call — never guess.** If they have
  not said which they want, ask with `AskUserQuestion` before running the command. CI runs the same on both (see
  below); a draft does not request reviews from the code owners, a ready PR does.
- **Commits** decide the release. Pull requests are rebase-merged, so each commit of the branch lands on `master`
  as it is, and release-please builds the version and the changelog from the commit titles. Read
  `git log origin/master..HEAD` first. When the branch has fixup commits (`fix review`, `wip`), tell the user: they
  land on `master` and in the changelog as they are, and the user squashes them before the merge.
    - A commit goes to the package whose folder it changes (`python/`, `typescript/`), so titles have no scope. A
      commit that changes both folders goes into both changelogs; one that changes neither goes into none.
    - `feat` and `fix` release a new version of the package they touch. `docs`, `refactor`, `test`, `build` and
      `ci` are hidden from the changelog, so they fit a change a user of the package does not see.
    - A breaking change is `feat!:` (or `BREAKING CHANGE:` in the commit body). It bumps the minor version while a
      package is below 1.0.
- **Title** uses the format of a commit title (see `CLAUDE.md`): Conventional Commits, lowercase type, no scope. Match
  the branch's main commit. The title is not part of the history.
- **Body** comes from `.github/PULL_REQUEST_TEMPLATE.md`. Read it, then keep its `# Checklist` (check the items
  that are true, leave the rest unchecked, drop lines that do not apply), keep `## Affected language(s)`, and write
  a `## Description of change`. Drop the HTML comments of the template.
- **Checklist** is ticked only for what was run in this session or is true from the diff. Run the tests of each
  changed language and `pre-commit run --all-files` before ticking them, or leave them unchecked. Drop the line of a
  language the PR does not change. Tick "the change is made in every language it concerns" only when a behavior
  change is in both packages, or the README of the other language says why it cannot be.
- **Affected language(s)** is `python`, `typescript` or `all`. Derive it from the changed paths:
  `python/**` is python, `typescript/**` is typescript, both is `all`. A change only outside the package folders
  (`.github/`, root config) is `all`, since it concerns both packages.
- **Description of change** is 1 to 3 sentences on what the PR solves and why. Never walk through the individual
  code changes or add a verification section; write a longer summary only when asked for one.
- **Jira link** goes in the checklist as a full markdown link, so it is clickable from the PR body —
  `- [x] Jira: [ENG-XXXX](https://indykite.atlassian.net/browse/ENG-XXXX)` — and the box is ticked. The ticket is
  usually the branch name (`ENG-10084`, `ENG-10082-repository-setup`). Keep any `[ENG-XXXX]: ...atlOrigin=...`
  lines the Jira app appended at the bottom of the body. If the work has no ticket, add no Jira line instead of
  inventing an id.

## CI

`ci.yaml` runs on every pull request to `master`, draft or not, and again on each push to the branch.

It runs the workflow of a language only when its files changed. The filters are in `.github/paths-filter.yaml`:
`python/**` and `python.yaml` start the Python workflow, `typescript/**` and `typescript.yaml` the TypeScript one,
and a change to `ci.yaml` or `paths-filter.yaml` starts both. Any other file (`README.md`, `.pre-commit-config.yaml`,
`.claude/`, …) starts neither.

The required checks are the gate jobs `Python` and `TypeScript`. A gate passes when its workflow passed **or was
skipped**, so a green gate on a PR that did not change that language proves nothing about it. Check the
`Python CI` / `TypeScript CI` jobs to see whether the tests really ran.

The language workflows run their own linters, but pre-commit does not run on a pull request: `pre-commit-cache.yaml`
runs only on pushes to `master` and on a schedule. So yamllint, markdownlint, actionlint, shellcheck, gitleaks and
trivy are checked nowhere before the merge. Run `pre-commit run --all-files` locally before ticking it in the
checklist.
