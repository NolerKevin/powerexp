"""彩色 TUI 交互模块

使用 rich + prompt_toolkit 实现终端彩色交互界面。
"""

import json
import logging
import os
import sys
import threading
import time
from typing import Optional, Callable

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.layout import Layout
from rich.live import Live
from rich.text import Text
from rich.columns import Columns
from rich.syntax import Syntax
from rich import box
from rich.prompt import Prompt, Confirm
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from prompt_toolkit import prompt as pt_prompt
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.keys import Keys
from prompt_toolkit.formatted_text import ANSI
from prompt_toolkit.shortcuts import checkboxlist_dialog, yes_no_dialog
from prompt_toolkit.styles import Style as PtStyle

from .controller import Controller
from .exceptions import PowerexpError

logger = logging.getLogger(__name__)

# Rich 全局控制台
console = Console()

# 主题颜色
THEME = {
    "primary": "cyan",
    "success": "green",
    "error": "red",
    "warning": "yellow",
    "info": "blue",
    "muted": "grey62",
    "highlight": "magenta",
}


class TUIApp:
    """主 TUI 应用"""

    def __init__(self, controller: Optional[Controller] = None):
        self.controller = controller or Controller()
        self._running = True

    # ==================== 辅助方法 ====================

    def _clear(self):
        """清屏"""
        console.clear()

    def _print_header(self, title: str):
        """打印头部标题"""
        console.print()
        console.print(
            f"[bold {THEME['primary']}]╔══════════════════════════════════════╗[/]"
        )
        console.print(
            f"[bold {THEME['primary']}]║        PowerExp  v0.1.0              ║[/]"
        )
        console.print(
            f"[bold {THEME['primary']}]╚══════════════════════════════════════╝[/]"
        )
        console.print(f"\n[bold {THEME['primary']}]  {title}[/]")
        console.print(f"[{THEME['muted']}]  {'─' * 50}[/]")
        console.print()

    def _footer(self, back_msg: str = "ESC 返回   Q 退出"):
        """打印底部提示"""
        console.print(f"\n[{THEME['muted']}]{back_msg}[/]")

    def _wait_key(self):
        """等待用户按键"""
        console.print(f"\n[{THEME['muted']}]按 Enter 继续...[/]", end="")
        try:
            pt_prompt("", key_bindings=None).strip()
        except (EOFError, KeyboardInterrupt):
            pass

    def _show_error(self, msg: str):
        """显示错误消息"""
        console.print(f"\n[{THEME['error']}]✗ 错误: {msg}[/]")

    def _show_success(self, msg: str):
        """显示成功消息"""
        console.print(f"\n[{THEME['success']}]✓ {msg}[/]")

    def _show_warning(self, msg: str):
        """显示警告消息"""
        console.print(f"\n[{THEME['warning']}]⚠ {msg}[/]")

    def _show_info(self, msg: str):
        """显示信息消息"""
        console.print(f"\n[{THEME['info']}]ℹ {msg}[/]")

    def run(self):
        """启动主循环"""
        while self._running:
            self._show_main_menu()

    # ==================== 主菜单 ====================

    def _show_main_menu(self):
        """主菜单视图"""
        self._clear()
        self._print_header("主菜单")

        menu_items = [
            ("1", "目标管理", "添加/删除/查看目标主机"),
            ("2", "载荷数据库", "浏览/搜索/管理 EXP 载荷"),
            ("3", "执行任务", "选择目标和载荷执行任务"),
            ("4", "执行历史", "查看历史执行记录"),
            ("5", "关于 & 帮助", "显示使用说明和安全提示"),
            ("q", "退出程序", ""),
        ]

        table = Table(box=box.SIMPLE, border_style=THEME["muted"])
        table.add_column("选项", style=THEME["primary"], width=6)
        table.add_column("功能", style="bold", width=18)
        table.add_column("说明", style=THEME["muted"])
        for key, name, desc in menu_items:
            table.add_row(key, name, desc)

        console.print(table)
        console.print()

        choice = Prompt.ask(
            f"[{THEME['primary']}]请选择[/]",
            choices=["1", "2", "3", "4", "5", "q"],
            default="1",
        )

        if choice == "1":
            self._show_target_menu()
        elif choice == "2":
            self._show_payload_menu()
        elif choice == "3":
            self._show_execution_view()
        elif choice == "4":
            self._show_history_view()
        elif choice == "5":
            self._show_about()
        elif choice == "q":
            self._running = False
            console.print(f"\n[{THEME['success']}]再见！[/]")

    # ==================== 目标管理 ====================

    def _show_target_menu(self):
        """目标管理视图"""
        while True:
            self._clear()
            self._print_header("目标管理")

            targets = self.controller.get_targets()

            if targets:
                table = Table(
                    title=f"目标列表 ({len(targets)})",
                    box=box.ROUNDED,
                    border_style=THEME["primary"],
                    title_style=f"bold {THEME['primary']}",
                )
                table.add_column("ID", style=THEME["muted"], width=4)
                table.add_column("Host", style="bold", width=18)
                table.add_column("Port", width=6)
                table.add_column("Username", width=12)
                table.add_column("Auth", width=8)
                table.add_column("添加时间", width=16)

                for t in targets:
                    auth_method = "password" if t.get("password") else ("key" if t.get("key_path") else "none")
                    table.add_row(
                        str(t["id"]),
                        t["host"],
                        str(t["port"]),
                        t["username"],
                        auth_method,
                        t.get("created_at", "")[:16],
                    )
                console.print(table)
            else:
                console.print(f"[{THEME['warning']}]暂无目标主机，请添加。[/]")

            console.print()
            console.print(f"[bold {THEME['primary']}]操作:[/]")
            console.print(f"  [bold]a[/] 添加目标    [bold]d[/] 删除目标    [{THEME['muted']}]q 返回[/]")

            choice = Prompt.ask(
                f"[{THEME['primary']}]选择操作[/]",
                choices=["a", "d", "q"],
                default="q",
            )

            if choice == "a":
                self._add_target()
            elif choice == "d":
                self._delete_target()
            elif choice == "q":
                break

    def _add_target(self):
        """添加目标"""
        self._clear()
        self._print_header("添加目标")

        console.print(f"[{THEME['muted']}]格式: IP:Port 或 域名, 留空则使用默认值[/]")
        console.print()

        host = Prompt.ask("[bold]目标 IP/域名[/]")
        if not host:
            self._show_error("目标地址不能为空")
            self._wait_key()
            return

        port_str = Prompt.ask("[bold]SSH 端口[/]", default="22")
        port = int(port_str) if port_str.isdigit() else 22

        username = Prompt.ask("[bold]用户名[/]", default="root")

        auth_choice = Prompt.ask(
            "[bold]认证方式[/]",
            choices=["password", "key", "none"],
            default="password",
        )

        password = ""
        key_path = ""
        if auth_choice == "password":
            password = pt_prompt("密码: ", is_password=True)
        elif auth_choice == "key":
            key_path = Prompt.ask("[bold]密钥文件路径[/]")

        try:
            tid = self.controller.add_target(host, port, username, password, key_path)
            self._show_success(f"目标添加成功 (ID: {tid})")
        except Exception as e:
            self._show_error(str(e))

        self._wait_key()

    def _delete_target(self):
        """删除目标"""
        tid_str = Prompt.ask("[bold]要删除的目标 ID[/]")
        if not tid_str.isdigit():
            self._show_error("请输入有效的数字 ID")
            self._wait_key()
            return

        tid = int(tid_str)
        confirm = Confirm.ask(f"确定删除目标 ID={tid}？", default=False)
        if confirm:
            if self.controller.delete_target(tid):
                self._show_success(f"目标 {tid} 已删除")
            else:
                self._show_error(f"目标 {tid} 不存在")
        self._wait_key()

    # ==================== 载荷数据库 ====================

    def _show_payload_menu(self):
        """载荷数据库视图"""
        while True:
            self._clear()
            self._print_header("载荷数据库")

            keyword = Prompt.ask(
                f"[{THEME['primary']}]搜索关键字（留空显示全部）[/]",
                default="",
            )

            payloads = self.controller.get_payloads(keyword)

            if payloads:
                table = Table(
                    title=f"载荷列表 ({len(payloads)})",
                    box=box.ROUNDED,
                    border_style=THEME["primary"],
                    title_style=f"bold {THEME['primary']}",
                )
                table.add_column("ID", style=THEME["muted"], width=4)
                table.add_column("名称", style="bold", width=24)
                table.add_column("类别", width=10)
                table.add_column("适用指纹", width=20)
                table.add_column("创建时间", width=16)

                for p in payloads:
                    table.add_row(
                        str(p["id"]),
                        p["name"],
                        p["category"],
                        p.get("fingerprint", "")[:18],
                        p.get("created_at", "")[:16],
                    )
                console.print(table)
            else:
                console.print(f"[{THEME['warning']}]未找到匹配的载荷。[/]")

            console.print()
            console.print(f"[bold {THEME['primary']}]操作:[/]")
            console.print(
                f"  [bold]v <id>[/] 查看详情    "
                f"[bold]d <id>[/] 删除    "
                f"[{THEME['muted']}]q 返回[/]"
            )

            choice = Prompt.ask(
                f"[{THEME['primary']}]选择操作[/]",
                default="q",
            )

            if choice.startswith("v "):
                try:
                    pid = int(choice[2:].strip())
                    self._view_payload(pid)
                except (ValueError, IndexError):
                    self._show_error("格式: v <ID>")
                self._wait_key()
            elif choice.startswith("d "):
                try:
                    pid = int(choice[2:].strip())
                    if Confirm.ask(f"确定删除载荷 ID={pid}？", default=False):
                        if self.controller.delete_payload(pid):
                            self._show_success("已删除")
                        else:
                            self._show_error("删除失败")
                except (ValueError, IndexError):
                    self._show_error("格式: d <ID>")
                self._wait_key()
            elif choice == "q":
                break

    def _view_payload(self, payload_id: int):
        """查看载荷详情"""
        p = self.controller.get_payload(payload_id)
        if p is None:
            self._show_error("载荷不存在")
            return

        self._clear()
        self._print_header(f"载荷详情: {p['name']}")

        console.print(Panel(
            f"[bold]名称:[/] {p['name']}\n"
            f"[bold]类别:[/] {p['category']}\n"
            f"[bold]适用指纹:[/] {p.get('fingerprint', 'N/A')}\n"
            f"[bold]描述:[/] {p.get('description', 'N/A')}\n"
            f"[bold]创建时间:[/] {p.get('created_at', 'N/A')}",
            title="基本信息",
            border_style=THEME["info"],
        ))

        console.print()
        console.print(f"[bold {THEME['primary']}]载荷内容:[/]")

        script = p.get("script_content", "")
        try:
            syntax = Syntax(script, "bash", theme="monokai", line_numbers=True)
            console.print(Panel(syntax, border_style=THEME["muted"]))
        except Exception:
            console.print(Panel(script, border_style=THEME["muted"]))

        console.print()
        params_raw = p.get("params_schema", "[]")
        try:
            params = json.loads(params_raw)
            if params:
                param_table = Table(box=box.SIMPLE, border_style=THEME["muted"])
                param_table.add_column("参数名", style="bold yellow")
                param_table.add_column("说明", style=THEME["info"])
                param_table.add_column("默认值", style=THEME["muted"])
                for pr in params:
                    param_table.add_row(
                        pr.get("name", ""),
                        pr.get("label", ""),
                        pr.get("default", ""),
                    )
                console.print(Panel(param_table, title="参数说明", border_style=THEME["primary"]))
        except json.JSONDecodeError:
            pass

    # ==================== 执行任务 ====================

    def _show_execution_view(self):
        """执行任务视图"""
        self._clear()
        self._print_header("执行任务")

        # 第一步：选择目标
        targets = self.controller.get_targets()
        if not targets:
            self._show_warning("请先添加目标主机")
            self._wait_key()
            return

        console.print(f"[bold {THEME['primary']}]步骤 1: 选择目标主机[/]")
        console.print(f"[{THEME['muted']}]输入以逗号分隔的 ID 列表，例如: 1,2,3[/]")

        target_table = Table(box=box.SIMPLE, border_style=THEME["muted"])
        target_table.add_column("ID", style=THEME["muted"], width=4)
        target_table.add_column("Host", style="bold", width=18)
        target_table.add_column("Port", width=6)
        target_table.add_column("Username", width=12)
        for t in targets:
            target_table.add_row(str(t["id"]), t["host"], str(t["port"]), t["username"])

        console.print(target_table)

        selected = Prompt.ask("[bold]选择目标 ID[/]").strip()
        try:
            target_ids = [int(x.strip()) for x in selected.split(",") if x.strip().isdigit()]
        except ValueError:
            self._show_error("无效的 ID")
            self._wait_key()
            return

        if not target_ids:
            self._show_error("请至少选择一个目标")
            self._wait_key()
            return

        # 第二步：选择执行方式
        self._clear()
        self._print_header("执行任务")
        console.print(f"[bold {THEME['success']}]已选择 {len(target_ids)} 个目标[/]")
        console.print()

        console.print(f"[bold {THEME['primary']}]步骤 2: 选择执行方式[/]")
        exec_mode = Prompt.ask(
            "方式",
            choices=["payload", "command", "upload"],
            default="command",
        )

        result_data = None

        if exec_mode == "payload":
            result_data = self._exec_payload_mode(target_ids)
        elif exec_mode == "command":
            result_data = self._exec_command_mode(target_ids)
        elif exec_mode == "upload":
            result_data = self._exec_upload_mode(target_ids)

        if result_data:
            self._show_result_view(result_data)

    def _exec_payload_mode(self, target_ids: list[int]) -> Optional[dict]:
        """载荷执行模式"""
        payloads = self.controller.get_payloads()
        if not payloads:
            self._show_error("载荷数据库为空")
            self._wait_key()
            return None

        pl_table = Table(box=box.SIMPLE, border_style=THEME["muted"])
        pl_table.add_column("ID", style=THEME["muted"], width=4)
        pl_table.add_column("名称", style="bold", width=24)
        pl_table.add_column("类别", width=10)
        for p in payloads:
            pl_table.add_column(str(p["id"]))  # trick
            pl_table.add_row(str(p["id"]), p["name"], p["category"])

        # rebuild table properly
        pl_table = Table(box=box.SIMPLE, border_style=THEME["muted"])
        pl_table.add_column("ID", style=THEME["muted"], width=4)
        pl_table.add_column("名称", style="bold", width=30)
        pl_table.add_column("类别", width=12)
        pl_table.add_column("描述", width=36)
        for p in payloads:
            pl_table.add_row(
                str(p["id"]), p["name"], p["category"],
                (p.get("description", "") or "")[:34]
            )

        console.print(f"\n[bold {THEME['primary']}]步骤 3: 选择载荷[/]")
        console.print(pl_table)

        pid_str = Prompt.ask("[bold]载荷 ID[/]")
        if not pid_str.isdigit():
            self._show_error("请输入数字 ID")
            self._wait_key()
            return None

        payload = self.controller.get_payload(int(pid_str))
        if not payload:
            self._show_error("载荷不存在")
            self._wait_key()
            return None

        # 参数输入
        params = json.loads(payload.get("params_schema", "[]")) if payload.get("params_schema") else []
        param_values = {}

        if params:
            console.print(f"\n[bold {THEME['primary']}]步骤 4: 填写参数[/]")
            for p in params:
                pname = p.get("name", "")
                label = p.get("label", pname)
                default = p.get("default", "")
                value = Prompt.ask(f"  [bold]{label}[/]", default=default)
                param_values[pname] = value

        # 执行
        console.print(f"\n[bold {THEME['warning']}]开始执行...[/]")

        progress_results = {}

        def on_progress(host, status, msg):
            progress_results.setdefault(host, [])
            progress_results[host].append((status, msg))
            color = {"success": "green", "error": "red", "warning": "yellow", "info": "blue"}.get(status, "white")
            console.print(f"  [{color}]{host:20s}[/] | {msg[:80]}")

        try:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                task = progress.add_task("执行中...", total=None)
                result = self.controller.execute_payload(
                    target_ids, int(pid_str), param_values, on_progress,
                )
                progress.update(task, completed=True)

            return result
        except PowerexpError as e:
            self._show_error(str(e))
            self._wait_key()
            return None

    def _exec_command_mode(self, target_ids: list[int]) -> Optional[dict]:
        """自定义命令模式"""
        console.print(f"\n[bold {THEME['primary']}]步骤 3: 输入命令[/]")
        console.print(f"[{THEME['muted']}]输入要在目标主机上执行的命令[/]")

        command = pt_prompt(
            ANSI("\033[1m$\033[0m "),
            multiline=False,
        )

        if not command.strip():
            self._show_error("命令不能为空")
            self._wait_key()
            return None

        console.print(f"\n[bold {THEME['warning']}]开始执行...[/]")

        def on_progress(host, status, msg):
            color = {"success": "green", "error": "red", "warning": "yellow", "info": "blue"}.get(status, "white")
            snippet = msg[:80].replace("\n", "\\n")
            console.print(f"  [{color}]{host:20s}[/] | {snippet}")

        try:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                task = progress.add_task("执行中...", total=None)
                result = self.controller.execute_custom_command(
                    target_ids, command, on_progress,
                )
                progress.update(task, completed=True)

            return result
        except PowerexpError as e:
            self._show_error(str(e))
            self._wait_key()
            return None

    def _exec_upload_mode(self, target_ids: list[int]) -> Optional[dict]:
        """文件上传模式"""
        console.print(f"\n[bold {THEME['primary']}]步骤 3: 文件上传[/]")

        local_path = Prompt.ask("[bold]本地文件路径[/]")
        if not os.path.isfile(local_path):
            self._show_error(f"文件不存在: {local_path}")
            self._wait_key()
            return None

        remote_path = Prompt.ask(
            "[bold]远程路径[/]",
            default=f"/tmp/{os.path.basename(local_path)}",
        )

        exec_after = Prompt.ask(
            "[bold]执行参数（留空不上传后执行）[/]",
            default="",
        )

        def on_progress(host, status, msg):
            color = {"success": "green", "error": "red", "warning": "yellow", "info": "blue"}.get(status, "white")
            console.print(f"  [{color}]{host:20s}[/] | {msg[:80]}")

        try:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                task = progress.add_task("上传中...", total=None)
                result = self.controller.upload_and_execute(
                    target_ids, local_path, remote_path, exec_after, on_progress,
                )
                progress.update(task, completed=True)

            return result
        except PowerexpError as e:
            self._show_error(str(e))
            self._wait_key()
            return None

    def _show_result_view(self, result_data: dict):
        """显示执行结果"""
        self._clear()
        self._print_header("执行结果")

        # 显示警告
        for w in result_data.get("warnings", []):
            self._show_warning(w)

        results = result_data.get("results", {})

        if not results:
            self._show_warning("没有执行结果")
            self._wait_key()
            return

        for host_key, r in results.items():
            success = r.get("success", False)
            color = THEME["success"] if success else THEME["error"]
            status_icon = "✓" if success else "✗"
            exit_code = r.get("exit_code", "N/A")

            panel_content = []

            stdout_text = r.get("stdout", "")
            stderr_text = r.get("stderr", "")
            message = r.get("message", "")

            if message:
                panel_content.append(f"[{THEME['warning']}]消息: {message}[/]")
                panel_content.append("")

            if stdout_text:
                panel_content.append(f"[bold {THEME['success']}]STDOUT:[/]")
                panel_content.append(stdout_text.strip())
                panel_content.append("")

            if stderr_text:
                panel_content.append(f"[bold {THEME['error']}]STDERR:[/]")
                panel_content.append(stderr_text.strip())
                panel_content.append("")

            if not panel_content:
                panel_content.append(f"[{THEME['muted']}](无输出)[/]")

            panel_text = "\n".join(panel_content)

            console.print(Panel(
                panel_text,
                title=f"[{color}]{status_icon} {host_key}[/]  "
                       f"[{THEME['muted']}]exit: {exit_code}[/]",
                border_style=color,
                padding=(1, 2),
            ))
            console.print()

        history_id = result_data.get("history_id")
        if history_id:
            self._show_info(f"记录已保存 (History ID: {history_id})")

        self._footer("ESC 返回   Q 退出")
        self._wait_key()

    # ==================== 执行历史 ====================

    def _show_history_view(self):
        """查看执行历史"""
        self._clear()
        self._print_header("执行历史")

        history = self.controller.get_history(limit=30)

        if not history:
            console.print(f"[{THEME['warning']}]暂无执行记录。[/]")
            self._wait_key()
            return

        table = Table(box=box.ROUNDED, border_style=THEME["primary"])
        table.add_column("ID", style=THEME["muted"], width=4)
        table.add_column("类型", width=14)
        table.add_column("目标", width=20)
        table.add_column("载荷/命令", width=36)
        table.add_column("执行时间", width=16)

        for h in history:
            task_type = h.get("task_type", "")
            target_ids_str = h.get("target_ids", "")

            # 解析目标名称
            targets_str = target_ids_str

            payload_or_cmd = (
                h.get("custom_command", "")
                or f"payload_id={h.get('payload_id')}"
                or "N/A"
            )

            table.add_row(
                str(h["id"]),
                task_type,
                targets_str[:18],
                payload_or_cmd[:34],
                (h.get("executed_at", "") or "")[:16],
            )

        console.print(table)
        console.print()
        console.print(f"[bold {THEME['primary']}]操作:[/]")

        detail_choice = Prompt.ask(
            f"  [bold]v <id>[/] 查看详情    [{THEME['muted']}]q 返回[/]",
            default="q",
        )

        if detail_choice.startswith("v "):
            try:
                hid = int(detail_choice[2:].strip())
                self._show_history_detail(hid)
            except (ValueError, IndexError):
                self._show_error("格式: v <ID>")
                self._wait_key()
        elif detail_choice == "q":
            pass

    def _show_history_detail(self, history_id: int):
        """查看历史详情"""
        history = self.controller.get_history(limit=200)
        record = None
        for h in history:
            if h["id"] == history_id:
                record = h
                break

        if not record:
            self._show_error("记录不存在")
            return

        self._clear()
        self._print_header(f"历史记录 #{history_id}")

        console.print(Panel(
            f"[bold]类型:[/] {record.get('task_type', 'N/A')}\n"
            f"[bold]目标 ID:[/] {record.get('target_ids', 'N/A')}\n"
            f"[bold]载荷 ID:[/] {record.get('payload_id', 'N/A')}\n"
            f"[bold]自定义命令:[/] {record.get('custom_command', 'N/A')}\n"
            f"[bold]执行时间:[/] {record.get('executed_at', 'N/A')}",
            title="基本信息",
            border_style=THEME["info"],
        ))

        summary = record.get("result_summary", "")
        if summary:
            try:
                data = json.loads(summary)
                s_table = Table(box=box.SIMPLE, border_style=THEME["muted"])
                s_table.add_column("主机", style="bold", width=20)
                s_table.add_column("状态", width=10)
                s_table.add_column("退出码", width=10)
                for host_key, s in data.items():
                    success = s.get("success", False)
                    color = THEME["success"] if success else THEME["error"]
                    s_table.add_row(
                        host_key,
                        f"[{color}]{'成功' if success else '失败'}[/]",
                        str(s.get("exit_code", "N/A")),
                    )
                console.print(Panel(s_table, title="结果摘要", border_style=THEME["primary"]))
            except json.JSONDecodeError:
                console.print(f"[{THEME['muted']}]结果摘要: {summary}[/]")

    # ==================== 关于 ====================

    def _show_about(self):
        """显示关于信息"""
        self._clear()
        self._print_header("关于 PowerExp")

        console.print(Panel(
            "[bold]PowerExp v0.1.0[/]\n\n"
            "批量 SSH 操作与载荷管理工具\n\n"
            "[bold]功能:[/]\n"
            "  • 多目标 SSH 批量命令执行\n"
            "  • 批量文件上传\n"
            "  • 本地 EXP 载荷数据库管理\n"
            "  • 彩色 TUI 交互界面\n\n"
            "[bold]依赖:[/]\n"
            "  paramiko, rich, prompt_toolkit\n\n"
            "[bold yellow]⚠ 安全提示:[/]\n"
            "  • 本工具仅用于授权的安全测试\n"
            "  • 密码使用 base64 编码存储（非加密）\n"
            "  • 生产环境应使用强加密方案\n"
            "  • 默认载荷仅作演示用途\n",
            title="关于",
            border_style=THEME["primary"],
        ))

        self._footer("")
        self._wait_key()
