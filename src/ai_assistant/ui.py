"""终端 UI"""
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.prompt import Prompt

console = Console()


def print_banner(app_name: str):
    """欢迎横幅"""
    console.print()
    console.print(Panel.fit(
        f"[bold cyan]{app_name}[/bold cyan]\n"
        f"[dim]输入消息开始对话，输入 /help 查看命令[/dim]",
        border_style="cyan",
    ))
    console.print()


def print_user(text: str):
    """用户消息"""
    console.print(f"[bold green]你 ›[/bold green] {text}")


def print_assistant(text: str):
    """助手消息（支持 Markdown）"""
    console.print()
    console.print("[bold blue]AI ›[/bold blue]")
    console.print(Markdown(text))
    console.print()


def print_streaming_start():
    console.print()
    console.print("[bold blue]AI ›[/bold blue] ", end="")


def print_streaming_chunk(chunk: str):
    console.print(chunk, end="", highlight=False)


def print_streaming_end():
    console.print("\n")


def print_error(msg: str):
    console.print(f"[bold red]✗ 错误:[/bold red] {msg}")


def print_info(msg: str):
    console.print(f"[dim]ℹ {msg}[/dim]")


def print_success(msg: str):
    console.print(f"[green]✓ {msg}[/green]")


def print_session_list(sessions: list[dict]):
    """打印会话列表"""
    from rich.table import Table

    if not sessions:
        print_info("还没有任何会话")
        return

    table = Table(title="历史会话", show_header=True, header_style="bold cyan")
    table.add_column("序号", style="dim", width=6)
    table.add_column("标题", style="white")
    table.add_column("消息数", justify="right", style="cyan", width=8)
    table.add_column("更新时间", style="dim")

    for i, s in enumerate(sessions, 1):
        table.add_row(str(i), s["title"], str(s["count"]), s["updated_at"][:19])

    console.print(table)


def read_input(prompt: str = "你 › ") -> str:
    """读取用户输入"""
    try:
        return Prompt.ask(f"[bold green]{prompt}[/bold green]")
    except (EOFError, KeyboardInterrupt):
        return "/quit"
