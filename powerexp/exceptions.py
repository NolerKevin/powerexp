"""powerexp 自定义异常"""


class PowerexpError(Exception):
    """所有 powerexp 异常的基类"""
    pass


class PortClosedError(PowerexpError):
    """目标端口未开放"""
    def __init__(self, host: str, port: int):
        self.host = host
        self.port = port
        super().__init__(f"Host {host}:{port} is closed, skipped.")


class SSHConnectionError(PowerexpError):
    """SSH 连接失败"""
    pass


class SSHAuthError(PowerexpError):
    """SSH 认证失败"""
    pass


class FileTransferError(PowerexpError):
    """文件传输失败"""
    pass


class DatabaseError(PowerexpError):
    """数据库操作失败"""
    pass


class PayloadExecutionError(PowerexpError):
    """载荷执行失败"""
    pass
