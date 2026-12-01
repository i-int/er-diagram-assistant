#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""draw.io → PNG 导出器（纯标准库 + 可选 Playwright 后备）。

用法:
    python render_drawio.py model.drawio                  # 同名导出 model.png
    python render_drawio.py model.drawio --out out.png    # 指定输出路径
    python render_drawio.py model.drawio --scale 2        # 放大倍数(默认2)
    python render_drawio.py --check                       # 仅检测渲染能力

渲染链路（三级，逐级回退）:
    1. draw.io Desktop CLI（DRAWIO_CLI 环境变量或默认安装路径）
    2. Playwright 浏览器 + viewer.diagrams.net 渲染引擎
       （本机 Playwright 浏览器二进制 → 系统 Chrome → 系统 Edge → Playwright 默认）
    3. 均不可用 → 退出码 2，调用方降级为纯文本骨架

输出路径边界: 默认只允许写入「当前工作目录 / .drawio 所在目录 / ERD_WORKSPACE」内，
越界直接拒绝（退出码 1），防止路径穿越写入系统目录。

退出码: 0=导出成功  1=导出失败（含路径越界）  2=无可用渲染途径（调用方应降级为纯文本骨架）
"""

import glob
import json
import os
import subprocess
import sys

PNG_MAGIC = b'\x89PNG'
WORKSPACE_ENV = 'ERD_WORKSPACE'
VIEWER_JS = 'https://viewer.diagrams.net/js/viewer-static.min.js'
FONT_CSS = ("* { font-family: 'Microsoft YaHei', SimSun, "
            "'Noto Sans CJK SC', sans-serif !important; }")


# ---------- 渲染途径 1: draw.io Desktop CLI ----------

def find_drawio_cli():
    """搜索 draw.io Desktop 可执行文件，找到返回路径，否则 None。"""
    env_cli = os.environ.get('DRAWIO_CLI')
    if env_cli and os.path.isfile(env_cli):
        return env_cli

    candidates = []
    for env_name in ('LOCALAPPDATA', 'ProgramFiles', 'ProgramFiles(x86)',
                     'ProgramW6432'):
        base = os.environ.get(env_name)
        if base:
            candidates.append(os.path.join(base, 'Programs', 'draw.io',
                                           'draw.io.exe'))
            candidates.append(os.path.join(base, 'draw.io', 'draw.io.exe'))
    candidates.append('/Applications/draw.io.app/Contents/MacOS/draw.io')

    for name in ('draw.io.exe', 'drawio.exe', 'draw.io', 'drawio'):
        for dir_ in os.environ.get('PATH', '').split(os.pathsep):
            if dir_:
                candidates.append(os.path.join(dir_, name))

    for c in candidates:
        if os.path.isfile(c):
            return c
    return None


def export_png_cli(cli, drawio_file, out_png, scale):
    """调用 draw.io CLI 导出 PNG，返回 (成功?, 消息)。"""
    cmd = [cli, '--export', '--format', 'png', '--scale', str(scale),
           '--output', out_png, drawio_file]
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=180)
    except subprocess.TimeoutExpired:
        return False, 'CLI 导出超时（>180s）'
    except OSError as exc:
        return False, '无法启动 draw.io: %s' % exc
    if proc.returncode != 0:
        out = proc.stdout.decode('utf-8', 'replace')[:400]
        return False, 'draw.io 退出码 %d: %s' % (proc.returncode, out)
    return verify_png(out_png)


# ---------- 渲染途径 2: Playwright 浏览器 + viewer.diagrams.net ----------

def find_playwright_browsers():
    """枚举可用的浏览器启动方式，返回 [(名称, launch参数dict), ...]。"""
    variants = []

    # a. Playwright 已下载的 chromium 完整版二进制（含历史版本目录）
    home = os.path.expanduser('~')
    patterns = []
    if os.name == 'nt':
        patterns += [os.path.join(home, 'AppData', 'Local', 'ms-playwright',
                                  'chromium-*', 'chrome-win64', 'chrome.exe'),
                     os.path.join(home, 'AppData', 'Local', 'ms-playwright',
                                  'chromium-*', 'chrome-win', 'chrome.exe')]
    else:
        patterns += [os.path.join(home, '.cache', 'ms-playwright',
                                  'chromium-*', 'chrome-linux', 'chrome')]
    for pat in patterns:
        for exe in sorted(glob.glob(pat), reverse=True):
            if os.path.isfile(exe):
                variants.append(('playwright-chromium',
                                 {'executable_path': exe}))
                break  # 同一模式只取最新一个

    # b. 系统 Chrome / Edge（Playwright channel 直连）
    variants.append(('system-chrome', {'channel': 'chrome'}))
    variants.append(('system-edge', {'channel': 'msedge'}))

    # c. Playwright 默认（依赖 playwright install）
    variants.append(('playwright-default', {}))
    return variants


def export_png_browser(drawio_file, out_png, scale):
    """用 Playwright 无头浏览器加载 viewer.diagrams.net 渲染 PNG。

    返回 (成功?, 消息)。需要 playwright 包 + 网络访问 viewer.diagrams.net。
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False, '未安装 playwright 包（pip install playwright）'

    try:
        with open(drawio_file, encoding='utf-8-sig') as f:
            xml = f.read()
    except OSError as exc:
        return False, '读取 .drawio 失败: %s' % exc

    # data-mxgraph 属性内 & 需转义，防止实体被 HTML 解析破坏
    payload = json.dumps({'xml': xml}).replace('&', '&amp;')
    html = ('<!DOCTYPE html><html><head><meta charset="utf-8">'
            '<style>%s</style></head><body>'
            '<div class="mxgraph" style="max-width:100%%;" '
            'data-mxgraph=\'%s\'></div>'
            '<script src="%s"></script></body></html>' % (FONT_CSS, payload,
                                                           VIEWER_JS))

    last_err = '未知错误'
    with sync_playwright() as pw:
        for name, opts in find_playwright_browsers():
            browser = None
            try:
                launch = dict(headless=True,
                              args=['--disable-dev-shm-usage'])
                launch.update(opts)
                browser = pw.chromium.launch(**launch)
                context = browser.new_context(locale='zh-CN',
                                              device_scale_factor=scale)
                page = context.new_page()
                page.set_content(html)
                page.wait_for_load_state('networkidle')
                page.wait_for_selector('svg', state='visible', timeout=20000)
                page.wait_for_timeout(600)
                el = page.query_selector('svg')
                if el is None:
                    raise RuntimeError('viewer 未生成 SVG 元素')
                png = el.screenshot(type='png')
                with open(out_png, 'wb') as f:
                    f.write(png)
                context.close()
                browser.close()
                ok, msg = verify_png(out_png)
                if ok:
                    return True, '浏览器渲染(%s) %s' % (name, msg)
                return False, msg
            except Exception as exc:
                last_err = '%s: %s' % (name, str(exc).splitlines()[0][:150])
                if browser:
                    try:
                        browser.close()
                    except Exception:
                        pass
    return False, ('所有浏览器启动方式均失败（%s）。请检查网络能否访问 '
                   'viewer.diagrams.net，或运行 playwright install chromium'
                   % last_err)


