# Lightning Code - 安全防护系统

## 🛡️ 多层防御架构

```
┌─────────────────────────────────────────────────────────────┐
│                    多层防御架构                              │
├─────────────────────────────────────────────────────────────┤
│  Layer 1: pre-commit hook  → 检查 staged 文件内容            │
│  Layer 2: pre-push hook    → 二次检查 + 扫描所有新 commit    │
│  Layer 3: Python 扫描器     → 深度扫描 API Key 和敏感信息     │
│  Layer 4: .gitignore       → 自动忽略敏感文件                │
└─────────────────────────────────────────────────────────────┘
```

## 📦 已安装的安全功能

### 1. pre-commit hook
位置：`.git/hooks/pre-commit`

功能：
- 使用 Python 扫描器检查暂存区文件
- 检测 API Key、密码、Token、PrivateKey 等
- 阻止提交 `.env`、`.pem`、`.key` 等敏感文件
- 检查隐私目录（`docs/plans/`、`.claude/*local*`）

### 2. pre-push hook
位置：`.git/hooks/pre-push`

功能：
- 推送前二次检查
- 扫描新 commit 中的敏感文件
- 确认 .gitignore 配置完整

### 3. Python 敏感信息扫描器
位置：`scripts/scan_secrets.py`

功能：
- 深度扫描代码中的敏感信息
- 支持多种 API Key 格式检测
- 可扫描工作区、暂存区、git 历史

### 4. .gitignore 配置
已自动忽略的文件类型：
```
.env
.env.*
docs/plans/
*.pem
*.key
*.p12
*.pfx
*.jks
credentials
*.log
*.xlsx
```

## 🔧 使用方法

### 安装安全配置
```bash
./scripts/setup-security.sh
```

### 手动扫描

```bash
# 扫描暂存区文件（pre-commit 自动执行）
python3 scripts/scan_secrets.py

# 扫描所有文件
python3 scripts/scan_secrets.py --all

# 扫描单个文件
python3 scripts/scan_secrets.py --file path/to/file

# 扫描 git 历史
python3 scripts/scan_secrets.py --history

# 静默模式（只输出结果）
python3 scripts/scan_secrets.py -q
```

### 正常提交流程
```bash
# 正常提交，hook 会自动检查
git add .
git commit -m "feat: add new feature"

# 如果检查失败，会看到：
# 🔒 Running security scan...
# ✗ 安全检查失败！发现敏感信息
# 解决方案:
#   1. 从暂存区移除敏感文件：git restore --staged <file>
#   2. 将文件加入 .gitignore
```

### 强制提交（不推荐）
```bash
# 仅在确认是误报时使用
git commit -m "fix: something" --no-verify
```

## 🚨 检测的敏感信息类型

| 类型 | 示例 |
|------|------|
| DashScope API Key | `sk-xxxxxxxx` |
| Anthropic API Key | `sk-ant-xxx` |
| OpenAI API Key | `sk-xxxxxxx` |
| AWS Access Key | `AKIAxxxxx` |
| Google API Key | `AIzaxxxxx` |
| GitHub Token | `ghp_xxxxx` |
| 私有 Key | `-----BEGIN PRIVATE KEY-----` |
| 数据库连接串 | `mongodb://user:pass@host` |
| JWT Token | `eyJxxxxx.eyJxxxxx.xxxxx` |
| 硬编码密码 | `password = "xxx"` |
| 阿里云 AK | `LTAIxxxxx` |

## 📝 误报处理

以下文件类型会自动被排除：
- `.example`、`.sample`、`.template` 结尾的文件
- `test/`、`tests/`、`mock/`、`fake/` 目录中的文件
- `.test.`、`.spec.` 结尾的测试文件

如果仍然遇到误报：
1. 确认文件是否应该被排除
2. 将文件模式添加到 `scripts/scan_secrets.py` 的 `SAFE_FILE_PATTERNS`
3. 或使用 `--no-verify` 强制提交（不推荐）

## 🔐 最佳实践

1. **永远不要提交 `.env` 文件**
   - 使用 `.env.example` 作为模板
   - 将真实配置放在 `~/.env` 中

2. **使用环境变量**
   ```python
   import os
   API_KEY = os.environ.get("API_KEY")
   ```

3. **定期扫描历史**
   ```bash
   # 每月检查一次 git 历史
   python3 scripts/scan_secrets.py --history
   ```

4. **如果意外提交了敏感信息**
   ```bash
   # 1. 立即重置 API Key
   # 2. 清理 git 历史
   git filter-branch --force --index-filter \
     'git rm --cached --ignore-unmatch path/to/secret/file' \
     --prune-empty --tag-name-filter cat -- --all
   git push origin --force
   ```

## 🛠️ 故障排除

### Q: pre-commit hook 没有运行？
```bash
# 检查 hook 是否有执行权限
chmod +x .git/hooks/pre-commit

# 检查是否是符号链接到项目外
ls -la .git/hooks/pre-commit
```

### Q: 扫描器报错？
```bash
# 确保 Python 3 可用
python3 --version

# 检查扫描器语法
python3 -m py_compile scripts/scan_secrets.py
```

### Q: 如何禁用安全检查？
```bash
# 临时禁用 pre-commit
git commit -m "message" --no-verify

# 永久禁用（不推荐）
rm .git/hooks/pre-commit
rm .git/hooks/pre-push
```

## 📚 参考资料

- [Git Hooks 官方文档](https://git-scm.com/docs/githooks)
- [Git Filter Repo](https://github.com/newren/git-filter-repo)
- [GitHub 敏感信息移除指南](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository)
