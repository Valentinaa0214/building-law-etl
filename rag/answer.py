"""retrieve → 帶引用的回答。預設只整理檢索到的條文；use_llm=True 才呼叫 OpenAI。"""

from __future__ import annotations

import logging
import os
import re
from typing import Any

import requests

from .retrieve import retrieve

logger = logging.getLogger("rag.answer")

PROMPT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "prompts", "rag_answer.md"
)
OPENAI_CHAT_URL = "https://api.openai.com/v1/chat/completions"
_RE_CITED = re.compile(r"§\s*(\d+(?:-\d+)?)")

_REFUSAL = "在目前收錄的法規中找不到相關條文，請換個說法或直接輸入條號。"


def format_citations(hits: list[dict[str, Any]]) -> list[dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for h in hits:
        out.setdefault(h["flno"], {
            "flno": h["flno"], "law_name": h["law_name"], "source_url": h["source_url"],
        })
    return list(out.values())


def render_prompt(query: str, hits: list[dict[str, Any]]) -> str:
    with open(PROMPT_PATH, encoding="utf-8") as f:
        tmpl = f.read()
    context = "\n\n---\n\n".join(f"### §{h['flno']}\n{h['text']}" for h in hits)
    return tmpl.replace("{{query}}", query).replace("{{context}}", context)


def call_openai(prompt: str) -> str:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY 未設定")
    resp = requests.post(
        OPENAI_CHAT_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
            "temperature": 0,
            "messages": [
                {"role": "system", "content": "你是台灣建築法規助理，只根據提供的條文回答。"},
                {"role": "user", "content": prompt},
            ],
        },
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"].strip()


def _excerpts(hits: list[dict[str, Any]]) -> str:
    lines = ["最相關的條文："]
    for h in hits[:3]:
        body = h["text"].split("\n", 2)[-1]
        lines.append(f"[§{h['flno']}] {body[:240]}{'…' if len(body) > 240 else ''}")
    return "\n".join(lines)


def answer(query: str, *, use_llm: bool = False, **retrieval: Any) -> dict[str, Any]:
    r = retrieve(query, **retrieval)
    out = {
        "query": query,
        "answer": _REFUSAL,
        "citations": [],
        "hits": r["hits"],
        "refused": r["refused"],
        "reason": r["reason"],
        "generated_by": None,
        "unsupported_citations": [],
    }
    if r["refused"]:
        return out

    out["citations"] = format_citations(r["hits"])
    out["answer"], out["generated_by"] = _excerpts(r["hits"]), "excerpt"
    if use_llm:
        try:
            text = call_openai(render_prompt(query, r["hits"]))
        except Exception as exc:  # noqa: BLE001
            logger.warning("LLM 呼叫失敗（%s），改為列出條文", type(exc).__name__)
            return out
        out["answer"], out["generated_by"] = text, "llm"
        # LLM 引用了沒有提供給它的條文，代表這個引用沒有根據
        supplied = {h["flno"] for h in r["hits"]}
        cited = dict.fromkeys(_RE_CITED.findall(text))
        out["unsupported_citations"] = [f for f in cited if f not in supplied]
    return out
