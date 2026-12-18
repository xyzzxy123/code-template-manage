"""Render a handoff checklist or an offline evidence report. Python 3.9+."""
import argparse
import base64
from html import escape as h
import json
from pathlib import Path

STATES = {"通过":"#137458","失败":"#b73434","阻塞":"#a25a12","跳过":"#536687","未测":"#666e7b"}

def required(obj, keys):
    for key in keys.split():
        if not isinstance(obj.get(key), str) or not obj[key].strip():
            raise ValueError(f"缺少 {key} / {obj.get('id','报告')}")

def evidence(root, name):
    path = (root / name).resolve()
    if Path(name).is_absolute() or not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"证据须为本次目录内的相对路径，检查 {name}")
    ext = path.suffix.lower()
    if ext in (".txt",".log",".json",".md"):
        text = path.read_text(encoding="utf-8-sig")
        if not text.strip():
            raise ValueError(f"空白证据 {name}")
        body = "<pre>"+h(text)+"</pre>"
    elif ext in (".png",".jpg",".jpeg"):
        data = path.read_bytes()
        mime = "png" if ext == ".png" else "jpeg"
        if not data.startswith(b"\x89PNG\r\n\x1a\n" if mime=="png" else b"\xff\xd8"):
            raise ValueError(f"无效截图 {name}")
        body = f'<img alt="{h(name)}" src="data:image/{mime};base64,{base64.b64encode(data).decode()}">'
    else:
        raise ValueError(f"请使用 PNG/JPEG 或 TXT/LOG/JSON/MD 证据 {name}")
    return f"<details><summary>{h(name)}</summary>{body}</details>"

def history_defaults(record, fields):
    # Preserve supplied observations and keep missing metadata explicit.
    result = record.copy()
    for key in fields.split():
        if not str(result.get(key) or "").strip():
            result[key] = "未记录"
    return result


def render(data, root, plan, *, history=False):
    if history:
        if plan:
            raise ValueError("历史汇总不生成测试方案")
        data = history_defaults(data, "environment scope stop restore recovery")
    required(data,"title environment scope stop restore")
    cases = data["cases"]
    if not isinstance(cases,list) or not cases:
        raise ValueError("至少提供一条用例")
    seen = set()
    counts = dict.fromkeys(STATES,0)
    unverified = 0
    result = []
    for c in cases:
        if history:
            c = history_defaults(c, "actor expect capture time")
            if not c.get("steps"):
                c["steps"] = ["未记录"]
        required(c,"id name actor expect capture")
        steps = c["steps"]
        if c["id"] in seen or not isinstance(steps,list) or not steps or not all(isinstance(x,str) and x.strip() for x in steps):
            raise ValueError("编号重复或步骤为空 "+c["id"])
        seen.add(c["id"])
        label = str(c.get("ticket") or "工单待确认")+" · "+c["id"]+" · "+c["name"]
        if plan:
            result.extend(["## "+label,c["actor"],*["- [ ] "+x for x in steps],"预期　"+c["expect"],
                           "取证　"+c["capture"],"记录　执行人 ____ 时间 ____ 实际 ____ 状态 ____ 证据 ____\n"])
            continue
        state = c["status"]
        if state not in STATES:
            raise ValueError("未知状态 "+label)
        counts[state]+=1
        if state!="未测":
            required(c,"actual time source")
        files=c.get("evidence",[])
        if not isinstance(files, list):
            raise ValueError("需要 evidence 文件列表 "+label)
        proof = "".join(evidence(root, x) for x in files)
        if state in ("通过", "失败") and not files:
            if not history or c.get("origin") != "manual":
                raise ValueError("需要 evidence 文件列表 "+label)
            unverified += 1
            proof = '<p><strong>仅有人工记录，未独立验证，无附件</strong></p>'
        actions="".join("<li>"+h(s)+"</li>" for s in steps)
        result.append(f"""<article><strong style="color:{STATES[state]}">{state}</strong>
<h2>{h(label)}</h2><small>{h(c['actor'])}　{h(c.get('time',''))}　{h(c.get('source',''))}</small>
<p><b>目标</b>　{h(c["name"])}</p><b>过程（计划步骤）</b><ol>{actions}</ol><p><b>预期</b>　{h(c['expect'])}</p><p><b>实际过程与结果</b>　{h(c.get('actual') or '尚未执行')}</p>{proof}</article>""")
    if plan:
        return "\n".join(["# "+data["title"]+" · 人工测试清单",data["environment"],data["scope"],"停止条件　"+data["stop"],"",*result,"- [ ] "+data["restore"]])
    required(data,"recovery")
    summary="".join(f'<span style="color:{color}">{state} <b>{counts[state]}</b></span>' for state,color in STATES.items())
    if history:
        summary += f"<b>历史记录汇总，未重新执行。其中仅有人工记录、未独立验证 {unverified} 项</b>"
    title=h(data["title"])
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<title>{title}</title><style>
body{{font:16px/1.7 system-ui;background:#f2f5f7;color:#173444;margin:0;overflow-wrap:anywhere}}
main{{max-width:980px;margin:auto;padding:3vw}}article,header,section{{background:white;border-radius:14px;padding:22px;margin:14px 0}}
header{{background:#133747;color:white}}small{{opacity:.82}}strong{{float:right}}h2{{margin:0;font-size:20px}}
section{{display:flex;gap:22px;flex-wrap:wrap}}span b{{font-size:24px}}summary{{cursor:pointer;color:#00685e}}img{{max-width:100%}}
pre,p{{white-space:pre-wrap}}pre{{background:#f1f6f6;padding:15px}}@media print{{article{{break-inside:avoid}}}}
</style><main><header><small>验收记录　/　{h(data['environment'])}</small><h1>{title}</h1>{h(data['scope'])}</header>
<section>共 {len(cases)} 项　{summary}</section><article><h2>恢复与风险</h2><p>{h(data['recovery'])}</p>
停止条件　{h(data['stop'])}</article>{''.join(result)}</main></html>"""

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=["plan","report","report-only"])
    parser.add_argument("input",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    if args.input.resolve()==args.output.resolve() or args.output.suffix.lower()!=(".md" if args.mode=="plan" else ".html"):
        parser.error("请指定独立的 .md 或 .html 输出文件")
    data=json.loads(args.input.read_text(encoding="utf-8-sig"))
    args.output.write_text(render(data,args.input.resolve().parent,args.mode=="plan", history=args.mode=="report-only"),encoding="utf-8")
