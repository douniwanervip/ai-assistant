"""数据库迁移入口"""
import subprocess
import sys


def main():
    """执行 alembic upgrade head"""
    result = subprocess.run(
        ["alembic","upgrade","head"],
        check=False,
    )
    sys.exit(result.returncode)