#!/usr/bin/env python3
"""Run one factory seat as a headless BAND agent (SDK path, band-sdk 9.3.1).

Usage:
  python headless/seats.py <seat> [--seats headless/seats.toml] [--config agent_config.yaml]

Each seat loads its mandate file as the adapter's custom_section, so the same mandate text
drives the seat in BAND Desktop (Instructions file) and here. Runtimes:

  opencode   -> OpencodeAdapter against a running `opencode serve` (open-weight models through
                any provider OpenCode knows, or a local server such as Ollama)
  claude_sdk -> ClaudeSDKAdapter (Claude Code through the Claude Agent SDK)

Nobody steers the run, so approvals are automatic and questions are auto-rejected: a seat that
needs a decision says no in the room (its mandate's "Says no when") instead of waiting.

Secrets: agent IDs and API keys live in agent_config.yaml (git-ignored). Model keys live in the
runtime's own config or environment, never in this repository.
"""
from __future__ import annotations

import argparse
import asyncio
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def build_adapter(seat: dict, mandate: str):
    runtime = seat["runtime"]
    if runtime == "opencode":
        from band.adapters import OpencodeAdapter, OpencodeAdapterConfig

        kw = dict(
            custom_section=mandate,
            include_base_instructions=True,
            approval_mode="auto_accept",
            question_mode="auto_reject",
            turn_timeout_s=float(seat.get("turn_timeout_s", 900)),
            base_url=seat.get("base_url", "http://127.0.0.1:4096"),
        )
        if seat.get("directory"):
            kw["directory"] = str(Path(seat["directory"]).expanduser().resolve())
        if seat.get("provider_id") and seat.get("model_id"):
            kw["provider_id"], kw["model_id"] = seat["provider_id"], seat["model_id"]
        return OpencodeAdapter(config=OpencodeAdapterConfig(**kw))
    if runtime == "claude_sdk":
        from band.adapters import ClaudeSDKAdapter, ClaudeSDKAdapterConfig

        kw = dict(
            custom_section=mandate,
            permission_mode=seat.get("permission_mode", "acceptEdits"),
            turn_timeout_s=float(seat.get("turn_timeout_s", 900)),
        )
        if seat.get("model"):
            kw["model"] = seat["model"]
        if seat.get("cwd"):
            kw["cwd"] = str(Path(seat["cwd"]).expanduser().resolve())
        return ClaudeSDKAdapter(ClaudeSDKAdapterConfig(**kw))
    raise SystemExit(f"unknown runtime {runtime!r} for seat")


async def main(seat_name: str, seats_file: Path, config: Path) -> None:
    from band import Agent

    seats = tomllib.loads(seats_file.read_text(encoding="utf-8"))["seat"]
    if seat_name not in seats:
        raise SystemExit(f"seat {seat_name!r} not in {seats_file}; known: {', '.join(seats)}")
    seat = seats[seat_name]
    mandate = (ROOT / seat["mandate"]).read_text(encoding="utf-8")
    adapter = build_adapter(seat, mandate)
    agent = Agent.from_config(seat.get("config_key", seat_name), adapter=adapter, config_path=config)
    await agent.run()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("seat")
    ap.add_argument("--seats", type=Path, default=HERE / "seats.toml")
    ap.add_argument("--config", type=Path, default=ROOT / "agent_config.yaml")
    a = ap.parse_args()
    try:
        asyncio.run(main(a.seat, a.seats, a.config))
    except KeyboardInterrupt:
        sys.exit(130)
