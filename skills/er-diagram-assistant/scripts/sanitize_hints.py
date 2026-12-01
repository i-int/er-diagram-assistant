#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""交付物敏感值扫描器（纯标准库，零依赖）。

设计取向：扫描的是"真实敏感值"，不是"敏感属性名"。
概念模型里出现「手机号」三个字是正常的，出现 13812345678 才是问题。

用法:
    python sanitize_hints.py 图1.drawio 图2.drawio      # 扫指定文件
    python sanitize_hints.py *.md *.mmd                 # 扫一批
    python sanitize_hints.py .                          # 扫目录下 .md/.txt/.mmd/.drawio
    python sanitize_hints.py --all .                    # 同时报低置信命中（邮箱/长数字）
    python sanitize_hints.py --selftest                 # 内置正反例自测

高置信（命中即阻止交付）: 身份证号 / 手机号 / 统一社会信用代码 / 银行卡号（Luhn 校验）
低置信（默认只提示）: 邮箱 / 16-19 位未通过 Luhn 的数字串

退出码: 0=未发现真实敏感值  1=发现（须替换为掩码后再交付）  2=用法错误
"""

import io
import os
import re
import sys

# 高置信：命中即阻止交付
HIGH_PATTERNS = [
    ('身份证号', re.compile(r'(?<!\d)[1-9]\d{5}(?:18|19|20)\d{2}'
                            r'(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])'
                            r'\d{3}[\dXx](?!\d)')),
    ('手机号', re.compile(r'(?<!\d)1[3-9]\d{9}(?!\d)')),
    ('统一社会信用代码', re.compile(
        r'(?<![0-9A-Z])[0-9A-HJ-NPQRTUWXY]{18}(?![0-9A-Z])')),
    ('银行卡号', re.compile(r'(?<!\d)\d{16,19}(?!\d)')),
]

# 低置信：默认只提示，不阻止（--all 时显示）
LOW_PATTERNS = [
    ('邮箱', re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]{2,}')),
    ('长数字串', re.compile(r'(?<!\d)\d{16,19}(?!\d)')),
]

SCAN_EXTS = ('.md', '.txt', '.mmd', '.drawio', '.json', '.csv')
SKIP_DIRS = {'.temp', '__pycache__', '.git', 'node_modules'}

# 二进制文件魔数：命中即跳过，避免把 PNG/PDF 当文本扫出误报
BINARY_MAGIC = (b'\x89PNG', b'\xff\xd8\xff', b'GIF87a', b'GIF89a',
                b'%PDF', b'RIFF', b'PK\x03\x04', b'\x1f\x8b', b'BM')


def is_binary(path):
    """按文件头魔数判断是否二进制，二进制文件不参与文本扫描。"""
    try:
        with open(path, 'rb') as handle:
            head = handle.read(8)
    except OSError:
        return True
    return any(head.startswith(magic) for magic in BINARY_MAGIC)


def mask_value(value):
    """掩码显示，避免扫描日志本身泄露敏感值。"""
    if len(value) <= 6:
        return value[0] + '*' * (len(value) - 1)
    return value[:3] + '*' * (len(value) - 6) + value[-3:]


def _is_plausible_uscc(match_text):
    """18 位纯数字更像订单号，要求至少含一个字母才判为信用代码。"""
    return any(ch.isalpha() for ch in match_text)


def _luhn_ok(number):
    """Luhn 校验：把订单号、时间戳这类纯数字排除在银行卡号之外。

    真实银行卡号必然通过 Luhn；随机 16-19 位数字的通过率约 1/10。
    """
    digits = [int(ch) for ch in number if ch.isdigit()]
    if not 16 <= len(digits) <= 19:
        return False
    total = 0
    for index, digit in enumerate(reversed(digits)):
        if index % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


def scan_text(text, show_low=False):
    """扫描文本，返回 [(行号, 列号, 类型, 掩码值, 置信度), ...]。"""
    hits = []
    patterns = list(HIGH_PATTERNS) + (list(LOW_PATTERNS) if show_low else [])
    for lineno, line in enumerate(text.splitlines(), 1):
        for name, pattern in patterns:
            for m in pattern.finditer(line):
                value = m.group(0)
                if name == '统一社会信用代码' and not _is_plausible_uscc(value):
                    continue
                if name == '银行卡号' and not _luhn_ok(value):
                    continue
                level = 'HIGH' if (name, pattern) in HIGH_PATTERNS else 'LOW'
                hits.append((lineno, m.start() + 1, name, mask_value(value),
                             level))
    return hits


def collect_files(targets):
    """展开目标为待扫文件列表。"""
    files = []
    for target in targets:
        if os.path.isdir(target):
            for root, dirs, names in os.walk(target):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
                for name in names:
                    if name.lower().endswith(SCAN_EXTS):
                        files.append(os.path.join(root, name))
        elif os.path.isfile(target):
            files.append(target)
        else:
            print('跳过（不存在）: %s' % target, file=sys.stderr)
    return files


def read_text(path):
    try:
        with io.open(path, 'r', encoding='utf-8-sig', errors='replace') as f:
            return f.read()
    except OSError as exc:
        print('无法读取 %s: %s' % (path, exc), file=sys.stderr)
        return None


SELFTEST = [
    # (名称, 文本, 是否应命中 HIGH)
    ('干净文档', '实体 会员: 会员编号(PK), 姓名, 手机号', False),
    ('已掩码的手机号', '联系电话 138****0000', False),
    ('真实手机号', '联系电话 13812345678', True),
    ('真实身份证', '证件 110101199003071234', True),
    ('18 位纯数字订单号', '订单号 202610301234567890', False),
    ('信用代码(含字母)', '信用代码 91330100MA2AB1CD3X', True),
    ('真实银行卡(Luhn 通过)', '卡号 4111111111111111', True),
    ('16 位数字未过 Luhn', '流水号 4111111111111112', False),
    ('普通邮箱(低置信)', '联系 admin@example.com', False),
]


def selftest():
    failed = 0
    for name, text, should_hit in SELFTEST:
        hits = [h for h in scan_text(text) if h[4] == 'HIGH']
        ok = bool(hits) == should_hit
        if not ok:
            failed += 1
        print('%s %s' % ('PASS' if ok else 'FAIL', name))
        if not ok:
            print('    期望命中=%s，实际 %d 条: %s' % (should_hit, len(hits), hits))
    print('自测: %d/%d 通过' % (len(SELFTEST) - failed, len(SELFTEST)))
    return 1 if failed else 0


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    if argv[0] == '--selftest':
        return selftest()

    show_low = '--all' in argv
    targets = [a for a in argv if not a.startswith('--')]
    if not targets:
        print(__doc__)
        return 2

    files = collect_files(targets)
    if not files:
        print('没有可扫描的文件（支持 %s）' % ', '.join(SCAN_EXTS))
        return 2

    total_high = total_low = skipped = 0
    for path in files:
        if is_binary(path):
            skipped += 1
            continue
        text = read_text(path)
        if text is None:
            continue
        for lineno, col, name, masked, level in scan_text(text, show_low):
            print('%s:%d:%d  [%s] %s  %s'
                  % (path, lineno, col, level, name, masked))
            if level == 'HIGH':
                total_high += 1
            else:
                total_low += 1

    print('--- 扫描 %d 个文件（跳过二进制 %d 个）：高危 %d 处，低危 %d 处 ---'
          % (len(files) - skipped, skipped, total_high, total_low))
    if total_high:
        print('结论：发现疑似真实敏感值，必须替换为掩码（如 138****0000）'
              '或占位符后再交付。')
        return 1
    print('结论：未发现真实敏感值，可交付。')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
