---
name: logical-commits
description: Use when the user wants all of their uncommitted work (staged, unstaged and untracked) turned into several commits grouped by purpose, e.g. "commit my changes logically", "split this into commits", "make sensible commits for the working tree", "tidy up my uncommitted work into commits", "sort out the working tree". Not for "commit this" when there is one obvious change; that is commit-commands:commit.
---

# Logical commits

Turn a messy working tree into a short series of commits Patrick would have
written by hand: one reason per commit, each one standing alone, in an order
where nothing refers to something that only arrives later.

## The rule

**No `git add` or `git commit` until the user has approved a numbered plan.**
Time pressure ("I'm on a call in 5 min") changes how short the plan is, not
whether you show it. Show it and stop.

| Thought | Reality |
|---|---|
| "They're in a hurry, just do it" | A 6-line plan takes them 10 seconds to approve. Undoing wrong commits takes longer. |
| "The grouping is obvious" | Then the plan is obvious too. Show it. |
| "Something is already staged, they've grouped it" | Staging is a hint. It may mix unrelated changes. |
| "This untracked file is clearly a tool / clearly scratch" | You don't know if it belongs in git. Ask. |

## 1. Survey

Run these even if a git status snapshot is already in context; it can be
stale.

```bash
git status --porcelain=v1 -uall   # -uall lists files inside new dirs
git diff
git diff --cached
git log --oneline -30          # scopes and wording to match
git branch --show-current
```

Read every untracked file in full.

## 2. Group by intent

- One group = one reason (feature, fix, refactor, dependency bump, docs).
  A file may split across groups by hunk; a group may span many files.
- Module + profile + host edits for one feature go together.
- `flake.lock` and `modules/nvim/config/lazy-lock.json` bumps each get their
  own `chore(deps)` commit, unless a feature in this set needs the bump.
- Order: dependencies first.

## 3. Propose, then stop

Show:

```
Branch: main (committing directly to main)
Already staged: <what was staged, and whether the plan keeps it as a group>

1. chore(deps): update flake.lock
   flake.lock
2. feat(git): add sw alias for switch
   modules/git/default.nix (hunk 1: alias)
...
Leaving out: .env (secret)
Questions: is scratch-notes.md meant for git?
```

Flag, never commit: secrets, `.env`, `settings.local.json`. Put every other
uncertain file under **Questions**. End your turn and wait.

## 4. Execute, one group at a time

```bash
git reset -q                         # unstage everything first
```

Whole files: `git add <paths>`. Part of a file: write the hunks to a patch
and apply it to the index. Never `git add -p`, `git add -i` or
`git rebase -i`; they need a person at the keyboard.

```bash
P=${CLAUDE_JOB_DIR:-$(mktemp -d)}/tmp; mkdir -p "$P"
git diff -- <file> > "$P/full.patch"
# keep the file header (n==0) plus hunks 1 and 3
awk '/^@@/{n++} n==0 || n==1 || n==3' "$P/full.patch" > "$P/group.patch"
git apply --cached "$P/group.patch"
```

If two unrelated changes sit in one hunk, re-diff with `-U0` and apply with
`--unidiff-zero`.

Then, **for every group**, before committing:

```bash
git diff --cached --stat             # must match the plan entry exactly
git commit -m "<type>(<scope>): <subject>" -m "<body if needed>" -m "<trailer>"
```

One group per command, never a chained `add && commit && add && commit`.

Messages: Conventional Commits, scope from the area touched as seen in
`git log`, imperative, lower-case, ≤72-char subject, body only when the why
isn't obvious, plus any Co-Authored-By trailer the harness requires.

Never push, `--amend`, force, merge or pass `--no-verify`.

## 5. Verify

```bash
git status --short                   # clean, or exactly the left-out files
git log --oneline -<n>
```

Recommend `make check` once now (not per commit; eval is slow) and report
its result if you run it.