# ---------- 通用校验 ----------

def verify_png(out_png):
    """校验输出是有效 PNG，返回 (成功?, 消息)。"""
    if not os.path.isfile(out_png):
        return False, '未生成输出文件 %s' % out_png
    with open(out_png, 'rb') as f:
        if f.read(4) != PNG_MAGIC:
            return False, '%s 不是有效 PNG' % out_png
    size_kb = os.path.getsize(out_png) / 1024.0
    return True, '已导出 %s (%.1f KB)' % (out_png, size_kb)


def ensure_output_path(out_png, drawio_file):
    """输出路径边界校验，防止路径穿越写入系统目录。

    允许根目录集合 = 当前工作目录 / .drawio 所在目录 / ERD_WORKSPACE（若设置）。
    返回 (是否放行, 说明)。
    """
    roots = [os.getcwd(), os.path.dirname(os.path.abspath(drawio_file))]
    env_root = os.environ.get(WORKSPACE_ENV)
    if env_root:
        roots.append(env_root)
    try:
        target = os.path.realpath(os.path.abspath(out_png))
        resolved = []
        for root in roots:
            if not root:
                continue
            real = os.path.realpath(os.path.abspath(root))
            if real not in resolved:      # 去重：cwd 与 .drawio 同目录时不重复打印
                resolved.append(real)
    except OSError as exc:
        return False, '路径解析失败: %s' % exc
    for root in resolved:
        if target == root or target.startswith(root + os.sep):
            return True, ''
    return False, ('输出路径超出允许范围，已拒绝写入：%s\n'
                   '  允许的根目录：%s\n'
                   '  确需写到别处，请设置环境变量 %s 指向目标目录。'
                   % (target, ' 或 '.join(resolved), WORKSPACE_ENV))


