# Personal examples in Git worktrees

The first checkout in `git worktree list --porcelain` owns the repository-root `.code-few-shot-personal/`. Keep team examples in the selected checkout. Explicit subprojects and non-Git directories retain their own local libraries.

Use Python 3.9+ and Git with `--path-format=absolute`. Run the [helper](../scripts/worktree_library.py) from the loaded `ctm-example-manage` installation, passing the exact checkout. For example, from that skill directory:

```sh
python scripts/worktree_library.py resolve --path "/path/to/checkout"
```

| When | Action in place of `resolve` |
| --- | --- |
| Read, audit, preview or locate existing entries | `resolve` prints the verified primary library even if the link is missing. Empty success means absent. It never changes files. |
| Create or restore a worktree | Run `link` after checkout, before coding. It creates a Windows junction or directory symlink and verifies its target and Git ignore status. No primary library means no action. |
| Initialize personal examples or enable sharing | Run `setup --agents` when project instructions are editable. It prepares the ignored primary directory, links this checkout and appends one rule to its root `AGENTS.md`. Use `setup` alone when that file is out of scope or already has an equivalent rule. |
| Save, edit or delete personal entries | Run `link` first. On first personal write with no library, initialize as above. Write only under the returned primary path after [personal Git checks](personal-git.md), including candidates and approved audit changes. |
| Retire or archive a linked worktree | Run `unlink` there before removal. It removes only the verified link. If cleanup fails and the checkout stays active, run `link` again. |

## Ignore coverage and automatic linking

On initialization or repair, check `git ls-files` and `git check-ignore --no-index` first. Where permitted, add `/.code-few-shot-personal` to the active root `.gitignore` if coverage is missing. A trailing slash misses Unix symlinks. `setup` also places this rule in the common Git `info/exclude` so older branches and uncommitted ignore changes are covered locally. If `link` reports missing coverage, use authorized setup and retry. Respect branch restrictions and project-file scope. Never stage personal files or links.

When asked for automatic setup of future worktrees, run `install-hook` once at the primary checkout after setup, using a stable installed helper. This adds a local shared `post-checkout` hook for initial checkouts only. Preserve existing hooks and `core.hooksPath`. If either is present, report it and suggest integrating `link` into the existing initial-checkout step. For Codex environments that bypass hooks, use `link` from the new checkout in the environment setup. With `--no-checkout`, wait until files are checked out.

## Conflicts

A nonzero exit, missing helper in a linked worktree, or failed path verification means the personal library is unverified. Report the cause, skip personal access and continue independent team work. Preserve existing directories, files and unexpected links. Never copy the library, create a second one in the linked checkout, or remove a checkout with an unresolved collision. Only the verified root is shared. Check each contained path separately.
