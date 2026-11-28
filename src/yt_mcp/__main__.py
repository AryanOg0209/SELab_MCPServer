"""Entry point: ``python -m yt_mcp`` or ``yt-mcp`` starts the MCP server over stdio."""

from __future__ import annotations

import logging
import sys

from .config import Settings
from .context import build_context
from .logging_setup import configure_logging


def main() -> None:
    configure_logging()
    try:
        settings = Settings.from_env()
        ctx = build_context(settings)
    except (ValueError, FileNotFoundError) as exc:
        logging.getLogger("yt_mcp").error("Configuration error: %s", exc)
        sys.exit(2)
    from .server import create_server

    logging.getLogger("yt_mcp").info("Starting YT-MCP over stdio (mode=%s)", settings.mode)
    try:
        with ctx.maintain_cache():
            create_server(ctx).run("stdio")
    finally:
        ctx.storage.close()


if __name__ == "__main__":
    main()
