# Cursor Skills

🎯 Cursor IDE 技能管理工具 - 批量安装和管理 Agent Skills

## 为什么需要这个工具？

Cursor 2.4+ 原生支持 [Agent Skills](https://docs.cursor.com/context/agent-skills) 标准，可以从 GitHub 导入技能。但在以下场景，你可能需要这个工具：

| 场景 | Cursor 原生 | cursor-skills |
|------|------------|---------------|
| 公开 GitHub 仓库 | ✅ 直接导入 | ✅ 支持 |
| 私有仓库 (SSH) | ❌ | ✅ 支持 |
| 批量安装多个源 | 逐个添加 | ✅ 一键安装 |
| 企业内部技能库 | ❌ | ✅ 支持 |
| 技能版本管理 | ❌ | ✅ Git 分支 |

## 特性

- 📦 **多源管理** - 支持 Git 仓库、软链接、本地目录
- 🔧 **扁平化安装** - 每个技能单独软链，Cursor 自动发现
- 🎨 **现代 CLI** - 基于 typer + rich 的美观命令行
- 🔄 **自动更新** - 支持 Git 源的批量更新
- ✨ **冲突处理** - 同名技能自动加前缀区分

## 安装

```bash
# 克隆仓库
git clone https://github.com/xxx/cursor-skills.git
cd cursor-skills

# 使用 uv 安装（推荐）
uv pip install -e .

# 设置环境变量（可选，添加到 ~/.zshrc）
export CURSOR_SKILLS_HOME=/path/to/cursor-skills
```

## 快速开始

### 1. 查看配置

```bash
cursor-skills init
```

显示配置目录和技能安装路径。

### 2. 添加技能源

```bash
# 添加 Git 仓库（会自动克隆）
cursor-skills source add superpowers \
  --type git \
  --repo https://github.com/obra/superpowers \
  --path skills

# 添加私有仓库
cursor-skills source add internal-skills \
  --type git \
  --repo ssh://git@github.com/your-org/skills.git \
  --path skills

# 添加本地目录
cursor-skills source add local --type local
```

### 3. 安装技能

```bash
# 安装所有技能到全局目录 (~/.cursor/skills/)
cursor-skills install

# 只安装特定源
cursor-skills install --source superpowers

# 只安装特定技能
cursor-skills install --skill brainstorming --skill tdd

# 安装到项目目录
cursor-skills install --target ~/projects/my-app
```

安装后，Cursor 会自动发现 `~/.cursor/skills/` 下的技能。

### 4. 查看状态

```bash
# 查看已安装的技能
cursor-skills status

# 列出所有可用技能
cursor-skills skill list
```

### 5. 更新和卸载

```bash
# 更新所有 Git 源
cursor-skills update

# 卸载技能
cursor-skills uninstall

# 只卸载特定源
cursor-skills uninstall --source superpowers
```

## 命令参考

### 主命令

| 命令 | 说明 |
|-----|------|
| `cursor-skills install` | 安装技能到 ~/.cursor/skills/ |
| `cursor-skills uninstall` | 卸载技能 |
| `cursor-skills status` | 查看已安装技能状态 |
| `cursor-skills init` | 查看/初始化配置 |
| `cursor-skills update` | 更新所有 Git 源 |

### 技能源管理 (source)

| 命令 | 说明 |
|-----|------|
| `cursor-skills source list` | 列出所有技能源 |
| `cursor-skills source add <name>` | 添加技能源 |
| `cursor-skills source remove <name>` | 移除技能源 |
| `cursor-skills source enable <name>` | 启用技能源 |
| `cursor-skills source disable <name>` | 禁用技能源 |
| `cursor-skills source update [name]` | 更新技能源 |

### 技能管理 (skill)

| 命令 | 说明 |
|-----|------|
| `cursor-skills skill list` | 列出所有技能 |
| `cursor-skills skill search <keyword>` | 搜索技能 |
| `cursor-skills skill info <name>` | 查看技能详情 |

## 目录结构

```
cursor-skills/                    # 本工具目录
├── sources.yaml                  # 技能源配置
├── sources/                      # 技能源存储
│   ├── superpowers/              # Git 克隆的仓库
│   │   └── skills/
│   │       ├── brainstorming/
│   │       └── tdd/
│   ├── anthropic-skills/         # 另一个 Git 仓库
│   │   └── skills/
│   │       └── pdf/
│   └── local/                    # 本地自定义技能
│       └── my-skill/
└── src/cursorSkills/             # CLI 源码

~/.cursor/skills/                 # Cursor 全局技能目录（按源分组）
├── superpowers/      → sources/superpowers/skills/
│   ├── brainstorming/
│   └── tdd/
├── anthropic-skills/ → sources/anthropic-skills/skills/
│   └── pdf/
└── local/            → sources/local/
    └── my-skill/
```

Cursor 会递归扫描 `~/.cursor/skills/` 下的所有目录，自动发现带有 `SKILL.md` 的技能。

## 配置文件

`sources.yaml` 示例：

```yaml
sources:
  # Git 仓库类型
  - name: superpowers
    type: git
    repo: https://github.com/obra/superpowers
    branch: main
    path: skills          # 仓库内技能目录
    enabled: true
    
  # 私有仓库
  - name: internal
    type: git
    repo: ssh://git@github.com/your-org/skills.git
    path: skills
    enabled: true
    
  # 本地目录类型
  - name: local
    type: local
    path: sources/local
    enabled: true

# 启用的技能（可选，默认全部启用）
enabledSkills:
  superpowers:
    - brainstorming
    - tdd
  internal:
    - all
```

## 创建自定义技能

1. 创建技能目录：

```bash
mkdir -p sources/local/my-skill
```

2. 创建 `SKILL.md` 文件：

```markdown
---
name: my-skill
description: 我的自定义技能，用于...
---

# My Skill

## 使用时机

- 当用户请求...

## 指令

1. **第一步**：...
2. **第二步**：...
```

3. 安装到全局目录：

```bash
cursor-skills install --source local
```

## 与 Cursor 原生导入的区别

- **Cursor 原生**：在 Settings → Rules → Remote Rule 添加 GitHub URL，适合公开仓库
- **cursor-skills**：命令行批量管理，适合私有仓库、企业内部技能库、多源管理

两者可以共存，Cursor 会从 `~/.cursor/skills/` 自动发现所有技能。

## 许可

MIT License
