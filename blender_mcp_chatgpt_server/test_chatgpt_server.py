#!/usr/bin/env python3
"""
Phase 1 test: verify MCP server starts and can reach Blender addon.
"""

import subprocess
import sys
import time
import requests
import json

def main():
    print("🧪 Starting blender_mcp_chatgpt.py for test…")
    proc = subprocess.Popen([sys.executable, "blender_mcp_chatgpt.py"],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        time.sleep(2)
        # Check HTTP endpoint
        try:
            r = requests.get("http://127.0.0.1:8000/mcp", timeout=5)
            print(f"✅ MCP HTTP endpoint reachable: {r.status_code}")
        except Exception as e:
            print(f"⚠️ MCP endpoint check failed: {e}")

        # Call ping_blender tool (FastMCP simple call)
        # Minimal tool invoke for streamable-http: POST /mcp/tool/<name>
        try:
            r2 = requests.post("http://127.0.0.1:8000/mcp/tools/ping_blender",
                               headers={"Content-Type": "application/json"},
                               data=json.dumps({"arguments": {}}),
                               timeout=8)
            print(f"✅ ping_blender response: {r2.text[:200]}...")
        except Exception as e:
            print(f"⚠️ ping_blender call failed: {e}")

    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()

if __name__ == "__main__":
    main()
