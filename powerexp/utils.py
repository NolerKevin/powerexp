"""辅助函数模块"""

import socket
import logging
from typing import Optional

logger = logging.getLogger(__name__)


def check_port_open(host: str, port: int, timeout: float = 3.0) -> bool:
    """检测目标主机端口是否开放

    Args:
        host: 目标主机 IP 或域名
        port: 端口号
        timeout: 超时秒数

    Returns:
        True 端口开放, False 端口关闭
    """
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex((host, port))
        sock.close()
        return result == 0
    except socket.gaierror:
        logger.warning("DNS 解析失败: %s", host)
        return False
    except Exception as e:
        logger.error("端口检测异常 %s:%d - %s", host, port, e)
        return False


def build_temp_path(filename: str, prefix: str = "/tmp") -> str:
    """构造远程临时文件路径"""
    import random
    import string
    rand = ''.join(random.choices(string.ascii_lowercase + string.digits, k=6))
    return f"{prefix}/powerexp_{rand}_{filename}"


def truncate_text(text: str, max_len: int = 80) -> str:
    """截断文本到指定长度"""
    if len(text) <= max_len:
        return text
    return text[:max_len - 3] + "..."


def format_exit_code(code: Optional[int]) -> str:
    """格式化退出码为可读字符串"""
    if code == 0:
        return "✓ success"
    elif code is None:
        return "✗ no return"
    else:
        return f"✗ exit({code})"
