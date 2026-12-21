"""Render a self-contained EventStorming report using Python 3.9+."""
import argparse
from html import escape
import json
from pathlib import Path
import re


def need(row, *fields):
    for field in fields:
        if not isinstance(row.get(field), str) or not row[field].strip():
            raise ValueError(f"{row.get('id', '报告')} 缺少 {field}")


def validate(data):
    need(data, 'title', 'scope')
    if not data.get('scenarios'):
        raise ValueError('需要至少一个可推演的场景')
    index = {}

    def register(row, prefix, states):
        need(row, 'id', 'status')
        key = row['id']
        if not re.fullmatch(prefix + r'[0-9]+', key) or key in index:
            raise ValueError(f'重复或无效编号 {key}')
        if row['status'] not in states:
            raise ValueError(f'{key} 状态无效')
        index[key] = row

    states = ('已确认', '候选')
    for row in data['rules']:
        register(row, 'R', states)
        need(row, 'text', 'source')
    for row in data['hotspots']:
        register(row, 'H', ('待确认', '暂缓', '已解决'))
        need(row, 'question')
        if row['status'] == '已解决':
            need(row, 'source', 'decision')
        if not isinstance(row.get('options', []), list):
            raise ValueError('options 必须是数组')
    for scene in data['scenarios']:
        need(scene, 'name', 'given')
        if not scene.get('events'):
            raise ValueError(f"{scene['name']} 没有事件")
        for event in scene['events']:
            need(event, 'event', 'source', 'check')
            if event.get('trigger'):
                need(event, 'trigger')
                if event.get('command') or event.get('actor'):
                    raise ValueError('外部或时间触发与主动命令二选一')
            else:
                need(event, 'actor', 'command')
            for field, prefix in [('after', 'E'), ('rules', 'R'), ('hotspots', 'H')]:
                keys = [event[field]] if field == 'after' and field in event else event.get(field, [])
                if not isinstance(keys, list):
                    raise ValueError(f'{field} 引用必须是编号列表')
                for key in keys:
                    if not isinstance(key, str) or not key.startswith(prefix) or key not in index:
                        raise ValueError(f"{event.get('id')} 引用了不存在或尚未出现的 {key}")
                    needed = '已解决' if prefix == 'H' else '已确认'
                    if event.get('status') == '已确认' and index[key]['status'] != needed:
                        raise ValueError(f"已确认事件依赖待核实的 {key}，请拆分已知事实和候选分支")
            register(event, 'E', states)
    return index


