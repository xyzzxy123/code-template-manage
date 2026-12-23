"""Embed a matching PDF into an already self-contained UTF-8 guide."""
import argparse
from base64 import b64decode, b64encode
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
import re
import sys


def check_css(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    if re.search(r"\\|@import|(?:url|image|image-set|src|cross-fade)\s*\(", css, re.I):
        raise ValueError("CSS 不允许资源引用、转义或导入")


def check_image(src):
    header, _, content = src.partition(",")
    formats = {"data:image/png;base64": "PNG", "data:image/jpeg;base64": "JPEG"}
    if header.lower() not in formats:
        raise ValueError("截图必须内嵌 PNG 或 JPEG")
    try:
        from PIL import Image
    except ImportError as exc:
        raise ValueError("请先在当前 Python 环境安装 Pillow 校验截图") from exc
    data = b64decode(content, validate=True)
    try:
        with Image.open(BytesIO(data), formats=[formats[header.lower()]]) as picture:
            picture.load()
            return picture.size
    except (OSError, SyntaxError) as exc:
        raise ValueError("截图无法解码或类型不符") from exc


class GuideParser(HTMLParser):
    """Only accept static markup used by the guide, before and after packaging."""
    tags = set("""
        html head meta title style body header main section article nav aside footer
        h1 h2 h3 h4 h5 h6 p div span strong em small b i u s sub sup mark time abbr
        br hr blockquote pre code kbd samp ul ol li dl dt dd table caption thead tbody
        tfoot tr th td colgroup col figure figcaption img a details summary address
    """.split())

    def __init__(self, pdf=None):
        super().__init__()
        self.pdf = pdf
        self.image_sizes = []
        self.links = self.slots = 0
        self.in_style = False

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag not in self.tags or len(attrs) != len(values):
            raise ValueError(f"不支持的标签或重复属性 {tag}")
        for name, value in attrs:
            if name.startswith("on") or name in {
                "srcset", "background", "ping", "http-equiv", "manifest", "srcdoc",
                "poster", "action", "formaction", "xlink:href", "attributionsrc",
            }:
                raise ValueError(f"禁止活动内容或外部资源 {name}")
            if name == "style":
                check_css(value or "")
            if name == "src" and tag != "img":
                raise ValueError("只有截图可以使用 src")
            if name == "href":
                if tag != "a" or not value:
                    raise ValueError("请检查链接")
                if value.startswith("#"):
                    continue
                prefix = "data:application/pdf;base64,"
                if (self.pdf is None or not value.startswith(prefix) or
                        values.get("download") != "release.pdf" or
                        b64decode(value[len(prefix):], validate=True) != self.pdf):
                    raise ValueError("仅允许页内锚点及匹配的内嵌 PDF")
                self.links += 1
        if tag == "img":
            self.image_sizes.append(check_image(values.get("src") or ""))
        self.in_style = tag == "style"

    def handle_endtag(self, tag):
        if tag == "style":
            self.in_style = False

    def handle_data(self, data):
        if self.in_style:
            check_css(data)

    def handle_comment(self, content):
        if content == "PDF":
            self.slots += 1


def validate(page, pdf=None, *, review_images=True):
    parser = GuideParser(pdf)
    parser.feed(page)
    parser.close()
    expected = (1, 0) if pdf is None else (0, 1)
    if (parser.slots, parser.links) != expected or parser.in_style:
        raise ValueError("检查样式闭合、PDF 占位或下载链接")
    if review_images:
        # Geometry can flag a toolbar crop, but cannot prove the entry point is visible.
        for number, (width, height) in enumerate(parser.image_sizes, 1):
            short, long = sorted((width, height))
            if short < 240 or long >= 5 * short:
                print(f"请复核图 {number}（{width}×{height}），可能只截了局部。"
                      "检查完整后台或弹窗及操作框，细节图须附完整定位图。", file=sys.stderr)
    return len(parser.image_sizes)


def package(guide, pdf, output):
    if output.resolve() in (guide.resolve(), pdf.resolve()):
        raise ValueError("输出不能覆盖输入")
    page = guide.read_text(encoding="utf-8-sig")
    data = pdf.read_bytes()
    if page.count("<!--PDF-->") != 1:
        raise ValueError("正文需要唯一的 <!--PDF--> 占位")
    validate(page)
    if not data.startswith(b"%PDF-") or b"%%EOF" not in data[-1024:]:
        raise ValueError("请检查 PDF 格式及完整性")
    encoded = b64encode(data).decode("ascii")
    link = (f'<a download="release.pdf" href="data:application/pdf;base64,{encoded}">'
            '下载 PDF</a>')
    result = page.replace("<!--PDF-->", link)
    count = validate(result, data, review_images=False)
    output.write_text(result, encoding="utf-8")
    print(f"已解码 {count} 张内嵌图片，PDF 内容一致，共 {len(data)} 字节。请人工核对取景、标注和脱敏。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("guide", "pdf", "output"):
        parser.add_argument(name, type=Path)
    package(**vars(parser.parse_args()))
