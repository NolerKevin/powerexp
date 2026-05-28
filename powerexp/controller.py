"""后端控制模块

连接 TUI 与 SSH/数据库模块，处理载荷执行、任务编排等业务逻辑。
"""

import json
import logging
import os
from typing import Optional, Callable

from .database import Database
from .ssh_manager import SSHClientManager
from .exceptions import (
    PowerexpError,
    PortClosedError,
    PayloadExecutionError,
)
from .utils import check_port_open, build_temp_path

logger = logging.getLogger(__name__)


class Controller:
    """应用控制器，协调数据库、SSH 和 TUI 之间的交互"""

    def __init__(self, db: Optional[Database] = None):
        self.db = db or Database()
        self.ssh = SSHClientManager()
        self._current_hosts: list[dict] = []

    # ---- 目标管理 ----

    def get_targets(self) -> list[dict]:
        """获取所有目标"""
        return self.db.get_all_targets()

    def add_target(
        self,
        host: str,
        port: int = 22,
        username: str = "root",
        password: str = "",
        key_path: str = "",
    ) -> int:
        """添加目标并返回 id"""
        return self.db.add_target(host, port, username, password, key_path)

    def delete_target(self, target_id: int) -> bool:
        return self.db.delete_target(target_id)

    def sync_targets_to_ssh(self, target_ids: list[int]) -> list[str]:
        """将选中的数据库目标同步到 SSH 管理器

        Returns:
            同步过程中发现的不可达主机描述列表
        """
        hosts = []
        warnings = []
        for tid in target_ids:
            t = self.db.get_target(tid)
            if t is None:
                continue
            host_info = {
                "host": t["host"],
                "port": t["port"],
                "username": t["username"],
                "password": t.get("password", ""),
                "key_file": t.get("key_path", ""),
            }
            hosts.append(host_info)

        self.ssh.set_hosts(hosts)

        # 检测端口
        reachable, unreachable = self.ssh.check_all_ports()
        for h in unreachable:
            warnings.append(f"Host {h['host']}:{h['port']} is closed, skipped.")
            logger.warning("端口关闭: %s:%d", h["host"], h["port"])

        if not reachable:
            warnings.append("没有可用的目标主机。")

        self._current_hosts = reachable
        return warnings

    # ---- 载荷管理 ----

    def get_payloads(self, keyword: str = "") -> list[dict]:
        """搜索/获取所有载荷"""
        return self.db.search_payloads(keyword)

    def get_payload(self, payload_id: int) -> Optional[dict]:
        return self.db.get_payload(payload_id)

    def add_payload(
        self,
        name: str,
        category: str,
        description: str,
        fingerprint: str,
        script_content: str,
        params_schema: str,
    ) -> int:
        return self.db.add_payload(
            name, category, description, fingerprint,
            script_content, params_schema,
        )

    def delete_payload(self, payload_id: int) -> bool:
        return self.db.delete_payload(payload_id)

    # ---- 执行任务 ----

    def execute_payload(
        self,
        target_ids: list[int],
        payload_id: int,
        param_values: dict[str, str],
        progress_callback: Optional[Callable] = None,
    ) -> dict:
        """执行指定载荷

        1. 将目标同步到 SSH 管理器
        2. 根据载荷类型决定上传或直接执行
        3. 记录执行历史

        Args:
            target_ids: 选中的目标 id 列表
            payload_id: 载荷 id
            param_values: 参数替换值字典
            progress_callback: 进度回调(host, status, message)

        Returns:
            {"results": dict, "history_id": int, "warnings": list[str]}
        """
        warnings = self.sync_targets_to_ssh(target_ids)
        payload = self.db.get_payload(payload_id)
        if payload is None:
            raise PayloadExecutionError(f"载荷不存在 (id={payload_id})")

        script = payload["script_content"]
        params = json.loads(payload["params_schema"]) if payload["params_schema"] else []

        # 参数模板替换
        command = script
        for p in params:
            pname = p.get("name", "")
            if pname in param_values:
                command = command.replace("{" + pname + "}", param_values[pname])
        # 对每个目标替换 {host} 变量
        # 暂时用默认值

        is_file_upload = script.strip() == "__FILE_UPLOAD__"

        if is_file_upload:
            # 文件上传模式
            local_path = param_values.get("LOCAL_PATH", "")
            remote_path = param_values.get("REMOTE_PATH", "/tmp/.cache")
            if not local_path or not os.path.isfile(local_path):
                raise PayloadExecutionError(f"本地文件不存在: {local_path}")

            if progress_callback:
                progress_callback("SYSTEM", "info", f"开始上传 {local_path} ...")

            results = self.ssh.batch_upload(local_path, remote_path, progress_callback)

            exec_args = param_values.get("EXEC_ARGS", "")
            if exec_args:
                remote_cmd = f"chmod +x {remote_path} && {remote_path} {exec_args}"
                if progress_callback:
                    progress_callback("SYSTEM", "info", f"执行上传文件: {remote_cmd}")
                exec_results = self.ssh.batch_exec(remote_cmd, progress_callback)
                # 合并结果
                for k, v in exec_results.items():
                    if k in results:
                        results[k].update(v)
        else:
            # 命令执行模式
            results = self.ssh.batch_exec(command, progress_callback)

        # 保存历史
        summary = json.dumps(
            {
                h: {"success": r.get("success", False), "exit_code": r.get("exit_code", None)}
                for h, r in results.items()
            },
            ensure_ascii=False,
        )
        history_id = self.db.add_history(
            task_type="payload",
            target_ids=",".join(str(i) for i in target_ids),
            payload_id=payload_id,
            result_summary=summary,
        )

        return {"results": results, "history_id": history_id, "warnings": warnings}

    def execute_custom_command(
        self,
        target_ids: list[int],
        command: str,
        progress_callback: Optional[Callable] = None,
    ) -> dict:
        """执行自定义命令"""
        warnings = self.sync_targets_to_ssh(target_ids)
        results = self.ssh.batch_exec(command, progress_callback)

        summary = json.dumps(
            {
                h: {"success": r.get("success", False), "exit_code": r.get("exit_code", None)}
                for h, r in results.items()
            },
            ensure_ascii=False,
        )
        history_id = self.db.add_history(
            task_type="custom_command",
            target_ids=",".join(str(i) for i in target_ids),
            custom_command=command,
            result_summary=summary,
        )

        return {"results": results, "history_id": history_id, "warnings": warnings}

    def upload_and_execute(
        self,
        target_ids: list[int],
        local_path: str,
        remote_path: str,
        exec_args: str = "",
        progress_callback: Optional[Callable] = None,
    ) -> dict:
        """上传文件并可选执行"""
        warnings = self.sync_targets_to_ssh(target_ids)

        if not os.path.isfile(local_path):
            raise PayloadExecutionError(f"本地文件不存在: {local_path}")

        results = self.ssh.batch_upload(local_path, remote_path, progress_callback)

        if exec_args:
            cmd = f"chmod +x {remote_path} && {remote_path} {exec_args}"
            exec_results = self.ssh.batch_exec(cmd, progress_callback)
            for k, v in exec_results.items():
                if k in results:
                    results[k].update(v)

        summary = json.dumps(
            {h: {"success": r.get("success", False)} for h, r in results.items()},
            ensure_ascii=False,
        )
        history_id = self.db.add_history(
            task_type="upload",
            target_ids=",".join(str(i) for i in target_ids),
            result_summary=summary,
        )

        return {"results": results, "history_id": history_id, "warnings": warnings}

    def get_history(self, limit: int = 50) -> list[dict]:
        return self.db.get_history(limit)

    def close(self) -> None:
        self.ssh.close_all()
        self.db.close()
