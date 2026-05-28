"""SSH 批量操作模块

基于 paramiko 实现对多台目标机器的 SSH 连接、文件上传、命令执行。
"""

import logging
import threading
import time
from typing import Optional

import paramiko

from .exceptions import SSHConnectionError, SSHAuthError, PortClosedError, FileTransferError
from .utils import check_port_open

logger = logging.getLogger(__name__)

# glob-style param for host key policy
import paramiko as _paramiko


class SSHClientManager:
    """SSH 客户端管理器

    管理到多台主机的连接池，支持批量上传和执行。
    """

    def __init__(
        self,
        hosts: Optional[list[dict]] = None,
        connect_timeout: float = 10.0,
    ):
        """
        Args:
            hosts: 格式为 [{"host":str, "port":int, "username":str,
                            "password":str, "key_file":Optional[str]}, ...]
            connect_timeout: SSH 连接超时（秒）
        """
        self.hosts = hosts or []
        self.connect_timeout = connect_timeout
        self._connections: dict[str, paramiko.SSHClient] = {}
        self._lock = threading.Lock()
        self._reachable: list[dict] = []  # 端口已开放的主机列表
        self._unreachable: list[dict] = []  # 端口未开放的主机列表

    def set_hosts(self, hosts: list[dict]) -> None:
        """更新目标主机列表"""
        self.hosts = list(hosts)
        self._reachable = []
        self._unreachable = []

    # ---- 端口检测 ----

    def check_all_ports(self) -> tuple[list[dict], list[dict]]:
        """检测所有主机的 SSH 端口连通性

        Returns:
            (reachable, unreachable): 端口开放 / 未开放的主机列表
        """
        reachable = []
        unreachable = []
        for h in self.hosts:
            host = h.get("host", "")
            port = h.get("port", 22)
            if check_port_open(host, port, timeout=self.connect_timeout):
                reachable.append(h)
            else:
                unreachable.append(h)

        self._reachable = reachable
        self._unreachable = unreachable
        return reachable, unreachable

    # ---- 建立连接 ----

    def _connect_host(self, host_info: dict) -> paramiko.SSHClient:
        """连接到单个主机，返回 SSHClient"""
        host = host_info["host"]
        port = host_info.get("port", 22)
        username = host_info.get("username", "root")
        password = host_info.get("password", "")
        key_file = host_info.get("key_file") or host_info.get("key_path", "")

        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        try:
            connect_kwargs = {
                "hostname": host,
                "port": port,
                "username": username,
                "timeout": self.connect_timeout,
                "banner_timeout": self.connect_timeout,
            }
            if key_file:
                connect_kwargs["key_filename"] = key_file
            else:
                connect_kwargs["password"] = password

            client.connect(**connect_kwargs)
            logger.info("SSH 连接成功: %s@%s:%d", username, host, port)
            return client
        except paramiko.AuthenticationException as e:
            raise SSHAuthError(f"认证失败 {username}@{host}:{port} - {e}")
        except paramiko.SSHException as e:
            raise SSHConnectionError(f"SSH 连接失败 {host}:{port} - {e}")
        except OSError as e:
            raise SSHConnectionError(f"网络错误 {host}:{port} - {e}")

    def _get_connection(self, host_info: dict) -> paramiko.SSHClient:
        """获取（或建立）到主机的连接"""
        host = host_info["host"]
        port = host_info.get("port", 22)
        key = f"{host}:{port}"

        with self._lock:
            if key in self._connections:
                c = self._connections[key]
                try:
                    c.exec_command("echo ping", timeout=5)
                    return c
                except Exception:
                    logger.debug("连接 %s 已失效，重新连接", key)
                    try:
                        c.close()
                    except Exception:
                        pass
                    del self._connections[key]

            client = self._connect_host(host_info)
            self._connections[key] = client
            return client

    def close_connection(self, host: str, port: int = 22) -> None:
        """关闭到指定主机的连接"""
        key = f"{host}:{port}"
        with self._lock:
            client = self._connections.pop(key, None)
            if client:
                try:
                    client.close()
                except Exception:
                    pass

    def close_all(self) -> None:
        """关闭所有连接"""
        with self._lock:
            for key, client in self._connections.items():
                try:
                    client.close()
                except Exception:
                    pass
            self._connections.clear()

    # ---- 文件操作 ----

    def upload_file(
        self,
        host_info: dict,
        local_path: str,
        remote_path: str,
    ) -> str:
        """上传文件到目标主机

        Returns:
            远程路径
        """
        client = self._get_connection(host_info)
        sftp = None
        try:
            sftp = client.open_sftp()
            sftp.put(local_path, remote_path)
            logger.info("上传完成: %s -> %s:%s", local_path, host_info["host"], remote_path)
            return remote_path
        except Exception as e:
            raise FileTransferError(
                f"上传失败 {local_path} -> {host_info['host']}:{remote_path} - {e}"
            )
        finally:
            if sftp:
                sftp.close()

    def batch_upload(
        self,
        local_path: str,
        remote_path: str,
        progress_callback=None,
    ) -> dict[str, dict]:
        """批量上传文件到所有可达主机

        Args:
            local_path: 本地文件路径
            remote_path: 远程目标路径
            progress_callback: 进度回调函数(host, status, message)

        Returns:
            {host_key: {"success": bool, "message": str}}
        """
        results = {}
        for h in self._reachable:
            host_key = f"{h['host']}:{h.get('port', 22)}"
            try:
                self.upload_file(h, local_path, remote_path)
                results[host_key] = {"success": True, "message": "上传成功"}
                if progress_callback:
                    progress_callback(h["host"], "success", "上传成功")
            except Exception as e:
                msg = str(e)
                results[host_key] = {"success": False, "message": msg}
                if progress_callback:
                    progress_callback(h["host"], "error", msg)
        return results

    # ---- 命令执行 ----

    def exec_command(
        self,
        host_info: dict,
        command: str,
        timeout: Optional[float] = 30.0,
    ) -> tuple[str, str, Optional[int]]:
        """在目标主机上执行命令

        Returns:
            (stdout, stderr, exit_code)
        """
        client = self._get_connection(host_info)
        try:
            stdin, stdout, stderr = client.exec_command(command, timeout=timeout)
            stdin.close()
            out = stdout.read().decode("utf-8", errors="replace")
            err = stderr.read().decode("utf-8", errors="replace")
            exit_code = stdout.channel.recv_exit_status()
            return out, err, exit_code
        except paramiko.SSHException as e:
            raise SSHConnectionError(f"命令执行失败 {host_info['host']} - {e}")
        except Exception as e:
            raise SSHConnectionError(f"执行异常 {host_info['host']} - {e}")

    def batch_exec(
        self,
        command: str,
        progress_callback=None,
    ) -> dict[str, dict]:
        """批量在可达主机上执行命令

        Args:
            command: 要执行的命令
            progress_callback: 进度回调函数(host, status, data_or_error)

        Returns:
            {host_key: {"success": bool, "stdout": str, "stderr": str, "exit_code": int}}
        """
        results = {}
        for h in self._reachable:
            host_key = f"{h['host']}:{h.get('port', 22)}"
            try:
                out, err, code = self.exec_command(h, command)
                results[host_key] = {
                    "success": code == 0,
                    "stdout": out,
                    "stderr": err,
                    "exit_code": code,
                }
                if progress_callback:
                    progress_callback(h["host"], "success" if code == 0 else "warning", out)
            except Exception as e:
                msg = str(e)
                results[host_key] = {"success": False, "stdout": "", "stderr": msg, "exit_code": -1}
                if progress_callback:
                    progress_callback(h["host"], "error", msg)
        return results
