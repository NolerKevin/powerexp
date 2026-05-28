"""程序入口

python -m powerexp
"""

import logging
import sys


def main():
    """主入口函数"""
    # 配置日志
    logging.basicConfig(
        level=logging.WARNING,
        format="[%(levelname)s] %(name)s: %(message)s",
        stream=sys.stderr,
    )

    try:
        from .tui import TUIApp
        from .database import Database

        app = TUIApp()
        app.run()
    except KeyboardInterrupt:
        print("\n用户中断，退出。")
    except Exception as e:
        print(f"\n启动失败: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
