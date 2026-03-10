#!/usr/bin/env python3
"""
敏感信息扫描器 - 扫描代码中的 API Key 和敏感信息
用法：
    python scripts/scan_secrets.py              # 扫描暂存区
    python scripts/scan_secrets.py --all        # 扫描所有文件
    python scripts/scan_secrets.py --file FILE  # 扫描单个文件
    python scripts/scan_secrets.py --history    # 扫描 git 历史
"""

import os
import re
import sys
import subprocess
import json
from pathlib import Path
from typing import List, Tuple, Optional

# 颜色输出
class Colors:
    RED = '\033[0;31m'
    GREEN = '\033[0;32m'
    YELLOW = '\033[1;33m'
    BLUE = '\033[0;34m'
    NC = '\033[0m'  # No Color


class SecretScanner:
    """敏感信息扫描器"""

    # API Key 模式列表
    SECRET_PATTERNS = [
        # DashScope / 阿里百炼
        (r'sk-[a-zA-Z0-9]{32,}', 'DashScope API Key'),
        (r'sk-[a-fA-F0-9]{32,}', 'Hex API Key'),

        # Anthropic
        (r'sk-ant-[a-zA-Z0-9_-]{20,}', 'Anthropic API Key'),
        (r'ANTHROPIC_API_KEY\s*=\s*["\'][a-zA-Z0-9_-]{20,}', 'Anthropic Key in Code'),

        # OpenAI
        (r'sk-[a-zA-Z0-9]{20,}', 'OpenAI-style API Key'),
        (r'OPENAI_API_KEY\s*=\s*["\'][a-zA-Z0-9_-]{20,}', 'OpenAI Key in Code'),

        # 通用 API Key
        (r'api[_\-]?key\s*[=:]\s*["\'][a-zA-Z0-9_\-]{16,}["\']', 'Generic API Key'),
        (r'apikey\s*[=:]\s*["\'][a-zA-Z0-9_\-]{16,}["\']', 'API Key (no separator)'),

        # 密码
        (r'password\s*[=:]\s*["\'][^"\']{8,}["\']', 'Hardcoded Password'),
        (r'passwd\s*[=:]\s*["\'][^"\']{8,}["\']', 'Hardcoded Password'),

        # Secret / Token
        (r'secret\s*[=:]\s*["\'][a-zA-Z0-9_\-]{16,}["\']', 'Hardcoded Secret'),
        (r'token\s*[=:]\s*["\'][a-zA-Z0-9_\-]{16,}["\']', 'Hardcoded Token'),

        # AWS
        (r'AKIA[0-9A-Z]{16}', 'AWS Access Key ID'),
        (r'aws[_\-]?secret[_\-]?access[_\-]?key\s*[=:]\s*["\']', 'AWS Secret Key'),

        # Google
        (r'AIza[0-9A-Za-z_\-]{35}', 'Google API Key'),

        # GitHub
        (r'ghp_[a-zA-Z0-9]{36}', 'GitHub Personal Access Token'),
        (r'gho_[a-zA-Z0-9]{36}', 'GitHub OAuth Token'),
        (r'ghu_[a-zA-Z0-9]{36}', 'GitHub User-to-Server Token'),
        (r'ghs_[a-zA-Z0-9]{36}', 'GitHub Server-to-Server Token'),

        # Private Keys
        (r'-----BEGIN (RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----', 'Private Key'),
        (r'-----BEGIN ENCRYPTED PRIVATE KEY-----', 'Encrypted Private Key'),

        # 数据库连接字符串
        (r'mongodb(\+srv)?://[^:]+:[^@]+@', 'MongoDB Connection String'),
        (r'mysql://[^:]+:[^@]+@', 'MySQL Connection String'),
        (r'postgresql://[^:]+:[^@]+@', 'PostgreSQL Connection String'),
        (r'redis://[^:]+:[^@]+@', 'Redis Connection String'),

        # JWT
        (r'eyJ[a-zA-Z0-9_-]*\.eyJ[a-zA-Z0-9_-]*\.[a-zA-Z0-9_-]*', 'JWT Token'),

        # 阿里云 AK/SK
        (r'LTAI[a-zA-Z0-9]{12,}', 'Alibaba Cloud AccessKey ID'),
    ]

    # 需要排除的文件（示例、测试等）
    SAFE_FILE_PATTERNS = [
        r'\.example$',
        r'\.sample$',
        r'\.template$',
        r'\.dist$',
        r'/test/',
        r'/tests/',
        r'/mock/',
        r'/fake/',
        r'/fixture/',
        r'\.test\.',
        r'\.spec\.',
        r'\.mock\.',
        r'/scripts/',  # 排除脚本目录本身
    ]

    # 需要排除的目录
    SAFE_DIRS = [
        '__pycache__',
        '.pytest_cache',
        'node_modules',
        '.venv',
        'venv',
        '.git',
        'build',
        'dist',
        '.eggs',
        '*.egg-info',
        'scripts',  # 排除脚本目录
    ]

    def __init__(self, verbose: bool = True):
        self.verbose = verbose
        self.safe_file_regex = [re.compile(p, re.IGNORECASE) for p in self.SAFE_FILE_PATTERNS]
        self.secret_regex = [(re.compile(p, re.IGNORECASE), name) for p, name in self.SECRET_PATTERNS]

    def is_safe_file(self, file_path: str) -> bool:
        """检查文件是否是安全的（示例文件、测试文件等）"""
        for pattern in self.safe_file_regex:
            if pattern.search(file_path):
                return True
        return False

    def is_safe_dir(self, file_path: str) -> bool:
        """检查文件是否在安全的目录中"""
        parts = file_path.split(os.sep)
        for part in parts:
            for safe_dir in self.SAFE_DIRS:
                if safe_dir.startswith('*'):
                    if part.endswith(safe_dir[1:]):
                        return True
                elif part == safe_dir:
                    return True
        return False

    def scan_content(self, content: str, file_path: str) -> List[Tuple[str, str]]:
        """扫描内容中的敏感信息"""
        findings = []

        # 对于 markdown 文件，排除代码块中的示例模式（通常是 xxxxx 或占位符）
        is_markdown = file_path.lower().endswith(('.md', '.markdown'))

        for pattern, name in self.secret_regex:
            matches = pattern.findall(content)
            if matches:
                # 去重
                for match in list(set(matches)):
                    # 跳过太短的匹配（可能是误报）
                    if len(match) < 20 and 'key' not in name.lower() and 'token' not in name.lower():
                        continue

                    # 对于 markdown 文件，跳过明显的示例/占位符模式
                    if is_markdown:
                        # 跳过包含连续 x 的占位符
                        if re.search(r'x{4,}', match, re.IGNORECASE):
                            continue
                        # 跳过包含 ^ 的占位符
                        if '^' in match:
                            continue
                        # 跳过包含 [xxx] 的占位符
                        if re.search(r'\[.*\]', match):
                            continue
                        # 跳过 Private Key 头的示例（没有实际 key 内容）
                        if 'PRIVATE KEY' in name and len(match) < 30:
                            continue
                        # 跳过 JWT 示例格式
                        if 'JWT' in name:
                            continue

                    findings.append((name, match[:50] + '...' if len(match) > 50 else match))

        return findings

    def scan_file(self, file_path: str) -> List[Tuple[str, str]]:
        """扫描单个文件"""
        if self.is_safe_dir(file_path):
            return []

        if self.is_safe_file(file_path):
            return []

        # 跳过 scripts 目录本身（包含扫描器和安全文档）
        if file_path.startswith('scripts/'):
            return []

        # 跳过二进制文件
        binary_extensions = ['.png', '.jpg', '.jpeg', '.gif', '.ico', '.pdf', '.xlsx', '.xls', '.pyc', '.so', '.dylib']
        if any(file_path.lower().endswith(ext) for ext in binary_extensions):
            return []

        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            return self.scan_content(content, file_path)
        except Exception as e:
            if self.verbose:
                print(f"  跳过无法读取的文件：{file_path}")
            return []

    def scan_staged(self) -> List[Tuple[str, str, str]]:
        """扫描暂存区文件"""
        findings = []

        try:
            result = subprocess.run(
                ['git', 'diff', '--cached', '--name-only', '--diff-filter=ACM'],
                capture_output=True,
                text=True,
                check=True
            )
            files = result.stdout.strip().split('\n')

            for file in files:
                if not file:
                    continue

                # 跳过 scripts 目录本身
                if file.startswith('scripts/'):
                    continue

                # 获取暂存区内容
                try:
                    content_result = subprocess.run(
                        ['git', 'show', f':{file}'],
                        capture_output=True,
                        text=True,
                        check=True
                    )
                    content = content_result.stdout

                    file_findings = self.scan_content(content, file)
                    for name, match in file_findings:
                        findings.append((file, name, match))
                except subprocess.CalledProcessError:
                    # 文件可能已被删除
                    pass

        except subprocess.CalledProcessError as e:
            print(f"Error getting staged files: {e}")

        return findings

    def scan_all_files(self) -> List[Tuple[str, str, str]]:
        """扫描工作目录所有文件"""
        findings = []
        root = Path('.')

        for file_path in root.rglob('*'):
            if file_path.is_file():
                file_findings = self.scan_file(str(file_path))
                for name, match in file_findings:
                    findings.append((str(file_path), name, match))

        return findings

    def scan_history(self, max_commits: int = 100) -> List[Tuple[str, str, str]]:
        """扫描 git 历史"""
        findings = []

        try:
            # 获取最近的 commit
            result = subprocess.run(
                ['git', 'log', f'-{max_commits}', '--pretty=format:%H'],
                capture_output=True,
                text=True,
                check=True
            )
            commits = result.stdout.strip().split('\n')

            for commit in commits:
                if not commit:
                    continue

                # 获取 commit 的 diff
                try:
                    diff_result = subprocess.run(
                        ['git', 'show', '-p', commit],
                        capture_output=True,
                        text=True,
                        check=True
                    )
                    diff = diff_result.stdout

                    diff_findings = self.scan_content(diff, f'commit:{commit[:8]}')
                    for name, match in diff_findings:
                        findings.append((f'commit:{commit[:8]}', name, match))
                except subprocess.CalledProcessError:
                    pass

        except subprocess.CalledProcessError as e:
            print(f"Error scanning history: {e}")

        return findings

    def print_findings(self, findings: List[Tuple[str, str, str]]) -> None:
        """打印扫描结果"""
        if not findings:
            print(f"{Colors.GREEN}✓ 未发现敏感信息{Colors.NC}")
            return

        print(f"\n{Colors.RED}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{Colors.NC}")
        print(f"{Colors.RED}✗ 发现 {len(findings)} 个潜在敏感信息{Colors.NC}")
        print(f"{Colors.RED}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{Colors.NC}\n")

        # 按文件分组
        by_file = {}
        for file, name, match in findings:
            if file not in by_file:
                by_file[file] = []
            by_file[file].append((name, match))

        for file, items in by_file.items():
            print(f"{Colors.YELLOW}文件：{file}{Colors.NC}")
            for name, match in items:
                print(f"  {Colors.RED}→ {name}{Colors.NC}: {match}")
            print()

    def run(self, mode: str = 'staged') -> int:
        """运行扫描"""
        print(f"{Colors.BLUE}🔒 敏感信息扫描器 [{mode}]{Colors.NC}\n")

        if mode == 'staged':
            findings = self.scan_staged()
        elif mode == 'all':
            findings = self.scan_all_files()
        elif mode == 'history':
            findings = self.scan_history()
        elif mode == 'file':
            if len(sys.argv) > 2:
                findings = self.scan_file(sys.argv[2])
                findings = [(sys.argv[2], n, m) for n, m in findings]
            else:
                print("Error: --file requires a file path")
                return 1
        else:
            print(f"Unknown mode: {mode}")
            return 1

        self.print_findings(findings)

        # 返回非零退出码如果有发现
        return 1 if findings else 0


def main():
    import argparse

    parser = argparse.ArgumentParser(description='敏感信息扫描器')
    parser.add_argument('--all', action='store_true', help='扫描所有文件')
    parser.add_argument('--history', action='store_true', help='扫描 git 历史')
    parser.add_argument('--file', type=str, help='扫描单个文件')
    parser.add_argument('--json', action='store_true', help='输出 JSON 格式')
    parser.add_argument('-q', '--quiet', action='store_true', help='静默模式')

    args = parser.parse_args()

    scanner = SecretScanner(verbose=not args.quiet)

    if args.all:
        mode = 'all'
    elif args.history:
        mode = 'history'
    elif args.file:
        mode = 'file'
    else:
        mode = 'staged'

    sys.exit(scanner.run(mode))


if __name__ == '__main__':
    main()
