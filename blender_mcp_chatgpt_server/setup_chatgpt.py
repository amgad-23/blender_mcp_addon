#!/usr/bin/env python3
"""
Phase 1 setup: generate ChatGPT Desktop MCP config
to launch this MCP server locally and talk to the local Blender addon.
"""

import os
import sys
import subprocess
import json
from pathlib import Path

def ensure_fastmcp():
    try:
        import fastmcp  # noqa
        print("✅ fastmcp already installed")
    except ImportError:
        print("Installing fastmcp...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "fastmcp"])
        print("✅ fastmcp installed")

def chatgpt_config_path() -> Path:
    if os.name == "nt":
        return Path.home() / "AppData" / "Roaming" / "OpenAI" / "ChatGPT" / "mcp_config.json"
    # Linux/macOS
    return Path.home() / ".config" / "OpenAI" / "ChatGPT" / "mcp_config.json"

def write_config(server_script: Path):
    cfg_path = chatgpt_config_path()
    cfg_path.parent.mkdir(parents=True, exist_ok=True)

    config = {
        "mcpServers": {
            "blender": {
                "command": "python",
                "args": [str(server_script)],
                "env": {
                    "BLENDER_HOST": "localhost",
                    "BLENDER_PORT": "9876",
                    "MCP_HOST": "0.0.0.0",
                    "MCP_PORT": "8000",
                    "MCP_PATH": "/mcp"
                }
            }
        }
    }

    # merge if existing
    if cfg_path.exists():
        try:
            existing = json.loads(cfg_path.read_text(encoding="utf-8") or "{}")
        except Exception:
            existing = {}
        existing.setdefault("mcpServers", {}).update(config["mcpServers"])
        cfg_path.write_text(json.dumps(existing, indent=2), encoding="utf-8")
    else:
        cfg_path.write_text(json.dumps(config, indent=2), encoding="utf-8")

    print(f"✅ ChatGPT MCP config written to: {cfg_path}")

def main():
    print("🔧 Setting up Phase 1 local MCP configuration…")
    ensure_fastmcp()
    here = Path(__file__).resolve().parent
    server_script = here / "blender_mcp_chatgpt.py"
    write_config(server_script)
    print("🎉 Done. Restart ChatGPT Desktop to load the 'blender' MCP server.")

if __name__ == "__main__":
    main()