def check_capability():
    """检测当前环境的 PNG 渲染能力，返回 (可用?, 描述)。"""
    cli = find_drawio_cli()
    if cli:
        return True, 'draw.io CLI: %s' % cli
    try:
        import playwright  # noqa: F401
        variants = find_playwright_browsers()
        return True, ('浏览器渲染可用（playwright 包已装，%d 种浏览器候选；'
                      '需网络访问 viewer.diagrams.net）' % len(variants))
    except ImportError:
        return False, ('playwright 包未安装。修复途径任选其一：'
                       '1) pip install playwright；2) 安装 draw.io Desktop；'
                       '3) 用 DRAWIO_CLI 环境变量指定 draw.io 路径')


def main(argv):
    args = list(argv)
    check_only = '--check' in args
    if check_only:
        args.remove('--check')

    scale = 2
    if '--scale' in args:
        i = args.index('--scale')
        try:
            scale = float(args[i + 1])
        except (IndexError, ValueError):
            print('--scale 需要一个数值参数')
            return 2
        del args[i:i + 2]

    out_png = None
    if '--out' in args:
        i = args.index('--out')
        try:
            out_png = args[i + 1]
        except IndexError:
            print('--out 需要一个路径参数')
            return 2
        del args[i:i + 2]

    if check_only:
        ok, desc = check_capability()
        print('%s %s' % ('FOUND' if ok else 'NOT_FOUND', desc))
        return 0 if ok else 2

    if not args:
        print(__doc__)
        return 2
    drawio_file = args[0]
    if not os.path.isfile(drawio_file):
        print('找不到 .drawio 文件: %s' % drawio_file)
        return 1
    if out_png is None:
        out_png = os.path.splitext(drawio_file)[0] + '.png'

    ok_path, path_msg = ensure_output_path(out_png, drawio_file)
    if not ok_path:
        print('ERROR %s' % path_msg)
        return 1

    # 途径 1: draw.io CLI
    cli = find_drawio_cli()
    if cli:
        ok, msg = export_png_cli(cli, drawio_file, out_png, scale)
        if ok:
            print('OK [cli] %s' % msg)
            return 0
        print('WARN CLI 导出失败，回退浏览器渲染: %s' % msg)

    # 途径 2: Playwright 浏览器渲染
    ok, msg = export_png_browser(drawio_file, out_png, scale)
    if ok:
        print('OK [browser] %s' % msg)
        return 0

    # 途径 3: 降级
    print('NOT_FOUND 无可用渲染途径——降级方案：仍交付 .drawio 源文件'
          '（用户可用 draw.io 桌面版/网页版 app.diagrams.net 打开），'
          '并向用户输出纯文本骨架作为预览。失败原因: %s' % msg)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