def render(data):
    index = validate(data)
    events = [v for k, v in index.items() if k.startswith('E')]
    confirmed = sum(e['status'] == '已确认' for e in events)
    pending = sum(h['status'] != '已解决' for h in data['hotspots'])
    draft = pending or any(v['status'] == '候选' for v in index.values())
    label = '阶段报告 · 尚有候选或未决项' if draft else '结果报告 · 当前范围已确认'
    h = escape
    title = h(data['title'])
    scenes = data['scenarios']
    nav, catalog, details, records, rules, terms = [], [], [], [], [], []
    children = {}
    for e in events:
        children.setdefault(e.get('after'), []).append(e['id'])

    def card(e, compact=False):
        key = e['id']
        tag = 'a' if compact else 'div'
        target = f'href="#{key}"' if compact else f'id="{key}"'
        style = ' candidate' if e['status'] == '候选' else ''
        action = h(e.get('command') or e.get('trigger'))
        kind, color = ('命令', 'command') if e.get('command') else ('触发', 'time')
        actor = f'<div class="who"><b>{h(e["actor"])}</b></div>' if e.get('actor') else ''
        info = '' if compact else f'<p>验证　{h(e["check"])}</p><p>依据　{h(e["source"])}</p>'
        return (f'<{tag} class="unit{style}" {target}>'
                f'<div class="context">{h(e.get("boundary") or "边界待定")}</div>'
                f'<small>{key} · {e["status"]}</small>'
                f'<div class="holder">实体／聚合　<b>{h(e.get("aggregate") or "待定")}</b></div>'
                f'<div class="pair"><div class="note {color}"><span>{kind}</span>'
                f'<strong>{action}</strong></div><i>→</i><div class="note event">'
                f'<span>领域事件</span><strong>{h(e["event"])}</strong></div></div>'
                f'{actor}{info}</{tag}>')

    branches = {}
    for e in reversed(events):
        key = e['id']
        tail = ''.join(branches.pop(k) for k in children.get(key, []))
        if tail:
            tail = f'<div class="children">{tail}</div>'
        branches[key] = f'<div class="branch">{card(e, True)}{tail}</div>'
    trees = ''.join(f'<div class="tree">{branches[k]}</div>' for k in children[None])

    def link(key):
        return f'<a href="#{key}">{key} {h(index[key]["event"])}</a>'

    for n, scene in enumerate(scenes, 1):
        name, given = h(scene['name']), h(scene['given'])
        nav.append(f'<a href="#flow{n}">{name}</a>')
        catalog.append(f'<a href="#flow{n}"><span>↗</span><b>{name}</b><p>{given}</p></a>')
        details.append(f'<section class="page detail" id="flow{n}"><div class="sectionhead">'
                       f'<div><div class="kicker">业务场景 / {n:02}</div><h2>{name}</h2>'
                       f'<p>{given}</p></div><span class="count">{len(scene["events"])} 个事件</span></div>')
        for e in scene['events']:
            refs = ''.join(f'<button class="q" data-rule="{k}">{k}</button>'
                           for k in e.get('rules', []) + e.get('hotspots', []))
            before = '前置事件　' + link(e['after']) if e.get('after') else '场景起点'
            after = '　'.join(map(link, children.get(e['id'], [])))
            details.append(f'<article class="track"><header><h3>{before}</h3>'
                           f'<div class="refs">{refs}</div></header><div class="trackscroll">'
                           f'<div class="rail">{card(e)}</div></div>')
            if after:
                details.append(f'<div class="boardfoot">后续事件　{after}</div>')
            details.append('</article>')
        details.append('</section>')

    for field in ('rules', 'hotspots'):
        for row in data[field]:
            key = row['id']
            body = row['status'] + '　' + h(row.get('question') or row['text'])
            if row.get('options'):
                body += '<br>选项　' + ' ／ '.join(map(h, row['options']))
            for attr, caption in [('decision', '决定'), ('source', '依据')]:
                if row.get(attr):
                    body += '<br>' + caption + '　' + h(row[attr])
            links = '　'.join(link(e['id']) for e in events if key in e.get(field, []))
            records.append(f'<div class="indexrow"><b>{key}</b>　{body}<br>{links}</div>')
            rules.append(f'<div class="rule" data-id="{key}"><b>{key}</b><p>{body}</p></div>')
    for word, meaning in data.get('terms', {}).items():
        terms.append(f'<div><h4>{h(word)}</h4><p>{h(meaning)}</p></div>')
    if data.get('excluded'):
        terms.append(f'<div><h4>范围外</h4><p>{h(data["excluded"])}</p></div>')
    stats = (f'{len(scenes)} 个场景　{confirmed} 个已确认事件　'
             f'{len(events)-confirmed} 个候选事件　{pending} 个未决热点')
    values = dict(heading="建模草案" if draft else "建模结果", title=title, label=label,
                  scope=h(data['scope']), stats=stats, trees=trees,
                  nav=''.join(nav), catalog=''.join(catalog), terms=''.join(terms),
                  records=''.join(records) or '暂无规则或热点', rules=''.join(rules),
                  details=''.join(details))
    template = (Path(__file__).resolve().parents[1] / 'assets/template.html').read_text('utf8')
    return re.sub(r'[{][{]([a-z]+)[}][}]', lambda m: values[m[1]], template)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.output.suffix.lower() != '.html' or args.model.resolve() == args.output.resolve():
        parser.error('请使用独立的 .html 输出路径')
    page = render(json.loads(args.model.read_text(encoding='utf-8-sig')))
    args.output.write_text(page, encoding='utf-8')
