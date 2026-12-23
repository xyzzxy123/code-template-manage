"""Exercise personal libraries against real Git worktrees, including the Git hook."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'skills/ctm-example-manage/scripts/worktree_library.py'
LIB = '.code-few-shot-personal'


class WorktreeTests(unittest.TestCase):
    def setUp(self):
        scratch = ROOT / '.vibe'
        scratch.mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.owner = self.base / 'project'
        self.next = self.base / 'new worktree'
        self.personal = self.owner / LIB
        self.alias = self.next / LIB
        self.env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1',
                        PYTHONUTF8='1')
        self.git(self.base, 'init', '-q', '-b', 'fixture', str(self.owner))
        self.git(self.owner, '-c', 'user.name=Fixture', '-c', 'user.email=test@example.invalid',
                 'commit', '-qm', 'Initial fixture', '--allow-empty')
        self.checkout(self.next)
        self.personal.mkdir()
        (self.personal / 'index.md').write_text('personal')
        (self.owner / '.gitignore').write_text(f'/{LIB}/\n')

    def git(self, root, *args):
        return subprocess.check_output(['git', *args], cwd=root, env=self.env, text=True)

    def checkout(self, path):
        self.git(self.owner, 'worktree', 'add', '-q', '--detach', str(path))

    def run_tool(self, action, *args, root=None, success=True):
        self.assertTrue(SCRIPT.is_file(), 'Worktree helper is missing from the packaged skill')
        result = subprocess.run([sys.executable, '-B', str(SCRIPT), action, '--path',
                                 str(root or self.next), *args], env=self.env, encoding='utf8',
                                capture_output=True)
        self.assertEqual(result.returncode, 0 if success else 1, result.stderr)
        return result.stdout.strip()

    def test_unlinked_read_uses_owner_without_changes(self):
        self.assertEqual(Path(self.run_tool('resolve')), self.personal)
        self.assertFalse(os.path.lexists(self.alias))
        self.assertEqual(self.git(self.next, 'status', '--porcelain'), '')
        self.assertFalse((self.next / 'AGENTS.md').exists())

    def test_setup_then_link_unlink_and_restore(self):
        self.run_tool('link', success=False)  # No ignore rule on this branch.
        self.assertFalse(os.path.lexists(self.alias))
        self.run_tool('setup', root=self.owner)
        self.assertFalse((self.owner / 'AGENTS.md').exists())
        self.assertEqual(Path(self.run_tool('link')), self.personal)
        self.run_tool('link')
        self.assertTrue(self.alias.samefile(self.personal))
        self.assertEqual(Path(self.run_tool('resolve')), self.personal)
        (self.alias / 'candidates.md').write_text('saved')
        self.assertEqual(self.git(self.next, 'status', '--porcelain'), '')
        self.run_tool('unlink')
        self.run_tool('unlink')
        self.assertFalse(os.path.lexists(self.alias))
        self.assertEqual((self.personal / 'candidates.md').read_text(), 'saved')
        self.run_tool('link')
        self.assertTrue(self.alias.samefile(self.personal))

    def test_initialize_once_from_linked_checkout(self):
        (self.personal / 'index.md').unlink()
        self.personal.rmdir()
        self.assertEqual(self.run_tool('resolve'), '')
        self.assertEqual(self.run_tool('link'), '')
        agents = self.next / 'AGENTS.md'
        agents.write_bytes(b'# Existing\r\n')
        self.run_tool('setup', '--agents')
        self.assertTrue(self.alias.samefile(self.personal))
        self.assertTrue(agents.read_bytes().startswith(b'# Existing\r\n'))
        self.assertIn(LIB, agents.read_text(encoding='utf8'))
        exclude = self.owner / '.git/info/exclude'
        snapshot = (agents.read_bytes(), exclude.read_bytes())
        self.run_tool('setup', '--agents')
        self.assertEqual((agents.read_bytes(), exclude.read_bytes()), snapshot)
        self.assertFalse((self.owner / 'AGENTS.md').exists())
        self.assertEqual(self.git(self.owner, 'check-ignore', '--', LIB + '/index.md').strip(),
                         LIB + '/index.md')

    def test_existing_directory_survives_all_actions(self):
        self.alias.mkdir()
        local = self.alias / 'index.md'
        local.write_text('local')
        for action in ('resolve', 'setup', 'link', 'unlink'):
            self.run_tool(action, success=False)
        self.assertEqual(local.read_text(), 'local')
        self.assertEqual((self.personal / 'index.md').read_text(), 'personal')

    def test_git_override_prevents_exposing_link(self):
        (self.next / '.gitignore').write_text(f'!/{LIB}\n')
        self.run_tool('setup', root=self.owner)
        self.run_tool('link', success=False)
        self.assertFalse(os.path.lexists(self.alias))
        self.assertEqual(Path(self.run_tool('resolve')), self.personal)

    def test_setup_preserves_redirected_instructions(self):
        original = self.base / 'instructions'
        original.write_text('unrelated')
        os.link(original, self.owner / 'AGENTS.md')
        self.run_tool('setup', '--agents', root=self.owner, success=False)
        self.assertEqual(original.read_text(), 'unrelated')

    def test_foreign_checkout_metadata_cannot_select_an_unrelated_library(self):
        stray = self.base / 'unregistered'
        stray.mkdir()
        (stray / '.git').write_bytes((self.next / '.git').read_bytes())
        self.run_tool('resolve', root=stray, success=False)
        self.assertFalse(os.path.lexists(stray / LIB))

    def test_reject_redirected_link_and_owner(self):
        self.run_tool('setup')
        moved = self.base / 'moved'
        self.alias.rename(moved)
        other = self.base / 'other'
        other.mkdir()
        if os.name == 'nt':
            subprocess.run(['powershell.exe', '-NoProfile', '-Command',
                            'New-Item -ItemType Junction -Path $env:ALIAS -Target $env:OTHER | Out-Null'],
                           env=dict(self.env, ALIAS=str(self.alias), OTHER=str(other)), check=True)
        else:
            self.alias.symlink_to(other, target_is_directory=True)
        for action in ('resolve', 'link', 'unlink'):
            self.run_tool(action, success=False)
        self.assertTrue(self.alias.samefile(other))
        self.personal.rename(self.base / 'original')
        self.alias.rename(self.personal)
        self.run_tool('resolve', success=False)

    def test_tracked_private_files_block_setup_on_either_side(self):
        self.git(self.owner, 'add', '-f', LIB)
        self.run_tool('setup', success=False)
        self.git(self.owner, 'restore', '--staged', LIB)
        self.alias.write_text('tracked')
        self.git(self.next, 'add', '-f', LIB)
        self.alias.unlink()
        self.run_tool('setup', success=False)
        self.assertFalse(os.path.lexists(self.alias))

    def test_auto_link_on_git_worktree_add_without_branch_ignore(self):
        self.run_tool('setup', root=self.owner)
        self.run_tool('install-hook', root=self.owner)
        self.run_tool('install-hook', root=self.owner)
        extra = self.base / 'third checkout'
        self.checkout(extra)
        self.assertTrue((extra / LIB).samefile(self.personal))
        self.assertEqual(self.git(extra, 'status', '--porcelain'), '')

    def test_preserve_hook_and_hooks_path(self):
        self.run_tool('setup', root=self.owner)
        hook = self.owner / '.git/hooks/post-checkout'
        hook.parent.mkdir(exist_ok=True)
        hook.write_text('existing')
        self.run_tool('install-hook', root=self.owner, success=False)
        self.assertEqual(hook.read_text(), 'existing')
        hook.unlink()
        self.git(self.owner, 'config', 'core.hooksPath', '.hooks')
        self.run_tool('install-hook', root=self.owner, success=False)
        self.assertFalse(hook.exists())


if __name__ == '__main__':
    unittest.main()
