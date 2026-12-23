# Personal Git writes

For repository-root personal writes, use [the worktree workflow](worktrees.md) first. Run the file checks below at the **primary checkout** with paths relative to it. Check the link itself separately in the active checkout. For an explicitly scoped subproject, use its own Git root and include its relative prefix.

1. Run `git ls-files -- <personal-directory>`. If it fails or returns tracked entries, report the problem and defer the personal write.
2. Run `git check-ignore --no-index -- <path>` separately for every planned personal write or deletion, including candidates, index, old and new scenes as applicable. For empty initialization, check the index and a prospective scene path. Every check must exit with 0.
3. If coverage is missing and the task permits editing that root's `.gitignore`, add `/.code-few-shot-personal` or the equivalent anchored rule for the scoped subproject. Omit the final slash so the rule also covers a symlink. Repeat the checks. Otherwise report the uncovered paths and defer the personal write.
