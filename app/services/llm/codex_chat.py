"""使用本机已登录的 Codex CLI 做单次文本生成，问题和上下文从标准输入传递。"""

import json
import os
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path
from threading import BoundedSemaphore

from langchain_core.prompt_values import ChatPromptValue

from app.config import CHAT_MODEL, CODEX_TIMEOUT, ROOT


class GenerationError(RuntimeError):
    """只向应用层暴露可展示的错误信息。"""


@lru_cache(maxsize=1)
def find_codex() -> str | None:
    exe = os.getenv("CODEX_BIN") or shutil.which("codex.exe") or shutil.which("codex")
    if not exe and os.name == "nt":
        # 从资源管理器双击运行时，桌面应用的目录有时不在 PATH 中。
        try:
            package = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    "(Get-AppxPackage -Name OpenAI.Codex | Select-Object -First 1).InstallLocation",
                ],
                check=False,
                timeout=10,
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
            ).stdout.strip()
            if package:
                exe = str(Path(package) / "app" / "resources" / "codex.exe")
        except (OSError, subprocess.TimeoutExpired):
            return None
    return exe if exe and Path(exe).is_file() else None


class CodexChat:
    def __init__(self, model: str = CHAT_MODEL, timeout: int = CODEX_TIMEOUT):
        self.model = model
        self.timeout = timeout
        self._limit = BoundedSemaphore(1)

    def generate(self, prompt: ChatPromptValue) -> str:
        executable = find_codex()
        if not executable:
            raise GenerationError("未找到 Codex CLI，请检查安装和登录状态。")
        working = ROOT / ".runtime" / "inference"
        working.mkdir(parents=True, exist_ok=True)
        command = [
            executable,
            "exec",
            "--ephemeral",
            "--ignore-user-config",
            "--skip-git-repo-check",
            "--sandbox",
            "read-only",
            "--no-subagents",
            "--no-read-memories",
            "--web-search",
            "disabled",
            "--json",
            "--model",
            self.model,
            "--effort",
            "low",
        ]
        for capability in (
            "shell_tool",
            "unified_exec",
            "plugins",
            "apps",
            "computer_use",
            "image_generation",
            "multi_agent_v2",
        ):
            command.extend(["--disable", capability])
        command.append("-")
        messages = [
            {"role": m.type, "content": m.content} for m in prompt.to_messages()
        ]
        text = "按下面对话中 system 的规则，直接答复最后一位顾客，不要执行其他操作。\n"
        text += json.dumps(messages, ensure_ascii=False)
        if not self._limit.acquire(timeout=3):
            raise GenerationError("正在处理另一条咨询，请稍后重试。")
        try:
            result = subprocess.run(
                command,
                cwd=working,
                input=text,
                check=False,
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired:
            raise GenerationError("模型响应超时，请稍后重试。") from None
        except OSError:
            raise GenerationError("启动模型失败，请检查 Codex CLI。") from None
        finally:
            self._limit.release()

        answers = []
        for line in result.stdout.splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            item = event.get("item", {})
            if (
                event.get("type") == "item.completed"
                and item.get("type") == "agent_message"
            ):
                answers.append(item["text"].strip())
        if result.returncode or not answers or not answers[-1]:
            raise GenerationError("未收到模型答复，请检查 Codex 登录、模型权限及网络。")
        return answers[-1]
