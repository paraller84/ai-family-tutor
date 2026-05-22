#!/usr/bin/env python3
"""design-audit.py — 家长端设计一致性审计脚本

检测所有 parent-side 模板的 CSS Token 一致性和 inline color 注册校验。
运行时：每次部署前 / CI / 每日 06:00 cron
"""

import glob
import re
import os
import sys

# V06 Design Tokens — 所有 parent 模板必须使用的色值
TOKENS = {
    'bg-page':        '#f0f7ff',
    'card-bg':        '#ffffff',
    'card-border':    '#dce8f5',
    'primary':        '#0284c7',
    'text-primary':   '#1e293b',
    'gold':           '#fbbf24',
    'ai-purple':      '#a78bfa',
}

ALLOWED_COLORS = set(TOKENS.values()) | {
    # Utility / neutral colors
    '#475569', '#64748b', '#94a3b8', '#334155',
    '#0f172a', '#1e293b',
    # Badge backgrounds
    '#dbeafe', '#dcfce7', '#fef3c7', '#fee2e2', '#f1f5f9',
    '#e2e8f0', '#f0f7ff', '#e8f1fa',
    # Button / interaction
    '#0369a1', '#dc2626', '#b91c1c',
    # Gradient anchors
    '#0ea5e9', '#38bdf8', '#d97706', '#16a34a', '#4ade80',
    '#3b82f6', '#1e40af', '#6b7280', '#065f46', '#93c5fd',
    '#b9d9f7', '#e0edf8', '#cbd5e1', '#eab308', '#fecaca',
    '#1e3a5f',
    # AI purple palette
    '#f3e8ff', '#faf5ff', '#d8b4fe', '#7c3aed', '#a78bfa',
    # Gold coin palette
    '#fde68a', '#92400e', '#a16207',
    # Status colors
    '#ea580c', '#16a34a', '#15803d', '#b45309',
    # Card shadows
    'rgba(2,132,199,0.06)', 'rgba(2,132,199,0.12)', 'rgba(2,132,199,0.14)',
    'rgba(2,132,199,0.2)', 'rgba(217,119,6,0.2)',
    # White
    '#fff', '#ffffff',
    '#f8fafc', '#f8fbff',
}

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSS_DIR = os.path.join(PROJECT_DIR, 'static', 'css')
TEMPLATE_DIRS = [
    os.path.join(PROJECT_DIR, 'templates', 'parent'),
    os.path.join(PROJECT_DIR, 'templates', 'parent', 'chinese'),
    os.path.join(PROJECT_DIR, 'templates', 'parent', 'vocab'),
    os.path.join(PROJECT_DIR, 'templates', 'parent', 'question_bank'),
]

pass_count = 0
warn_count = 0
error_count = 0


def warn(msg):
    global warn_count
    warn_count += 1
    print(f'  ⚠️  {msg}')


def error(msg):
    global error_count
    error_count += 1
    print(f'  ❌  {msg}')


def info(msg):
    global pass_count
    pass_count += 1
    print(f'  ✅  {msg}')


def audit_css():
    """Check CSS file contains all required tokens."""
    print('\n🔷 [D2-Layer] CSS Token 一致性检测')
    css_file = os.path.join(CSS_DIR, 'parent-theme.css')
    if not os.path.exists(css_file):
        error(f'{css_file} 不存在')
        return

    with open(css_file, 'r') as f:
        css = f.read()

    for token, expected in TOKENS.items():
        if expected in css:
            info(f'Token {token}={expected} 已存在')
        else:
            error(f'Token {token}={expected} 在 CSS 中缺失')

    # Check required CSS classes
    required_classes = [
        '.phone-frame', '.pf-status', '.pf-header', '.pf-body', '.pf-label',
        '.progress-bar', '.progress-fill',
        '.badge-blue', '.badge-green', '.badge-yellow', '.badge-red', '.badge-gray',
        '.tab-bar', '.tab-item',
        '.btn-primary', '.btn-sm',
        '@keyframes shake', '@keyframes shimmer', '.skeleton',
        '.spec-box',
    ]
    for cls in required_classes:
        if cls in css:
            info(f'CSS 类 {cls} 已定义')
        else:
            error(f'CSS 类 {cls} 缺失')


