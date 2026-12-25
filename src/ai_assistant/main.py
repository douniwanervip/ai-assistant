"""程序入口"""
import argparse
import asyncio
import sys

from .config import config
from .logger import setup_logging, get_logger
from .session import AIAssistant


def parse_args():
    parser = argparse.ArgumentParser(
        description="命令行 AI 助手 v2",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s 0.1.0",
        help="显示版本号",
    )
    parser.add_argument("--no-stream", action="store_true", help="关闭流式输出")
    parser.add_argument(
        "--log-level",
        default=config.LOG_LEVEL,
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="日志级别",
    )
    return parser.parse_args()

async def async_main(args):
    app = AIAssistant(use_stream=not args.no_stream)
    try:
        await app.run()
    finally:
        app.close()
def main():
    """CLI 入口函数"""
    args = parse_args()
    config.ensure_dirs()
    setup_logging(args.log_level)
    logger = get_logger(__name__)

    try:
        asyncio.run(async_main(args))

    except KeyboardInterrupt:
        print("\n已退出")
        sys.exit(0)
    except Exception as e:
        logger.exception("应用崩溃")
        print(f"应用崩溃: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
