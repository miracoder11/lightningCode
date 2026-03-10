#!/bin/bash
#
# 安装 Git Hooks 和安全配置
# 用法：./scripts/setup-security.sh
#

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}╔════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║   Lightning Code - 安全配置安装程序                ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════════╝${NC}"
echo ""

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
HOOKS_DIR="$PROJECT_ROOT/.git/hooks"
SCRIPTS_DIR="$PROJECT_ROOT/scripts"

# 检查是否在 git 仓库中
if [ ! -d "$PROJECT_ROOT/.git" ]; then
    echo -e "${RED}✗ 错误：当前目录不是 git 仓库${NC}"
    exit 1
fi

echo -e "${BLUE}→ 项目根目录：$PROJECT_ROOT${NC}"
echo ""

# =============================================================================
# Step 1: 安装 pre-commit hook
# =============================================================================
echo -e "${BLUE}→ Step 1/4: 安装 pre-commit hook...${NC}"

if [ -f "$HOOKS_DIR/pre-commit" ]; then
    echo "  pre-commit hook 已存在"
else
    # 创建 pre-commit hook
    cat > "$HOOKS_DIR/pre-commit" << 'HOOK_EOF'
#!/bin/bash
#
# Pre-commit hook - 严格级敏感信息检查
# 使用 Python 扫描器进行深度检查 + Bash 快速检查
#

set -e

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}🔒 Running security scan...${NC}"

# 获取暂存区文件列表
FILES=$(git diff --cached --name-only --diff-filter=ACM)

if [ -z "$FILES" ]; then
    echo -e "${GREEN}✓ No files to check${NC}"
    exit 0
fi

ERRORS=0

# =============================================================================
# Layer 1: 使用 Python 扫描器进行深度检查
# =============================================================================
if [ -f "scripts/scan_secrets.py" ]; then
    echo -e "${BLUE}→ Running Python secret scanner...${NC}"
    if ! python3 scripts/scan_secrets.py 2>/dev/null; then
        echo ""
        echo -e "${RED}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
        echo -e "${RED}✗ 安全检查失败！发现敏感信息${NC}"
        echo -e "${RED}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
        echo ""
        echo "解决方案:"
        echo "  1. 从暂存区移除敏感文件：git restore --staged <file>"
        echo "  2. 将文件加入 .gitignore"
        echo "  3. 如果是误报，使用 --no-verify 强制提交（不推荐）"
        echo ""
        exit 1
    fi
    echo -e "${GREEN}✓ Python scanner passed${NC}"
else
    echo -e "${YELLOW}⚠ Python scanner not found, using bash fallback${NC}"
fi

echo ""

# =============================================================================
# Layer 2: 检查禁止提交的文件
# =============================================================================
echo -e "${BLUE}→ Checking forbidden files...${NC}"

check_forbidden_files() {
    local file="$1"
    local basename=$(basename "$file")

    # 绝对禁止的文件
    local forbidden_patterns=(
        "^\.env$"
        "^\.env\..*$"
        "\.pem$"
        "\.key$"
        "\.p12$"
        "\.pfx$"
        "\.jks$"
        "^credentials$"
        "^secrets$"
        "^\.secrets$"
        "^\.DS_Store$"
    )

    for pattern in "${forbidden_patterns[@]}"; do
        if echo "$basename" | grep -qiE "$pattern" 2>/dev/null; then
            echo -e "${RED}✗ 禁止提交的文件：$file${NC}"
            return 1
        fi
    done

    return 0
}

for file in $FILES; do
    [[ ! -e "$file" ]] && continue

    if ! check_forbidden_files "$file"; then
        ((ERRORS++)) || true
        continue
    fi

    # 检查隐私目录
    dirname=$(dirname "$file")
    basename=$(basename "$file")
    if [[ "$dirname" == *"docs/plans"* ]]; then
        echo -e "${YELLOW}⚠ 隐私目录文件：$file${NC}"
        echo "  docs/plans/ 已在 .gitignore 中，请确认是否要提交"
        ((ERRORS++)) || true
    fi

    if [[ "$dirname" == *".claude"* && "$basename" == *"local"* ]]; then
        echo -e "${YELLOW}⚠ 本地配置文件：$file${NC}"
        echo "  本地配置文件不应提交"
        ((ERRORS++)) || true
    fi
