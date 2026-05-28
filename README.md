# PowerExp

批量 SSH 操作与本地 EXP 载荷数据库管理工具，提供彩色 TUI 交互界面。

## 功能

- **多目标 SSH 管理**：批量命令执行、文件上传
- **端口自动检测**：自动检测目标 SSH 端口，未开放的跳过并提示
- **彩色 TUI 界面**：目标管理、载荷浏览、任务执行、结果查看
- **本地载荷数据库**：存储和管理 EXP 载荷，支持参数模板替换
- **执行历史记录**：所有任务执行记录可追溯

## 安装

```bash
git clone <repo-url>
cd powerexp
pip install -r requirements.txt
```

## 使用

```bash
python -m powerexp
```

### 依赖

- Python 3.8+
- paramiko >= 3.0.0
- rich >= 13.0.0
- prompt-toolkit >= 3.0.0

## 菜单导航

| 菜单 | 说明 |
|------|------|
| 目标管理 | 添加/删除/查看目标主机（IP:端口 + 认证信息） |
| 载荷数据库 | 浏览/搜索/查看内置 EXP 载荷 |
| 执行任务 | 选择目标 → 选择载荷或命令 → 执行 → 查看结果 |
| 执行历史 | 查看历史任务执行记录 |

## 操作示例

1. 在「目标管理」中添加目标（如 `192.168.1.100:22`）
2. 在「载荷数据库」中浏览可用载荷
3. 在「执行任务」中选择目标 → 选择载荷「Linux 信息收集」→ 执行
4. 在「执行结果」中查看每台主机的命令输出

## 安全提示

> ⚠ **警告**：本工具仅用于**授权的安全测试**和**教育目的**。

- 密码使用 **Base64 编码** 存储（仅提供基本混淆，**非安全加密**）
- **生产环境建议**：替换 `database.py` 中的 `_encrypt_password` 和 `_decrypt_password` 函数，使用 AES-GCM 或系统 keyring 服务
- 默认携带的演示载荷仅用于功能展示，请勿用于非法用途

## 项目结构

```
powerexp/
├── __init__.py        # 包初始化
├── __main__.py        # 程序入口
├── exceptions.py      # 自定义异常
├── utils.py           # 辅助函数（端口检测等）
├── database.py        # SQLite 数据库模块
├── ssh_manager.py     # SSH 批量操作模块
├── controller.py      # 后端控制/胶水层
├── tui.py             # 彩色 TUI 交互模块
requirements.txt
README.md
```

## 自定义载荷

载荷支持参数模板替换，自动将 `{参数名}` 替换为用户输入的值。

示例载荷参数字段 (`params_schema`)：

```json
[
    {"name": "RHOST", "label": "目标 IP", "default": "{host}"},
    {"name": "RPORT", "label": "Redis 端口", "default": "6379"}
]
```

特殊标记 `__FILE_UPLOAD__` 表示该载荷为文件上传模式。
