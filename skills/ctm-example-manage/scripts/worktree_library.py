"""Share one ignored personal example library across a repository's worktrees."""
import argparse
import os
from pathlib import Path
import shlex
import stat
import subprocess
import sys


LIB = ".code-few-shot-personal"
MARKER = "<!-- ctm-personal-worktrees -->"
INSTRUCTIONS = f"""{MARKER}
## CTM 个人规范

- 新建或恢复 Git worktree 后，先按 `ctm-example-manage` 的 worktrees.md 执行 link，再开始编码。清理或归档前先验证并执行 unlink。
- `{LIB}/` 由主工作区共享，保持 Git 忽略。缺少链接时按 `ctm-example-read` 执行只读 resolve。禁止复制、强制提交或覆盖同名目录。
- 团队规范 `.code-few-shot/` 使用当前工作区版本。
"""


def git(root, *args, check=True):
    # A checkout hook may inherit the new worktree's Git paths, even with git -C.
    env = os.environ.copy()
    for key in ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX"):
        env.pop(key, None)
    result = subprocess.run(["git", "-C", str(root), *args], env=env,
                            capture_output=True, encoding="utf-8", errors="replace")
    if check and result.returncode:
        raise ValueError(result.stderr.strip() or f"git {args[0]} failed in {root}")
    return result


def locations(path):
    def directory(root, option):
        value = git(root, "rev-parse", "--path-format=absolute", option).stdout.rstrip("\r\n")
        return Path(value).resolve(strict=True)

    active = directory(path, "--show-toplevel")
    listing = git(active, "worktree", "list", "--porcelain", "-z").stdout
    records = [record.split("\0") for record in listing.split("\0\0") if record]
    if not records or "bare" in records[0]:
        raise ValueError("A non-bare primary checkout is required.")
    roots = [Path(fields[0][len("worktree "):]) for fields in records]
    owner = roots[0].resolve(strict=True)
    common = directory(active, "--git-common-dir")
    if (active not in roots or directory(owner, "--git-common-dir") != common
            or directory(owner, "--show-toplevel") != owner):
        raise ValueError("Cannot verify both worktrees belong to this repository.")
    return active, owner, common


def is_link(path):
    return bool(path.is_symlink() or
                getattr(path.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def verify_untracked(root):
    if git(root, "ls-files", "--", LIB).stdout:
        raise ValueError(f"Git tracks {root / LIB} or files under it.")


def verify_ignored(root, relative=LIB):
    if git(root, "check-ignore", "--no-index", "--", relative, check=False).returncode:
        raise ValueError(f"Missing Git ignore coverage for {root / relative}.")


def append_once(path, marker, block):
    if path.parent.resolve() != path.parent or (os.path.lexists(path) and
            (is_link(path) or not path.is_file() or path.stat().st_nlink > 1)):
        raise ValueError(f"Refusing to edit redirected or non-regular file {path}.")
    path.parent.mkdir(exist_ok=True)
    data = path.read_bytes() if path.exists() else b""
    if marker.encode() in data.splitlines():
        return
    newline = b"\r\n" if b"\r\n" in data else b"\n"
    with path.open("ab") as stream:
        if data and not data.endswith(b"\n"):
            stream.write(newline)
        stream.write(block.encode("utf-8").replace(b"\n", newline))


def create_link(alias, target):
    if os.name != "nt":
        alias.symlink_to(target, target_is_directory=True)
        return
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
         "$ErrorActionPreference = 'Stop'; "
         "New-Item -ItemType Junction -Path $env:CTM_ALIAS -Target $env:CTM_TARGET | Out-Null"],
        env=dict(os.environ, CTM_ALIAS=str(alias), CTM_TARGET=str(target)), check=True)


def remove_link(alias, target):
    if not is_link(alias) or alias.resolve(strict=True) != target:
        raise ValueError(f"Refusing to remove {alias}.")
    if os.name == "nt":
        alias.rmdir()
    else:
        alias.unlink()


def install_hook(common, owner):
    verify_ignored(owner)
    if git(owner, "config", "--get", "core.hooksPath", check=False).returncode != 1:
        raise ValueError("Preserve core.hooksPath. Integrate link into the configured hook.")
    command = shlex.join([Path(sys.executable).as_posix(), Path(__file__).resolve().as_posix(), "link"])
    contents = (
        '#!/bin/sh\n'
        '[ "$3" = 1 ] || exit 0\n'
        'case "$1" in ""|*[!0]*) exit 0 ;; esac\n'
        f"{command} || echo 'CTM personal worktree link failed.' >&2\n"
    ).encode("utf-8")
    hook = common / "hooks/post-checkout"
    if hook.parent.resolve() != hook.parent:
        raise ValueError(f"Redirected hooks directory at {hook.parent}.")
    hook.parent.mkdir(exist_ok=True)
    try:
        with hook.open("xb") as stream:
            stream.write(contents)
    except FileExistsError:
        if is_link(hook) or not hook.is_file() or hook.read_bytes() != contents:
            raise ValueError(f"Existing hook preserved at {hook}.")
        return
    if os.name != "nt":
        hook.chmod(hook.stat().st_mode | stat.S_IXUSR)
    return


def library(action, path, agents=False):
    active, owner, common = locations(path)
    target, alias = owner / LIB, active / LIB
    linked = active != owner
    if os.path.lexists(target) and (is_link(target) or not target.is_dir()):
        raise ValueError(f"Expected a real directory at {target}.")
    present = linked and os.path.lexists(alias)
    if present and (not is_link(alias) or alias.resolve(strict=True) != target):
        raise ValueError(f"Existing entry preserved at {alias}. Resolve the conflict first.")
    if action == "unlink" and not present:
        return
    if action in ("resolve", "link") and not target.exists():
        return
    for root in {owner, active}:
        verify_untracked(root)
    if action == "unlink":
        remove_link(alias, target)
        return
    if action == "resolve":
        # Missing aliases are normal when Git hooks didn't run. Never create one on read.
        return target
    if action == "install-hook":
        if linked or not target.exists():
            raise ValueError("Enable the hook from the initialized primary checkout.")
        install_hook(common, owner)
        return common / "hooks/post-checkout"
    if action == "setup":
        # A branch may predate .gitignore. The common exclude covers it and symlink entries.
        append_once(common / "info/exclude", "/" + LIB, "/" + LIB + "\n")
        verify_ignored(owner, LIB + "/")
        target.mkdir(exist_ok=True)
    verify_ignored(owner)
    if linked:
        if not present:
            verify_ignored(active, LIB + "/" if os.name == "nt" else LIB)
            create_link(alias, target)
        if not is_link(alias) or alias.resolve(strict=True) != target:
            raise ValueError(f"Unexpected target at {alias}.")
        try:
            verify_ignored(active)
        except ValueError:
            if not present:
                remove_link(alias, target)
            raise
    if agents:
        append_once(active / "AGENTS.md", MARKER, "\n" + INSTRUCTIONS)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("resolve", "link", "unlink", "setup", "install-hook"))
    parser.add_argument("--path", type=Path, default=Path.cwd(), help="Path in the selected checkout")
    parser.add_argument("--agents", action="store_true", help="Also append the project's AGENTS.md rule")
    args = parser.parse_args()
    if args.agents and args.action != "setup":
        parser.error("--agents requires setup")
    try:
        result = library(args.action, args.path, args.agents)
        if result:
            print(result)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"CTM worktree: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
