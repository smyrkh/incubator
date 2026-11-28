"""Antigravity CLI と Claude Code を対話させるシンプルな CLI ツール."""

from __future__ import annotations

from dataclasses import dataclass, replace
import subprocess
import sys
import time

from prompt_toolkit import prompt as pt_prompt
from prompt_toolkit.formatted_text import FormattedText
from rich import box
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.text import Text

DEFAULT_TOPIC = "しりとり"
DEFAULT_TURNS = 5
MAX_CHARS = 150


@dataclass(frozen=True)
class Agent:
    name: str
    command: str
    color: str
    role: str = ""


DEFAULT_AGENTS = (
    Agent("Antigravity", "agy", "cyan", "しりとり先攻"),
    Agent("Claude Code", "claude", "magenta", "しりとり後攻"),
)


def build_prompt(topic: str, agent: Agent, history: list[str]) -> str:
    role_line = (
        f"あなたの立場：{agent.role}"
        if agent.role
        else "あなた自身の視点で自然に対話してください。"
    )
    chat_log = "\n".join(history) if history else "（最初の発言をしてください）"
    return (
        f"{role_line}\n"
        f"※ツールの実行やファイル読み書きは一切せず、発言テキストのみを{MAX_CHARS}文字以内で返してください。\n\n"
        f"【テーマ】{topic}\n"
        f"【これまでの会話】\n{chat_log}\n\n"
        "あなたの次の発言："
    )


def ask_agent(agent: Agent, prompt: str) -> tuple[str, float]:
    start = time.perf_counter()
    result = subprocess.run(
        [agent.command, "-p", prompt],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return result.stdout.strip(), time.perf_counter() - start


def ask_line(label: str, hint: str, *, style: str = "bold") -> str:
    return pt_prompt(
        FormattedText([
            (style, label),
            ("ansibrightblack", f" {hint}"),
            ("", ": "),
        ])
    ).strip()


def ask_settings(console: Console) -> tuple[str, int, tuple[Agent, ...]]:
    console.print("[dim]Enter のみでデフォルト値を使用します[/dim]\n")

    topic = ask_line("テーマ", f"(デフォルト: {DEFAULT_TOPIC})") or DEFAULT_TOPIC

    while True:
        raw = ask_line("ラリー回数", f"(デフォルト: {DEFAULT_TURNS})")
        if not raw:
            turns = DEFAULT_TURNS
            break
        try:
            turns = int(raw)
            if turns >= 1:
                break
        except ValueError:
            pass
        console.print("[red]1 以上の整数を入力してください。[/red]")

    agents = []
    for base in DEFAULT_AGENTS:
        default_role = base.role if topic == DEFAULT_TOPIC else ""
        hint = f"(デフォルト: {default_role})" if default_role else "(任意・デフォルトなし)"
        role = (
            pt_prompt(
                FormattedText([
                    (f"bold ansi{base.color}", base.name),
                    ("", " の立場"),
                    ("ansibrightblack", f" {hint}"),
                    ("", ": "),
                ])
            ).strip()
            or default_role
        )
        agents.append(replace(base, role=role))

    return topic, turns, tuple(agents)


def print_reply(console: Console, agent: Agent, reply: str, elapsed: float) -> None:
    title = f"[bold {agent.color}]{agent.name}[/bold {agent.color}]"
    if agent.role:
        title += f" [dim]({escape(agent.role)})[/dim]"
    console.print(
        Panel(
            Text(reply),
            title=title,
            title_align="left",
            subtitle=f"[dim]{elapsed:.1f}s[/dim]",
            subtitle_align="right",
            border_style=agent.color,
            box=box.ROUNDED,
            padding=(0, 1),
        )
    )


def run_duet(console: Console, topic: str, turns: int, agents: tuple[Agent, ...]) -> None:
    history: list[str] = []
    console.print()

    for turn in range(1, turns + 1):
        console.rule(f"[bold]Turn {turn} / {turns}[/bold]", style="dim")
        for agent in agents:
            prompt = build_prompt(topic, agent, history)
            with console.status(f" [{agent.color}]{agent.name}[/{agent.color}] が考え中...", spinner="dots"):
                reply, elapsed = ask_agent(agent, prompt)
            history.append(f"{agent.name}: {reply}")
            print_reply(console, agent, reply, elapsed)
        console.print()

    console.rule("[bold green]会話終了[/bold green]", style="dim")


def main() -> int:
    console = Console()
    console.print("[bold]AI Duet P2P[/bold]  [cyan]Antigravity[/cyan] [dim]×[/dim] [magenta]Claude Code[/magenta]\n")

    try:
        topic, turns, agents = ask_settings(console)
        run_duet(console, topic, turns, agents)
    except (KeyboardInterrupt, EOFError):
        console.print("\n[dim]中断しました。[/dim]")
        return 130
    except FileNotFoundError as exc:
        console.print(f"\n[red]エラー:[/red] コマンドが見つかりません ({escape(str(exc.filename))})")
        return 1
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "").strip()
        console.print(f"\n[red]エラー:[/red] CLI の実行に失敗しました (exit={exc.returncode})")
        if detail:
            console.print(Text(detail, style="dim"))
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
