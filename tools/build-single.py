#!/usr/bin/env python3
"""把整个应用打包成一个单文件 HTML（图片 base64 内联），用于离线发送或微信传阅。

用法：在仓库根目录执行
    python3 tools/build-single.py

输出：../GLE350-按键速查-单文件.html
单文件版用不了 service worker 和主屏幕安装，所以会去掉这两段；其余功能完全一致。
"""
import base64
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT.parent / 'GLE350-按键速查-单文件.html'


def main() -> int:
    html = (ROOT / 'index.html').read_text(encoding='utf-8')
    data = (ROOT / 'data.js').read_text(encoding='utf-8')

    # 1) 内联 data.js
    marker = '<script src="data.js"></script>'
    if marker not in html:
        print('× index.html 里找不到 data.js 的引用，结构可能已改动', file=sys.stderr)
        return 1
    html = html.replace(marker, '<script>\n' + data + '\n</script>')

    # 2) 图片转 base64
    imgs = sorted((ROOT / 'img').glob('*.jpg'))
    if not imgs:
        print('× img/ 下没有找到图片', file=sys.stderr)
        return 1
    for img in imgs:
        rel = 'img/' + img.name
        b64 = base64.b64encode(img.read_bytes()).decode()
        html = html.replace("'" + rel + "'", "'data:image/jpeg;base64," + b64 + "'")

    # 3) 去掉单文件用不上的 manifest 与 service worker
    html = html.replace('<link rel="manifest" href="manifest.webmanifest">', '')
    html = re.sub(r"if\('serviceWorker' in navigator\)[\s\S]*?catch\(\(\)=>\{\}\)\);", '', html)

    # 4) 图标内联
    icon = base64.b64encode((ROOT / 'icon.svg').read_bytes()).decode()
    html = html.replace('href="icon.svg"', 'href="data:image/svg+xml;base64,' + icon + '"')

    # 5) 自检：不应再有任何外部资源引用
    left = [u for u in re.findall(r'(?:src|href)="([^"]+)"', html)
            if not u.startswith(('data:', '#', '${'))]
    if left:
        print('× 仍有外部引用，单文件不完整：', left, file=sys.stderr)
        return 1

    OUT.write_text(html, encoding='utf-8')
    print(f'✓ {OUT.name}  {OUT.stat().st_size / 1024 / 1024:.2f} MB  内联图片 {len(imgs)} 张')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
