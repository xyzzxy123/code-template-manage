"""Offline regression tests. Run from a checkout with Python 3.9+ and Pillow."""
import base64
from contextlib import redirect_stderr
import io
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / 'skills'
DOCS = SKILLS / 'ctm-release-docs/scripts'
PLAN = SKILLS / 'ctm-test-plan'
package = runpy.run_path(str(DOCS / 'package.py'))['package']
render = runpy.run_path(str(PLAN / 'scripts/acceptance.py'))['render']


class Workspace(unittest.TestCase):
    def setUp(self):
        scratch = ROOT / '.vibe'
        scratch.mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()


class ReportTests(Workspace):
    def setUp(self):
        super().setUp()
        self.data = json.loads((PLAN / 'assets/cases.json').read_text(encoding='utf8'))
        self.case = self.data['cases'][0]
        self.case.update(status='通过', source='人工记录', time='2026-12-18', actual='成功 <script>')

    def test_manual_history(self):
        self.case['origin'] = 'manual'
        for result in ('通过', '失败'):
            self.case['status'] = result
            with self.assertRaises(ValueError):
                render(self.data, self.root, False)
            html = render(self.data, self.root, False, history=True)
            self.assertIn('仅有人工记录', html)
            self.assertIn('成功 &lt;script&gt;', html)
            self.assertIn('未独立验证', html)
            self.assertIn('DEMO-42', html)

    def test_automated_history_requires_evidence(self):
        with self.assertRaises(ValueError):
            render(self.data, self.root, False, history=True)

    def test_blank_file_is_not_proof(self):
        self.case['evidence'] = ['blank.txt']
        (self.root / 'blank.txt').write_text('  \n', encoding='utf8')
        with self.assertRaises(ValueError):
            render(self.data, self.root, False)

    def test_history_does_not_require_a_plan(self):
        record = dict(id='T-19', name='导出', status='通过', origin='manual',
                      actual='下载成功', source='人工记录')
        data = dict(title='昨日验收', cases=[record])
        html = render(data, self.root, False, history=True)
        self.assertIn('仅有人工记录', html)
        self.assertIn('未记录', html)
        self.assertNotIn('steps', record)
        with self.assertRaises(ValueError):
            render(data, self.root, False)

    def test_embed_evidence(self):
        self.case['evidence'] = ['proof.txt']
        (self.root / 'proof.txt').write_text('count=2 <ok>', encoding='utf8')
        self.assertIn('count=2 &lt;ok&gt;', render(self.data, self.root, False))
        self.assertIn('DEMO-42', render(self.data, self.root, True))
        self.case['evidence'] = ['../outside.txt']
        with self.assertRaises(ValueError):
            render(self.data, self.root, False)


class GuideTests(Workspace):
    def setUp(self):
        super().setUp()
        self.guide = self.root / 'guide.html'
        self.pdf = self.root / 'guide.pdf'
        self.output = self.root / 'release.html'
        self.pdf.write_bytes(b'%PDF-1.4\nfixture\n%%EOF')

    def build(self, body):
        self.guide.write_text('<!doctype html><meta charset="utf-8">' + body + '<!--PDF-->', encoding='utf8')
        package(self.guide, self.pdf, self.output)

    def test_reject_resources(self):
        for body in ('<img src="./x.png">', '<img src="file:///x.jpg">',
                     '<img src="data:image/png;base64,AAAA">',
                     '<img src="data:image/jpeg;base64,!!!">',
                     '<img srcset="x 2x">', '<link rel="stylesheet" href="x.css">',
                     '<script src="x.js"></script>', '<main onclick="go()">',
                     '<style>@import "local.css";</style>', '<style>b{background:url(x)}</style>',
                     '<div style="background:image-set(\'a.png\' 1x)">',
                     '<meta http-equiv="refresh" content="0;url=x">', '<iframe src="x">'):
            with self.subTest(body=body), self.assertRaises(ValueError):
                self.build(body)
        self.assertFalse(self.output.exists())

    def test_round_trip(self):
        from PIL import Image
        for fmt in ('png', 'jpeg'):
            picture = self.root / ('proof.' + fmt)
            Image.new('RGB', (4, 4), 'red').save(picture)
            encoded = base64.b64encode(picture.read_bytes()).decode()
            self.build('<style>@media print {p{color:red}}</style><p>公告</p>'
                       f'<img src="data:image/{fmt};base64,{encoded}">')
            html = self.output.read_text(encoding='utf8')
            pdf = re.search(r'data:application/pdf;base64,([^"]+)', html).group(1)
            self.assertEqual(base64.b64decode(pdf, validate=True), self.pdf.read_bytes())
            self.assertIn(encoded, html)

    def test_preview_rejects_wrong_pdf(self):
        self.build('<p>测试</p>')
        validate = runpy.run_path(str(DOCS / 'package.py'))['validate']
        with self.assertRaises(ValueError):
            validate(self.output.read_text(encoding='utf8'), b'different PDF')

    def test_review_suspect_screenshots_in_preview_and_package(self):
        from PIL import Image
        images = []
        for size, fmt in [((1280, 720), 'png'), ((465, 48), 'png'), ((262, 72), 'jpeg'),
                          ((1152, 258), 'png'), ((1500, 300), 'png')]:
            stream = io.BytesIO()
            Image.new('RGB', size, 'white').save(stream, fmt)
            data = base64.b64encode(stream.getvalue()).decode()
            images.append(f'<img alt="example" src="data:image/{fmt};base64,{data}">')
        warnings = io.StringIO()
        with redirect_stderr(warnings):
            self.build(''.join(images))
        self.assertTrue(self.output.is_file())
        self.assertEqual(self.output.read_text(encoding='utf8').count('<img '), 5)
        preview = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(DOCS / 'preview.py'),
                                  str(self.output), str(self.root / 'check.js'), str(self.pdf)],
                                 capture_output=True, encoding='utf8', check=True)
        for report in (warnings.getvalue(), preview.stderr):
            self.assertEqual(report.count('465×48'), 1)
            self.assertIn('图 2', report)
            self.assertIn('262×72', report)
            self.assertIn('1500×300', report)
            self.assertNotIn('1280×720', report)
            self.assertNotIn('1152×258', report)
            self.assertNotIn('base64', report)


class SkillTests(unittest.TestCase):
    def test_installed_links(self):
        for path in SKILLS.rglob('*.md'):
            text = re.sub(r'```.*?```', '', path.read_text(encoding='utf8'), flags=re.S)
            for link in re.findall(r'\]\(([^)]+)\)', text):
                if '://' not in link:
                    target = (path.parent / link.split('#')[0]).resolve()
                    self.assertTrue(target.is_relative_to(SKILLS) and target.is_file(), link)

    def test_voice_handoff(self):
        video = SKILLS / 'ctm-release-video'
        profile = json.loads((video / 'assets/course-profile.json').read_text(encoding='utf8'))
        self.assertFalse(profile['voice']['confirmed'])
        tts = (video / 'references/doubao-tts.md').read_text(encoding='utf8')
        first = tts.split('```powershell')[1].split('```')[0]
        self.assertIn('--headed', first)
        self.assertNotIn('eval ', first)
        self.assertLess(tts.index('已登录'), tts.index('eval '))


if __name__ == '__main__':
    unittest.main()
