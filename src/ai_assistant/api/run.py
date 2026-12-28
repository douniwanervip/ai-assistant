"""API 启动入口"""
import uvicorn

from ..logger import setup_logging


def main():
    setup_logging("INFO")
    uvicorn.run(
        "ai_assistant.api.app:app",
        host="0.0.0.0",
        port=8000,
        reload=True,     # 开发模式
    )


if __name__ == "__main__":
    main()
