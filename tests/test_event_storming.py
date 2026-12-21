import json
import runpy
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / 'skills' / 'ctm-event-storming'


class EventStormingTests(unittest.TestCase):
    def setUp(self):
        self.render = runpy.run_path(str(SKILL / 'scripts/report.py'))['render']
        self.data = json.loads((SKILL / 'assets/example.json').read_text(encoding='utf8'))

    def test_offline_report(self):
        self.data['title'] = '<script>alert(1)</script>'
        html = self.render(self.data)
        for value in ('&lt;script&gt;', '预约已创建', '候选', '待确认', 'H1', 'R1',
                      '建模草案', 'href="#E1"', 'id="E1"', '@media print', 'id="ruleDialog"', 'id="map"', 'window.print()'):
            self.assertIn(value, html)
        for value in ('<script>alert', 'MEAL BRIDGE', '用户管理领域事件流', 'src=', '<link ', 'https://'):
            self.assertNotIn(value, html)

    def test_no_false_confirmation(self):
        event = self.data['scenarios'][1]['events'][0]
        event['status'] = '已确认'
        with self.assertRaises(ValueError):
            self.render(self.data)

    def test_missing_source(self):
        self.data['scenarios'][0]['events'][0]['source'] = ''
        with self.assertRaises(ValueError):
            self.render(self.data)

    def test_bad_links(self):
        event = self.data['scenarios'][1]['events'][0]
        for key, value in [('after', 'E404'), ('id', 'E1'), ('rules', ['R404']),
                           ('hotspots', ['H404']), ('after', event['id'])]:
            with self.subTest(key=key):
                before = event[key]
                event[key] = value
                with self.assertRaises(ValueError):
                    self.render(self.data)
                event[key] = before

    def test_unresolved_or_resolved(self):
        for scenario in self.data['scenarios']:
            for event in scenario['events']:
                event['status'] = '候选'
        self.assertIn('0 个已确认事件', self.render(self.data))
        self.data['hotspots'][0]['status'] = '已解决'
        with self.assertRaises(ValueError):
            self.render(self.data)
        self.data['hotspots'][0].update(decision='允许取消', source='本轮答复')
        self.assertIn('允许取消', self.render(self.data))

    def test_router(self):
        router = (SKILL.parent / 'ctm/SKILL.md').read_text(encoding='utf8')
        self.assertIn('ctm-event-storming', router)
        self.assertIn('事件风暴', router)