done

echo ""

# =============================================================================
# 输出结果
# =============================================================================
if [ $ERRORS -gt 0 ]; then
    echo -e "${RED}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo -e "${RED}✗ 安全检查失败！发现 $ERRORS 个问题${NC}"
    echo -e "${RED}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo ""
    echo "解决方案:"
    echo "  1. 从暂存区移除敏感文件：git restore --staged <file>"
    echo "  2. 将文件加入 .gitignore"
    echo "  3. 如果是误报，使用 --no-verify 强制提交（不推荐）"
    echo ""
    exit 1
fi

echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}✓ 安全检查通过${NC}"
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
exit 0
HOOK_EOF
    chmod +x "$HOOKS_DIR/pre-commit"
    echo -e "${GREEN}  ✓ pre-commit hook 已安装${NC}"
fi

# =============================================================================
# Step 2: 安装 pre-push hook
# =============================================================================
echo -e "${BLUE}→ Step 2/4: 安装 pre-push hook...${NC}"

if [ -f "$HOOKS_DIR/pre-push" ]; then
    echo "  pre-push hook 已存在"
else
    cat > "$HOOKS_DIR/pre-push" << 'HOOK_EOF'
#!/bin/bash
#
# Pre-push hook - 最后一道防线
# 在推送到远程之前进行最终检查
#

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo "🔒 Running pre-push security scan..."

REMOTE=$1
URL=$2

if [ -z "$REMOTE" ]; then
    REMOTE="origin"
fi

echo "Pushing to: $REMOTE ($URL)"
echo ""

# 检查 1: 扫描即将推送的所有 commit
check_new_commits() {
    echo "检查新 commit..."

    local local_head=$(git rev-parse HEAD)
    local remote_ref=$(git rev-parse --abbrev-ref ${REMOTE}/HEAD 2>/dev/null || echo "main")

    echo "  本地 HEAD: $local_head"
    echo "  远程分支：$remote_ref"
    echo ""

    local has_sensitive=0

    # 检查 docs/plans/ 目录
    local plans_files=$(git log ${REMOTE}/${remote_ref}..${local_head} --name-only --pretty=format: | grep -E "^docs/plans/" | head -5)
    if [ -n "$plans_files" ]; then
        echo -e "${RED}✗ 发现隐私目录文件:${NC}"
        echo "$plans_files"
        has_sensitive=1
    fi

    # 检查 .env 文件
    local env_files=$(git log ${REMOTE}/${remote_ref}..${local_head} --name-only --pretty=format: | grep -E "^\.env" | head -5)
    if [ -n "$env_files" ]; then
        echo -e "${RED}✗ 发现 .env 文件:${NC}"
        echo "$env_files"
        has_sensitive=1
    fi

    # 检查是否有 API Key 泄露
    if git log ${REMOTE}/${remote_ref}..${local_head} -p 2>/dev/null | \
       grep -qE 'sk-[a-zA-Z0-9]{20,}|api[_-]?key\s*[=:]\s*["\x27][a-zA-Z0-9_-]{16,}'; then
        echo -e "${RED}✗ 发现可能的 API Key!${NC}"
        has_sensitive=1
    fi

    return $has_sensitive
}

# 检查 2: 确认 .gitignore 正确配置
check_gitignore() {
    echo "检查 .gitignore 配置..."

    if [ ! -f ".gitignore" ]; then
        echo -e "${YELLOW}⚠ 警告：项目没有 .gitignore 文件${NC}"
        return 0
    fi

    local required_ignores=(".env" ".env.*" "*.pem" "*.key" "docs/plans/")
    local missing=0

    for pattern in "${required_ignores[@]}"; do
        if ! grep -q "^$pattern$" .gitignore 2>/dev/null; then
            echo -e "${YELLOW}⚠ .gitignore 缺少：$pattern${NC}"
            ((missing++)) || true
        fi
    done

    if [ $missing -gt 0 ]; then
        echo -e "${YELLOW}  建议运行：./scripts/setup-security.sh${NC}"
    fi

    return 0
}

