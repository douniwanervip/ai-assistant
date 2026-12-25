"""斜杠命令处理"""
from .ui import (
    print_info, print_error, print_success,
    print_session_list,
)
from .logger import get_logger

logger = get_logger(__name__)


class CommandResult:
    """命令处理结果"""
    def __init__(self, handled: bool, should_exit: bool = False):
        self.handled = handled
        self.should_exit = should_exit


class CommandHandler:
    """处理 /xxx 形式的命令"""

    def __init__(self, app):
        self.app = app   # 反向引用 app，方便操作 session
        self.commands = {
            "/help":    (self.cmd_help,    "查看帮助"),
            "/clear":   (self.cmd_clear,   "清空当前对话"),
            "/history": (self.cmd_history, "查看所有会话"),
            "/switch":  (self.cmd_switch,  "切换到指定会话（/switch <序号>）"),
            "/save":    (self.cmd_save,    "手动保存当前会话"),
            "/new":     (self.cmd_new,     "创建新会话"),
            "/quit":    (self.cmd_quit,    "退出程序"),
            "/exit":    (self.cmd_quit,    "退出程序（同 /quit）"), 
            "/memory":  (self.cmd_memory,  "查看记忆状态"),
            "/remember": (self.cmd_remember, "记住一条用户信息（/remember key=value）"),
            "/forget":  (self.cmd_forget,  "忘记一条用户信息（/forget key）"),
            "/export":  (self.cmd_export,  "导出当前会话为 Markdown"),  
            "/search": (self.cmd_search, "搜索会话（/search 关键词）"),                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  
        }

    def handle(self, line: str) -> CommandResult:
        if not line.startswith("/"):
            return CommandResult(handled=False)

        parts = line.strip().split(maxsplit=1)
        cmd = parts[0].lower()
        args = parts[1] if len(parts) > 1 else ""

        if cmd not in self.commands:
            print_error(f"未知命令: {cmd}，输入 /help 查看所有命令")
            return CommandResult(handled=True)

        func, _ = self.commands[cmd]
        should_exit = func(args)
        return CommandResult(handled=True, should_exit=bool(should_exit))

    def cmd_help(self, args: str) -> bool:
        print_info("可用命令：")
        for name, (_, desc) in self.commands.items():
            print_info(f"  {name:10s} {desc}")
        return False

    def cmd_clear(self, args: str) -> bool:
        self.app.session.messages.clear()
        print_success("当前对话已清空")
        return False

    def cmd_history(self, args: str) -> bool:
        sessions = self.app.storage.list_sessions()
        print_session_list(sessions)
        return False

    def cmd_switch(self, args: str) -> bool:
        if not args.strip().isdigit():
            print_error("用法: /switch <序号>")
            return False

        idx = int(args.strip()) - 1
        sessions = self.app.storage.list_sessions()
        if not 0 <= idx < len(sessions):
            print_error(f"序号超出范围（1-{len(sessions)}）")
            return False

        target = sessions[idx]
        session = self.app.storage.load(target["id"])
        if not session:
            print_error("加载会话失败")
            return False

        self.app.session = session
        print_success(f"已切换到：{session.title}（{session.message_count} 条消息）")
        return False

    def cmd_save(self, args: str) -> bool:
        self.app.save_session()
        print_success("会话已保存")
        return False

    def cmd_new(self, args: str) -> bool:
        self.app.save_session()      # 先保存旧的
        self.app.create_new_session()
        print_success("已创建新会话")
        return False

    def cmd_memory(self, args: str) -> bool:
        mem = self.app.memory
        prof = self.app.profile
        print_info(f"记忆状态：")
        print_info(f"  消息总数: {self.app.session.message_count}")
        print_info(f"  摘要段数: {len(mem.summaries)}")
        print_info(f"  摘要 tokens: {mem.total_summary_tokens}")
        print_info(f"  用户画像: {len(prof)} 条")
        for k, v in prof.to_dict().items():
            print_info(f"    {k} = {v}")
        return False
    def cmd_remember(self, args: str) -> bool:
        if "=" not in args:
            print_error("用法: /remember key=value")
            return False
        key, value = args.split("=", 1)
        self.app.profile.set(key.strip(), value.strip())
        print_success(f"已记住：{key.strip()} = {value.strip()}")
        return False

    def cmd_forget(self, args: str) -> bool:
        key = args.strip()
        if not key:
            print_error("用法: /forget key")
            return False
        if key in self.app.profile:
            self.app.profile.remove(key)
            print_success(f"已忘记：{key}")
        else:
            print_info(f"没有记录过：{key}")
        return False

    def cmd_export(self, args: str) -> bool:
        from pathlib import Path
        from .config import config

        session = self.app.session
        if not session.messages:
            print_info("当前会话为空，无需导出")
            return False

        md_lines = [
            f"# {session.title}",
            "",
            f"- 会话 ID: `{session.session_id}`",
            f"- 创建时间: {session.created_at}",
            f"- 消息数: {session.message_count}",
            "",
            "---",
            "",
        ]
        for m in session.messages:
            role_zh = {"user": "用户", "assistant": "助手", "system": "系统"}.get(m.role, m.role)
            md_lines.append(f"## {role_zh}")
            md_lines.append("")
            md_lines.append(m.content)
            md_lines.append("")

        out_path = config.DATA_DIR / f"{session.session_id}.md"
        out_path.write_text("\n".join(md_lines), encoding="utf-8")
        print_success(f"已导出到 {out_path}")
        return False

    def cmd_quit(self, args: str) -> bool:
        print_info("再见！")
        return True

    def cmd_search(self, args: str) -> bool:
        if not args.strip():
            print_error("用法: /search 关键词")
            return False

        results = self.app.storage.search(args.strip())
        if not results:
            print_info(f"没有找到包含「{args}」的会话")
            return False

        from rich.table import Table
        from .ui import console

        table = Table(title=f"搜索结果: {args}", header_style="bold cyan")
        table.add_column("会话 ID", style="cyan")
        table.add_column("标题")
        table.add_column("更新时间", style="dim")

        for r in results:
            table.add_row(r["id"], r["title"], r["updated_at"][:19])

        console.print(table)
        return False