def audit_templates():
    """Check parent templates for inline color values and template structure."""
    print('\n🔷 [D2-Layer] 模板结构检测')

    all_templates = []
    for tdir in TEMPLATE_DIRS:
        if os.path.exists(tdir):
            all_templates.extend(glob.glob(os.path.join(tdir, '**', '*.html'), recursive=True))

    if not all_templates:
        error(f'未找到任何 parent 模板')
        return

    for tf in sorted(all_templates):
        rel_path = os.path.relpath(tf, PROJECT_DIR)
        with open(tf, 'r') as f:
            html = f.read()

        # Check extends and body_class
        if 'extends "base.html"' not in html:
            warn(f'{rel_path}: 缺少 extends "base.html"')
        if 'parent-theme' not in html:
            warn(f'{rel_path}: 缺少 body_class="parent-theme"')
        if 'parent-theme.css' not in html:
            warn(f'{rel_path}: 缺少 parent-theme.css 引用')

        # Check for unregistered inline hex colors
        hex_colors = re.findall(r'color\s*:\s*#[0-9a-fA-F]{6}', html)
        bg_colors = re.findall(r'background\s*:\s*#[0-9a-fA-F]{6}', html)
        border_colors = re.findall(r'border[^-]?\s*:\s*[^;]*#[0-9a-fA-F]{6}', html)

        all_inline_colors = set()
        for match_list in [hex_colors, bg_colors, border_colors]:
            for m in match_list:
                color = m.split(':')[1].strip()
                if '#' in color:
                    # Extract just the hex
                    hex_match = re.search(r'#[0-9a-fA-F]{6}', color)
                    if hex_match:
                        all_inline_colors.add(hex_match.group().lower())

        for color in sorted(all_inline_colors):
            if color not in ALLOWED_COLORS:
                warn(f'{rel_path}: 发现未注册颜色 {color}')

        info(f'{rel_path}: 结构完整')


def audit_routes():
    """Check key parent routes render without 500 errors."""
    print('\n🔷 [D3-Layer] 路由渲染检测')
    # We do a lightweight check via import
    try:
        sys.path.insert(0, PROJECT_DIR)
        from app import create_app
        app = create_app()
        with app.test_client() as c:
            c.post('/parent/login', data={'pin': '123456'}, follow_redirects=True)
            test_routes = [
                '/parent/dashboard',
                '/parent/students',
                '/parent/reports',
                '/parent/plans',
                '/parent/settings/1',
                '/parent/vocab/cn-write',
                '/parent/chinese/1/',
                '/parent/chinese/1/question-bank',
                '/parent/chinese/1/papers',
                '/parent/chinese/1/poem-text',
                '/parent/chinese/1/photo-import',
                '/parent/coin-overview',
                '/parent/chinese/1/content',
            ]
            for url in test_routes:
                r = c.get(url, follow_redirects=False)
                if r.status_code == 200:
                    info(f'GET {url} → 200')
                elif r.status_code in (302, 301):
                    info(f'GET {url} → {r.status_code} (redirect — check target)')
                else:
                    error(f'GET {url} → {r.status_code}')
    except Exception as e:
        error(f'路由渲染检测异常: {e}')


def main():
    print('=' * 60)
    print('  📐 家长端设计一致性审计 report')
    print('  ' + '-' * 40)
    audit_css()
    audit_templates()
    audit_routes()
    print()
    print('=' * 60)
    print(f'  结果: ✅ {pass_count} passed | ⚠️  {warn_count} warnings | ❌ {error_count} errors')
    print('=' * 60)
    return 0 if error_count == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
