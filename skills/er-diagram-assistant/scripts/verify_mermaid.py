#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mermaid E-R 图语法校验器（纯标准库，零依赖）。

用法:
    python verify_mermaid.py diagram.mmd       # 校验单个文件
    python verify_mermaid.py --selftest        # 内置正反例自测
    Get-Content diagram.mmd | python verify_mermaid.py -   # 从 stdin 读取

支持图类型:
    erDiagram    (Crow's Foot 鸦爪)
    classDiagram (UML 类图)

退出码: 0=通过  1=语法错误  2=用法错误
"""

import io
import re
import sys

# ---------- Mermaid 语法要素 ----------
# erDiagram 基数符号（Mermaid 官方）:
#   左端: |o 零或一 | 恰好一 | }o 零或多 | }| 一或多
#   右端: o| 零或一 | 恰好一 | o{ 零或多 | |{ 一或多

ER_CARD_L = r'(?:\|o|\|\||\}o|\}\|)'
ER_CARD_R = r'(?:o\||\|\||o\{|\|\{)'
ER_LINE = r'(?:--|\.\.)'
ER_REL = re.compile(
    r'^(?P<e1>\S+)\s+(?P<c1>' + ER_CARD_L + r')\s*(?P<line>' + ER_LINE + r')\s*'
    r'(?P<c2>' + ER_CARD_R + r')\s+(?P<e2>\S+)\s*:\s*(?P<label>.+)$'
)
ER_ATTR = re.compile(r'^(\S+)\s+(\S+)(?:\s+(PK|FK|UK))?'
                     r'(?:\s+"[^"]*")?\s*$')

# classDiagram 关联: link 集合 + 可选多重度(带引号或裸数字如 1 / 0..*)
# 顺序: 长符号在前，防止前缀分支截断
CLASS_LINK = (r'(?:<\|--|--\|>|<\|\.\.|\.\.\|>|--->|-->|<---|<--'
              r'|\.\.\.|\.\.>|<\.\.|o--|\*--|---|--|\.\.)')
CLASS_CARD = r'(?:"[^"]*"|[\d*.]+)?'
CLASS_REL = re.compile(
    r'^(?P<a>\S+)\s+(?P<card_a>' + CLASS_CARD + r')\s*'
    r'(?P<link>' + CLASS_LINK + r')\s*'
    r'(?P<card_b>' + CLASS_CARD + r')\s+'
    r'(?P<b>\S+)'
    r'(?:\s*:\s*(?P<label>.+))?$'
)
CLASS_INHERIT = re.compile(r'^(?P<sub>\S+)\s+(<\|--)\s+(?P<sup>\S+)$')
CLASS_ATTR = re.compile(r'^[+#-~]?\s*\w+\s*(?::\s*[^{]+)?$')
HEAD_ER = re.compile(r'^erDiagram\b')
HEAD_CLASS = re.compile(r'^classDiagram\b')
COMMENT = re.compile(r'^%%')


def check_mermaid(text):
    """校验 Mermaid 文本，返回 (errors, warnings, stats)。"""
    errors, warnings, stats = [], [], {
        'type': None, 'entities': set(), 'relations': 0, 'attributes': 0}
    lines = text.splitlines()
    mode = None          # None / 'er' / 'class' / 'attr_block' / 'class_block'
    prev_mode = None     # 进入属性块之前的模式
    block_entity = None
    open_line = 0

    for idx, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or COMMENT.match(line):
            continue

        if mode is None:
            if HEAD_ER.match(line):
                mode, stats['type'] = 'er', 'erDiagram'
                rest = line[len('erDiagram'):].strip()
                if rest:
                    errors.append('第 %d 行: erDiagram 头部含多余内容 %r' % (idx, rest))
                continue
            if HEAD_CLASS.match(line):
                mode, stats['type'] = 'class', 'classDiagram'
                continue
            errors.append('第 %d 行: 缺少图类型声明（erDiagram / classDiagram）: %r'
                          % (idx, line[:60]))
            continue

        # ---- 属性块内部 ----
        if mode in ('attr_block', 'class_block'):
            if line == '}':
                mode, block_entity = prev_mode, None
                continue
            if mode == 'attr_block':
                if not ER_ATTR.match(line):
                    errors.append('第 %d 行: 属性行格式应为 "<类型> <名称> [PK|FK|UK]" : %r'
                                  % (idx, line[:60]))
                else:
                    stats['attributes'] += 1
            else:  # class_block: 属性/方法行，宽松校验
                if not CLASS_ATTR.match(line):
                    warnings.append('第 %d 行: 类成员行无法解析（宽松放行）: %r'
                                    % (idx, line[:60]))
                else:
                    stats['attributes'] += 1
            continue

        # ---- 属性块开始 ----
        if mode == 'class':
            m = re.match(r'^class\s+(?P<name>\S+)\s*\{\s*$', line)
            if m:
                block_entity, open_line = m.group('name'), idx
                prev_mode, mode = 'class', 'class_block'
                stats['entities'].add(block_entity)
                continue
        elif mode == 'er':
            m = re.match(r'^(?P<ent>\S+)\s*\{\s*$', line)
            if m:
                block_entity, open_line = m.group('ent'), idx
                prev_mode, mode = 'er', 'attr_block'
                stats['entities'].add(block_entity)
                continue

        # ---- 联系行 ----
        if mode == 'er':
            g = ER_REL.match(line)
            if g:
                stats['relations'] += 1
                stats['entities'].add(g.group('e1'))
                stats['entities'].add(g.group('e2'))
            else:
                errors.append('第 %d 行: erDiagram 联系行应形如 '
                              '"A ||--o{ B : 标签": %r' % (idx, line[:60]))
        elif mode == 'class':
            g = CLASS_INHERIT.match(line)
            if g:
                stats['relations'] += 1
                stats['entities'].add(g.group('sub'))
                stats['entities'].add(g.group('sup'))
            else:
                g = CLASS_REL.match(line)
                if g:
                    stats['relations'] += 1
                    stats['entities'].add(g.group('a'))
                    stats['entities'].add(g.group('b'))
                    for side in ('card_a', 'card_b'):
                        card = g.group(side)
                        if card and not card.startswith('"'):
                            warnings.append('第 %d 行: 多重度 %r 建议加引号，如 "0..*"'
                                            % (idx, card))
                elif re.match(r'^class\s+\S+$', line):
                    stats['entities'].add(line.split()[1])
                elif re.match(r'^<<[\w\s]+>>$', line):
                    pass  # 类构造型注记，如 <<enumeration>>
                else:
                    errors.append('第 %d 行: classDiagram 语句无法解析: %r'
                                  % (idx, line[:60]))

    if mode in ('attr_block', 'class_block'):
        errors.append('第 %d 行开始的属性块缺少闭合的 "}"' % open_line)
    if stats['type'] is None and not errors:
        errors.append('空文件：未发现任何图类型声明')
    if stats['type'] and not stats['entities'] and not errors:
        warnings.append('图中没有任何实体')
    if stats['type'] == 'erDiagram' and stats['relations'] == 0 and not errors:
        warnings.append('图中没有任何联系行——请检查是否漏画关系')
    return errors, warnings, stats


def read_input(path):
    """读取文件（utf-8-sig 兼容 BOM）或 stdin。"""
    if path == '-':
        return io.TextIOWrapper(sys.stdin.buffer, encoding='utf-8-sig',
                                errors='replace').read()
    with io.open(path, 'r', encoding='utf-8-sig', errors='replace') as f:
        return f.read()


SELFTEST = [
    # (名称, 内容, 应当通过?)
    ("erDiagram 基本联系", "erDiagram\n  CUSTOMER ||--o{ ORDER : places", True),
    ("erDiagram 属性块含 PK", """erDiagram
  STUDENT ||--o{ ENROLLMENT : 选修
  COURSE ||--o{ ENROLLMENT : 被选修
  ENROLLMENT {
    string student_id PK
    string course_id PK
    numeric grade
  }""", True),
    ("erDiagram 中文实体", "erDiagram\n  学生 }o--o{ 课程 : 选修", True),
    ("classDiagram 泛化+多重度", """classDiagram
  class Student {
    +studentId : string
  }
  Student "1" --> "0..*" Course : 选修
  Student <|-- GraduateStudent""", True),
    ("缺图头", "  CUSTOMER ||--o{ ORDER : places", False),
    ("联系符号错误", "erDiagram\n  CUSTOMER ||--xx{ ORDER : places", False),
    ("属性块未闭合", "erDiagram\n  ORDER {\n    int id PK", False),
    ("泛化符号写反", "classDiagram\n  Student >--| GraduateStudent", False),
    ("联系行缺标签冒号", "erDiagram\n  CUSTOMER ||--o{ ORDER", False),
    ("多重度未加引号(警告)", "classDiagram\n  Student 1 --> 0..* Course : 选修", True),
]


def selftest():
    failed = 0
    for name, text, should_pass in SELFTEST:
        errors, warnings, stats = check_mermaid(text)
        passed = not errors
        ok = (passed == should_pass)
        if not ok:
            failed += 1
        print('%s %s' % ('PASS' if ok else 'FAIL', name))
        if not ok:
            print('    期望: %s, 实际: %s' % (
                '通过' if should_pass else '报错',
                '通过' if passed else '; '.join(errors[:3])))
        elif warnings:
            print('    (含 %d 条警告: %s)' % (len(warnings), warnings[0]))
    print('自测: %d/%d 通过' % (len(SELFTEST) - failed, len(SELFTEST)))
    return 1 if failed else 0


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    if argv[0] == '--selftest':
        return selftest()
    try:
        text = read_input(argv[0])
    except (IOError, OSError) as exc:
        print('无法读取文件: %s' % exc)
        return 2

    errors, warnings, stats = check_mermaid(text)
    if stats['type']:
        print('图类型: %s | 实体: %d | 联系: %d | 属性: %d'
              % (stats['type'], len(stats['entities']),
                 stats['relations'], stats['attributes']))
    for w in warnings:
        print('警告: %s' % w)
    for e in errors:
        print('错误: %s' % e)
    if errors:
        print('校验失败：%d 个错误' % len(errors))
        return 1
    print('校验通过')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