# 检查 3: 确认 pre-commit hook 存在
check_hooks() {
    echo "检查 git hooks..."

    if [ ! -x ".git/hooks/pre-commit" ]; then
        echo -e "${YELLOW}⚠ 警告：pre-commit hook 不存在或未启用${NC}"
        echo "  建议运行：./scripts/setup-security.sh"
    else
        echo -e "${GREEN}✓ pre-commit hook 已启用${NC}"
    fi

    return 0
}

# 主流程
ERRORS=0

check_new_commits || ((ERRORS++)) || true
echo ""
check_gitignore
echo ""
check_hooks
echo ""

if [ $ERRORS -gt 0 ]; then
    echo -e "${RED}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo -e "${RED}✗ Pre-push 检查失败！${NC}"
    echo -e "${RED}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo ""
    echo "推送已阻止。请修复上述问题后再推送。"
    echo ""
    echo "如需强制推送（不推荐），使用：git push --no-verify"
    echo ""
    exit 1
fi

echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}✓ Pre-push 检查通过${NC}"
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
exit 0
HOOK_EOF
    chmod +x "$HOOKS_DIR/pre-push"
    echo -e "${GREEN}  ✓ pre-push hook 已安装${NC}"
fi

# =============================================================================
# Step 3: 确认敏感文件扫描器存在
# =============================================================================
echo -e "${BLUE}→ Step 3/4: 检查敏感信息扫描器...${NC}"

if [ -f "$SCRIPTS_DIR/scan_secrets.py" ]; then
    echo -e "${GREEN}  ✓ scan_secrets.py 已存在${NC}"
else
    echo -e "${YELLOW}  ⚠ scan_secrets.py 不存在${NC}"
    echo "  请确保 scripts/scan_secrets.py 文件存在"
fi

# =============================================================================
# Step 4: 验证 .gitignore 配置
# =============================================================================
echo -e "${BLUE}→ Step 4/4: 验证 .gitignore 配置...${NC}"

if [ ! -f "$PROJECT_ROOT/.gitignore" ]; then
    echo -e "${RED}  ✗ .gitignore 文件不存在!${NC}"
    exit 1
fi

# 检查必要的忽略规则
required_patterns=(
    ".env"
    ".env.*"
    "docs/plans/"
    "*.pem"
    "*.key"
    "*.log"
)

missing=0
for pattern in "${required_patterns[@]}"; do
    if ! grep -q "^$pattern" "$PROJECT_ROOT/.gitignore" 2>/dev/null; then
        echo -e "${YELLOW}  ⚠ .gitignore 缺少：$pattern${NC}"
        ((missing++)) || true
    fi
done

if [ $missing -eq 0 ]; then
    echo -e "${GREEN}  ✓ .gitignore 配置完整${NC}"
else
    echo -e "${YELLOW}  建议手动添加上述规则到 .gitignore${NC}"
fi

# =============================================================================
# 完成
# =============================================================================
echo ""
echo -e "${GREEN}╔════════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║   ✓ 安全配置安装完成！                             ║${NC}"
echo -e "${GREEN}╚════════════════════════════════════════════════════╝${NC}"
echo ""
echo "已安装的安全功能:"
echo "  ✓ pre-commit hook  - 提交前检查敏感信息"
echo "  ✓ pre-push hook    - 推送前二次检查"
echo "  ✓ scan_secrets.py  - Python 敏感信息扫描器"
echo ""
echo "使用方法:"
echo "  正常提交代码即可，hook 会自动运行安全检查"
echo "  如需手动扫描：python3 scripts/scan_secrets.py"
echo "  如需扫描历史：python3 scripts/scan_secrets.py --history"
echo ""
echo -e "${YELLOW}注意：${NC}"
echo "  - 如确需提交敏感文件（不推荐），使用 --no-verify 参数"
echo "  - 定期运行 scan_secrets.py --history 检查历史"
echo ""
