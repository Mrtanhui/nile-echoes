"""Render local reading copies using an installed Python Markdown module."""
import sys, re, html
from pathlib import Path
try:
    import markdown
except ImportError:
    # A cached local package is enough. Never install software for this step.
    found=sorted((Path.home()/'.cache/uv/archive-v0').glob('*/markdown/__init__.py'))
    if not found: raise
    sys.path.append(str(found[0].parents[1]))
    import markdown
from markdown.extensions import tables,fenced_code,toc,sane_lists
root=Path(__file__).resolve().parents[1]
delivery=root/'Delivery'
def publish(name):
    source=(delivery/(name+'.md')).read_text()
    # These copies can travel with Delivery alone, without the development folder.
    source=re.sub(r'\[尼罗河回声.app\]\(尼罗河回声.app\)', '「尼罗河回声.app」',source)
    source=re.sub(r'^\[项目工程和构建\].*$', '开发资料位于本版项目根目录。打开 README.md 可以找到重建方法、原生关卡和 Blender 场景清单。',source,flags=re.M)
    source=re.sub(r'\[([^\]]+)\]\(\.\./[^)]+\)',r'\1',source)
    source=source.replace('使用说明.md','使用说明.html').replace('实测报告.md','实测报告.html')
    md=markdown.Markdown(extensions=[tables.makeExtension(),fenced_code.makeExtension(),
                            toc.makeExtension(slugify=lambda value,sep:re.sub(r'[^\w-]+','-',value).strip('-')),sane_lists.makeExtension()])
    article=md.convert(source)
    article=article.replace('<table>','<div class="table"><table>').replace('</table>','</table></div>')
    article=re.sub(r'(?<=<td) style="text-align: (\w+);"',r' class="\1"',article)
    article=re.sub(r'(?<=<th) style="text-align: (\w+);"',r' class="\1"',article)
    sections=re.findall(r'<h2 id="([^"]*)">([^<]+)</h2>',article)
    assert sections
    nav='\n'.join(f'<a href="#{id}"><span>{i+1:02d}</span>{title}</a>'for i,(id,title)in enumerate(sections))
    other='使用说明' if name=='实测报告'else'实测报告'
    page=f"""<!doctype html>
<html lang="zh-Hans">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>尼罗河回声 · {name}</title><link href="报告.css" rel="stylesheet"></head>
<body id="top">
<header><div><a href="从这里开始.html" class="wordmark">✧　尼罗河回声</a><a href="从这里开始.html">回到导览</a><a href="{other}.html">{other}</a></div></header>
<div class="page"><aside><nav aria-label="章节"><a href="#top" class="label">{name}</a>{nav}</nav></aside>
<main><div class="intro">NILE ECHOES　 /　{html.escape(name)}</div>
{article}
<footer><a href="从这里开始.html">← 游戏导览</a><a href="{other}.html">{other}</a><a href="#top">回到顶部 ↑</a></footer></main></div>
</body></html>"""
    (delivery/(name+'.html')).write_text(page)
    print(name, len(sections), 'sections')
if __name__=='__main__':
    for name in (sys.argv[1:] or ['使用说明','实测报告']):publish(name)
