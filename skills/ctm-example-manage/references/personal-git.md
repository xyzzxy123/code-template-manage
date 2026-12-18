# Personal Git writes

In Git, run these checks from the Git root with paths relative to it, including any subproject prefix.

1. Run `git ls-files -- <personal-directory>`. If it fails or returns tracked entries, report the problem and defer the personal write.
2. Run `git check-ignore --no-index -- <path>` separately for every planned personal write or deletion, including candidates, index, old and new scenes as applicable. For empty initialization, check the index and a prospective scene path. Every check must exit with 0.
3. If coverage is missing and the task permits editing the root `.gitignore`, add `/.code-few-shot-personal/` or the equivalent anchored rule for the scoped subproject. Repeat the checks. Otherwise report the uncovered paths and defer the personal write.
