"""把旧的 JSON 会话迁移到 SQLite"""
import json
import sys
from pathlib import Path

# 添加 src 到路径（从项目根目录执行）
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from ai_assistant.db import Database
from ai_assistant.storage_db import SessionStorageDB
from ai_assistant.models import Session
from ai_assistant.config import config


def migrate():
    # 1. 初始化数据库
    db = Database(config.DATA_DIR / "assistant.db")
    db.init_schema()
    storage_db = SessionStorageDB(db)

    # 2. 遍历旧 JSON
    json_files = list(config.DATA_DIR.glob("*.json"))
    print(f"发现 {len(json_files)} 个 JSON 文件")

    success, failed = 0, 0
    for f in json_files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            session = Session.model_validate(data)
            storage_db.save(session)
            print(f"  ✓ {f.name} → {session.session_id} ({session.message_count} 条)")
            success += 1
        except Exception as e:
            print(f"  ✗ {f.name} 失败: {e}")
            failed += 1

    print(f"\n迁移完成: 成功 {success}, 失败 {failed}")
    db.close()


if __name__ == "__main__":
    migrate()
