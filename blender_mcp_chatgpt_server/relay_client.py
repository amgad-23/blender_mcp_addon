#!/usr/bin/env python3
"""
Blender MCP Relay Client – Phase 2
- Connects outbound to public MCP uplink (host:port)
- Sends register handshake with AUTH_KEY + client_id + username + machine_name
- Proxies one-shot commands to the local Blender addon (localhost:9876)
"""

import socket, json, asyncio, os, logging, uuid, platform
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(message)s")
log = logging.getLogger("RelayClient")

ADDON_HOST = os.getenv("ADDON_HOST", "127.0.0.1")
ADDON_PORT = int(os.getenv("ADDON_PORT", "9876"))

MCP_HOST = os.getenv("MCP_HOST", "127.0.0.1")  # ← set to PUBLIC MCP host in production
MCP_PORT = int(os.getenv("MCP_PORT", "9000"))

AUTH_KEY = os.getenv("AUTH_KEY", "password").strip()


def _config_path() -> Path:
    if os.name == "nt":
        base = Path.home() / "AppData" / "Roaming" / "BlenderMCP"
    else:
        base = Path.home() / ".config" / "BlenderMCP"
    base.mkdir(parents=True, exist_ok=True)
    return base / "relay_config.json"


def get_or_create_client_id() -> str:
    cfg = _config_path()
    if cfg.exists():
        try:
            data = json.loads(cfg.read_text(encoding="utf-8"))
            if data.get("client_id"):
                return data["client_id"]
        except Exception:
            pass
    cid = str(uuid.uuid4())
    cfg.write_text(json.dumps({"client_id": cid}, indent=2), encoding="utf-8")
    return cid


CLIENT_ID = get_or_create_client_id()
USERNAME = os.getenv("RELAY_USERNAME", os.getlogin() if hasattr(os, "getlogin") else "user")
MACHINE = os.getenv("RELAY_MACHINE", platform.node() or "unknown")


async def forward_to_addon_once(cmd: dict) -> dict:
    """Open short-lived TCP to addon, send one command, receive one JSON response."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(20.0)
    s.connect((ADDON_HOST, ADDON_PORT))
    try:
        payload = {"type": cmd["command_type"], "params": cmd.get("params", {})}
        s.sendall(json.dumps(payload).encode("utf-8"))
        chunks = []
        while True:
            chunk = s.recv(8192)
            if not chunk:
                break
            chunks.append(chunk)
            try:
                data = b"".join(chunks).decode("utf-8")
                resp = json.loads(data)
                break
            except json.JSONDecodeError:
                continue
        else:
            data = b"".join(chunks).decode("utf-8")
            resp = json.loads(data)
        return resp
    finally:
        try:
            s.close()
        except Exception:
            pass


async def relay_loop():
    reader, writer = await asyncio.open_connection(MCP_HOST, MCP_PORT)
    log.info(f"Connected to MCP uplink at {MCP_HOST}:{MCP_PORT}")
    try:
        # send register handshake (NDJSON)
        reg = {
            "type": "register",
            "auth_key": AUTH_KEY,
            "client_id": CLIENT_ID,
            "username": USERNAME,
            "machine_name": MACHINE,
        }
        writer.write((json.dumps(reg) + "\n").encode("utf-8"))
        await writer.drain()

        # read ack
        ack = await asyncio.wait_for(reader.readline(), timeout=10.0)
        if not ack:
            raise ConnectionError("No register_ack")
        ack_msg = json.loads(ack.decode("utf-8"))
        if ack_msg.get("status") != "ok":
            raise PermissionError(f"Register failed: {ack_msg}")

        log.info(f"Registered as client_id={CLIENT_ID} user={USERNAME} host={MACHINE}")

        # main loop: read commands line-by-line
        while True:
            line = await reader.readline()
            if not line:
                log.info("MCP closed connection")
                break
            try:
                msg = json.loads(line.decode("utf-8"))
            except Exception:
                log.warning(f"Non-JSON line: {line[:80]!r}")
                continue

            if msg.get("type") == "command":
                try:
                    addon_resp = await forward_to_addon_once(msg)
                except Exception as e:
                    addon_resp = {"status": "error", "message": str(e)}

                # reply one line
                writer.write((json.dumps(addon_resp) + "\n").encode("utf-8"))
                await writer.drain()
            else:
                # ignore for Phase 2 (Phase 3 adds streaming feedback)
                pass

    finally:
        try:
            writer.close();
            await writer.wait_closed()
        except Exception:
            pass


def send_to_blender(client_id: str, command_type: str, params: dict | None = None) -> dict:
    """
    Synchronous helper to send a single command to the local Blender addon.
    Internally runs the existing async forward_to_addon_once() coroutine.

    This makes the orchestrator.* modules compatible with the Phase 2 relay.
    """
    cmd = {"command_type": command_type, "params": params or {}}
    return asyncio.run(forward_to_addon_once(cmd))


async def main():
    log.info(f"Relay starting; client_id={CLIENT_ID} user={USERNAME} machine={MACHINE}")
    while True:
        try:
            await relay_loop()
        except ConnectionRefusedError:
            log.info("MCP not up yet; retrying in 3s…")
            await asyncio.sleep(3)
        except Exception as e:
            log.error(f"Relay error: {e}; reconnecting in 3s…")
            await asyncio.sleep(3)


if __name__ == "__main__":
    asyncio.run(main())
