"""將技能轉為各 AI 平台可用的提示詞或 API 請求內容（只產生文字，不連線）。"""
from __future__ import annotations

import json

from .scaffold import data_dir

FORMATS = ("text", "openai", "anthropic", "gemini", "ollama")


def available() -> list[str]:
    return sorted(p.stem for p in data_dir("prompts").glob("*.md") if p.stem.lower() != "readme")


def render(skill: str, fmt: str, request: str = "", model: str = "MODEL_ID") -> str:
    path = data_dir("prompts") / f"{skill}.md"
    if not path.exists():
        raise SystemExit(f"沒有「{skill}」。可用項目：{'、'.join(available())}")
    system = path.read_text(encoding="utf-8").strip()
    user = request or "請先詢問你需要的資料，再開始起草。"
    if fmt == "text":
        return system + (f"\n\n---\n\n使用者需求：{request}" if request else "") + "\n"
    if fmt == "ollama":
        return f'FROM {model}\nPARAMETER temperature 0.2\nPARAMETER num_ctx 32768\nSYSTEM """\n{system}\n"""\n'
    body = {
        "openai": {"model": model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]},
        "anthropic": {"model": model, "max_tokens": 16000, "system": system, "messages": [{"role": "user", "content": user}]},
        "gemini": {"system_instruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": [{"text": user}]}]},
    }[fmt]
    return json.dumps(body, ensure_ascii=False, indent=2) + "\n"
