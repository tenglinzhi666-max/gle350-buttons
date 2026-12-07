#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用微软神经语音（edge-tts，免密钥）把 narration.js 里的旁白稿批量生成 MP3。

音色与语速是和车主一起试听选定的，不要随意改：
    云希 zh-CN-YunxiNeural，语速 +0%（正常）

用法（在仓库根目录执行）：
    python3 tools/gen_voice.py              # 只生成缺失的
    python3 tools/gen_voice.py --force      # 全部重新生成
    python3 tools/gen_voice.py --only item  # 只生成某一类：item / area / scn
    python3 tools/gen_voice.py --sample     # 只试听一段，输出到 /tmp

输出：audio/item-<按键id>.mp3、audio/area-<区域id>.mp3、audio/scn-<序号>.mp3

依赖：
    uv tool install edge-tts     （需要 7.4 以上；7.2 会被微软拒为 403）
    需要联网。生成是一次性的，生成后网页播放的是静态文件，不依赖网络。

改完旁白稿以后记得：
    1. 重新跑这个脚本
    2. 把 sw.js 里的版本号 V 加一，否则手机上的旧缓存不会更新
"""
import argparse
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

VOICE = 'zh-CN-YunxiNeural'
RATE = '+0%'
ROOT = pathlib.Path(__file__).resolve().parent.parent
AUDIO = ROOT / 'audio'
JSC = '/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc'


def find_edge_tts() -> str:
    for cand in ('edge-tts', os.path.expanduser('~/.local/bin/edge-tts')):
        if shutil.which(cand) or os.path.isfile(cand):
            return cand
    sys.exit('× 找不到 edge-tts。先装：uv tool install edge-tts')


def load_narration() -> dict:
    """执行 narration.js 取出文案，保证永远和源文件一致，不靠正则猜。"""
    dump = (
        'var o={item:{},area:{},scn:[]};'
        'Object.keys(NAR_ITEM).forEach(function(k){o.item[k]=NAR_ITEM[k]});'
        'Object.keys(NAR_AREA).forEach(function(k){o.area[k]=NAR_AREA[k]});'
        'NAR_SCN.forEach(function(t){o.scn.push(t)});'
        'print(JSON.stringify(o));'
    )
    src = (ROOT / 'narration.js').read_text(encoding='utf-8') + '\n' + dump
    tmp = pathlib.Path('/tmp/_nar_dump.js')
    tmp.write_text(src, encoding='utf-8')
    if not os.path.isfile(JSC):
        sys.exit('× 找不到 JavaScriptCore，无法解析 narration.js')
    out = subprocess.run([JSC, str(tmp)], capture_output=True, text=True, timeout=60)
    if out.returncode != 0:
        sys.exit('× narration.js 解析失败：' + out.stderr[:300])
    return json.loads(out.stdout)


def clean(text: str) -> str:
    """稿子里为了好读有换行和缩进，合成前压成一行，避免奇怪的停顿。"""
    t = re.sub(r'[\r\n]+', '', text)
    t = re.sub(r'[ \t]+', '', t)
    return t.strip()


def synth(exe: str, text: str, dest: pathlib.Path) -> bool:
    cmd = [exe, '--voice', VOICE, f'--rate={RATE}', '--text', clean(text),
           '--write-media', str(dest)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if r.returncode != 0 or not dest.exists() or dest.stat().st_size < 2000:
        dest.unlink(missing_ok=True)
        tail = (r.stderr or '').strip().splitlines()
        print('    报错：' + (tail[-1][:160] if tail else '未知'))
        return False
    return True


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--force', action='store_true', help='已存在也重新生成')
    ap.add_argument('--only', choices=['item', 'area', 'scn'], help='只生成某一类')
    ap.add_argument('--sample', action='store_true', help='只试听一段')
    args = ap.parse_args()

    exe = find_edge_tts()

    if args.sample:
        dest = pathlib.Path('/tmp/voice-sample.mp3')
        ok = synth(exe, '座椅记忆的三步：先调好座椅，再按 M 键，再按数字键。', dest)
        print(('✓ ' + str(dest)) if ok else '× 失败')
        return 0 if ok else 1

    nar = load_narration()
    AUDIO.mkdir(exist_ok=True)

    jobs = []
    if args.only in (None, 'item'):
        jobs += [(f'item-{k}', v) for k, v in nar['item'].items()]
    if args.only in (None, 'area'):
        jobs += [(f'area-{k}', v) for k, v in nar['area'].items()]
    if args.only in (None, 'scn'):
        jobs += [(f'scn-{i}', v) for i, v in enumerate(nar['scn'])]

    done = skip = fail = 0
    print(f'音色 {VOICE}  语速 {RATE}  共 {len(jobs)} 段\n')
    for name, text in jobs:
        dest = AUDIO / f'{name}.mp3'
        if dest.exists() and not args.force:
            skip += 1
            continue
        print(f'  {name} … {len(clean(text))} 字', end='', flush=True)
        if synth(exe, text, dest):
            print(f'  ✓ {dest.stat().st_size // 1024}KB')
            done += 1
        else:
            fail += 1

    total = sum(f.stat().st_size for f in AUDIO.glob('*.mp3'))
    print(f'\n新生成 {done} 段，跳过 {skip} 段，失败 {fail} 段')
    print(f'audio/ 共 {len(list(AUDIO.glob("*.mp3")))} 个文件，{total / 1024 / 1024:.1f} MB')
    if fail:
        print('有失败的段落。edge-tts 偶发网络错误，重跑一次通常就好（只会补缺失的）。')
    return 1 if fail else 0


if __name__ == '__main__':
    raise SystemExit(main())
