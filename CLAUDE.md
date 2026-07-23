# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Install dependencies
pip install -e ".[dev]"

# Run bot with auto-reload (development)
nb run --reload

# Run bot (production)
nb run

# Create a new plugin
nb plugin create

# Lint all source files
ruff check src/

# Format all source files
ruff format src/

# Type check
pyright
```

## Project Structure

- **NoneBot2** chatbot framework with **OneBot V11** adapter (QQ bot protocol)
- **Python 3.10+**, managed via `pyproject.toml`
- **Drivers**: FastAPI + HTTPX + WebSockets
- Bot entrypoint is `nb run` (NoneBot CLI)

## Architecture

```
src/
  plugins/
    nonebot_plugin_export_essence/   # Export group essence messages as images
      __init__.py                    # Plugin metadata
      command.py                     # /export_essence command handler
      config.py                      # ExportConfig dataclass
      adapter.py                     # NapCat API adapter (isolated for API changes)
      downloader.py                  # Async avatar/image downloader
      renderer.py                    # Dark-theme chat screenshot renderer (Pillow)
      exporter.py                    # Orchestrator (adapt → download → render → save)
      models.py                      # EssenceMessage, ExportResult data models
      utils.py                       # Filename sanitization, hash helpers
.env                # Shared config (ENVIRONMENT, DRIVER)
.env.dev            # Dev overrides (LOG_LEVEL=DEBUG)
.env.prod           # Production overrides
pyproject.toml      # Dependencies, tool config, NoneBot settings
```

- **Plugins** go in `src/plugins/`, each in its own subdirectory with an `__init__.py`
- The `.env` file sets the environment (`ENVIRONMENT=dev`) — NoneBot loads `env.json` or `.env.{ENVIRONMENT}` for env-specific overrides
- **OneBot V11** is the only configured adapter — bots communicate over the OneBot protocol (typically via a go-cqhttp or similar relay)

## Configuration

| File | Purpose |
|------|---------|
| `.env` | Base env vars (ENVIRONMENT, DRIVER config) |
| `.env.dev` | Dev environment overrides (DEBUG logging) |
| `.env.prod` | Production environment overrides |

## Linting & Formatting

- **Ruff** for both linting and formatting (line length: 88)
- Extensive rule set: Pyflakes, pycodestyle, isort, pylint, pyupgrade, flake8-*, bugbear, comprehensions, pathlib, perflint, etc.
- **Pyright** (standard type checking mode) via Pylance/VSCode
- Recommended VSCode extensions: Even Better TOML, Python, Pylance, Ruff
