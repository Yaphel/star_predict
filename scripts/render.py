#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 markdown 报告渲染成深色主题 PNG（Chrome 无头截图）。

用法: python3 render.py report.md [out.png]
输出默认跟随输入命名，例如 report.md -> report.png。
"""
import sys, re, html, subprocess, tempfile, os, shutil

CHROME_CANDIDATES = [
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    'google-chrome', 'chromium', 'chromium-browser',
]

CSS = """
* { box-sizing: border-box; }
body {
  margin: 0; padding: 48px 56px 56px;
  width: 1000px; background: #12141a; color: #d6dbe5;
  font-family: "PingFang SC", "Helvetica Neue", sans-serif;
  font-size: 15px; line-height: 1.75;
}
h1 { font-size: 26px; color: #e8c07a; margin: 0 0 4px; letter-spacing: 1px; }
.sub { color: #8a91a3; font-size: 13px; margin-bottom: 24px; }
h2 {
  font-size: 18px; color: #9cc5e8; margin: 32px 0 12px;
  border-left: 4px solid #4b7bb5; padding-left: 10px;
}
.boundary {
  background: #1a1e27; border: 1px solid #2b3140; border-left: 4px solid #c9a15c;
  padding: 12px 16px; border-radius: 6px; color: #b9c0cf; font-size: 13.5px;
}
.boundary b { color: #e8c07a; }
p { margin: 8px 0; }
table { border-collapse: collapse; width: 100%; margin: 10px 0; font-size: 14px; }
th, td { padding: 7px 12px; text-align: left; border-bottom: 1px solid #272c38; }
th { background: #1c212c; color: #9fb2cc; font-weight: 500; }
td:first-child { color: #c8d2e0; white-space: nowrap; }
ul, ol { margin: 6px 0 14px; padding-left: 22px; }
li { margin: 2px 0; }
code {
  background: #1c212c; color: #9cc5e8; padding: 1px 5px; border-radius: 4px;
  font-family: "Menlo", monospace; font-size: 13px;
}
"""


def find_chrome():
    for c in CHROME_CANDIDATES:
        p = c if os.path.sep in c else shutil.which(c)
        if p and os.path.exists(p):
            return p
    return None


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s)
    s = re.sub(r'`(.+?)`', r'<code>\1</code>', s)
    return s


def is_table_sep(row):
    return not row.replace('|', '').replace(':', '').replace('-', '').strip()


def parse_table(rows):
    head = [c.strip() for c in rows[0].strip('|').split('|')]
    body = []
    for r in rows[1:]:
        if is_table_sep(r):
            continue
        body.append([c.strip() for c in r.strip('|').split('|')])
    t = '<table><tr>' + ''.join(f'<th>{inline(c)}</th>' for c in head) + '</tr>'
    for r in body:
        t += '<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in r) + '</tr>'
    return t + '</table>'


def md_to_html(md):
    lines = md.splitlines()
    out, para, first_block = [], [], True

    def flush():
        nonlocal para, first_block
        if not para:
            return
        text = inline(' '.join(para))
        if first_block and text.startswith('<b>输入：'):
            out.append(f'<div class="sub">{text}</div>')
        else:
            out.append(f'<p>{text}</p>')
        para = []
        first_block = False

    i = 0
    while i < len(lines):
        s = lines[i].strip()
        if not s:
            flush(); i += 1; continue
        if s.startswith('#'):
            flush()
            level = len(s) - len(s.lstrip('#'))
            title = inline(s.lstrip('#').strip())
            out.append(f'<h2>{title}</h2>' if level >= 2 else f'<h1>{title}</h1>')
            first_block = False
        elif s.startswith('>'):
            flush()
            quote = []
            while i < len(lines) and lines[i].strip().startswith('>'):
                quote.append(lines[i].strip()[1:].strip())
                i += 1
            out.append(f'<div class="boundary">{inline(" ".join(quote))}</div>')
            first_block = False
            continue
        elif s.startswith('|'):
            flush()
            rows = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                rows.append(lines[i].strip())
                i += 1
            out.append(parse_table(rows))
            first_block = False
            continue
        elif re.match(r'^[-*]\s+', s):
            flush()
            items = []
            while i < len(lines) and re.match(r'^[-*]\s+', lines[i].strip()):
                items.append(inline(re.sub(r'^[-*]\s+', '', lines[i].strip())))
                i += 1
            out.append('<ul>' + ''.join(f'<li>{x}</li>' for x in items) + '</ul>')
            first_block = False
            continue
        elif re.match(r'^\d+[.、]\s*', s):
            flush()
            items = []
            while i < len(lines) and re.match(r'^\d+[.、]\s*', lines[i].strip()):
                items.append(inline(re.sub(r'^\d+[.、]\s*', '', lines[i].strip())))
                i += 1
            out.append('<ol>' + ''.join(f'<li>{x}</li>' for x in items) + '</ol>')
            first_block = False
            continue
        else:
            para.append(s)
        i += 1
    flush()
    return '\n'.join(out)


def build_html(md):
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><style>{CSS}</style></head>
<body>
<h1>星盘面试分析</h1>
{md_to_html(md)}
<script>document.body.setAttribute('data-h', String(document.documentElement.scrollHeight));</script>
</body></html>"""


def chrome_run(chrome, args, timeout=60):
    return subprocess.run([chrome, '--headless=new', '--disable-gpu',
                           '--hide-scrollbars'] + args,
                          capture_output=True, text=True, timeout=timeout)


def main():
    if len(sys.argv) < 2:
        print('用法: python3 render.py report.md [out.png]')
        sys.exit(1)
    md_path = os.path.abspath(sys.argv[1])
    out_path = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else \
        os.path.splitext(md_path)[0] + '.png'

    chrome = find_chrome()
    if not chrome:
        print('未找到 Chrome，无法渲染图片。')
        sys.exit(2)

    with open(md_path, encoding='utf-8') as f:
        md = f.read()
    html_doc = build_html(md)

    tmp = tempfile.mkdtemp()
    html_path = os.path.join(tmp, 'report.html')
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(html_doc)
    url = 'file://' + html_path

    probe = chrome_run(chrome, ['--window-size=1000,200', '--dump-dom', url])
    m = re.search(r'data-h="(\d+)"', probe.stdout)
    height = int(m.group(1)) if m else 4000
    height = max(height + 2, 300)

    chrome_run(chrome, ['--force-device-scale-factor=2',
                        f'--window-size=1000,{height}',
                        f'--screenshot={out_path}', url])
    print(f'图片已生成: {out_path} (2000x{height * 2})')


if __name__ == '__main__':
    main()
