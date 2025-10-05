#!/usr/bin/env python3
"""
Blender MCP Server for ChatGPT – Phase 2 (Public, multi-client, auth)
- Public FastMCP HTTP endpoint for ChatGPT Desktop
- Uplink TCP listener (NDJSON) for relay clients from Blender machines
- Registration handshake with AUTH_KEY + client_id + username/machine
- Multi-client routing: tools accept optional client_id
- Fallback to local addon socket only if no relay found (dev convenience)

No changes to the Blender addon required.
"""

from mcp.server.fastmcp import FastMCP, Context
import socket, json, asyncio, logging, os, platform
from dataclasses import dataclass
from contextlib import asynccontextmanager
from typing import Dict, Any, AsyncIterator, Optional
from datetime import datetime
from orchestrator.file_sync import read_temp_file, get_file_path
from orchestrator.scene_tasks import render_scene, import_asset
from orchestrator.job_manager import submit_job, get_job_status

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
log = logging.getLogger("BlenderMCP-ChatGPT")

# ---------- Config ----------
DEFAULT_ADDON_HOST = os.getenv("BLENDER_HOST", "localhost")
DEFAULT_ADDON_PORT = int(os.getenv("BLENDER_PORT", "9876"))

MCP_HTTP_HOST = os.getenv("MCP_HOST", "0.0.0.0")
MCP_HTTP_PORT = int(os.getenv("MCP_PORT", "8000"))
MCP_HTTP_PATH = os.getenv("MCP_PATH", "/mcp")

MCP_UPLINK_HOST = os.getenv("MCP_UPLINK_HOST", "0.0.0.0")
MCP_UPLINK_PORT = int(os.getenv("MCP_UPLINK_PORT", "9000"))

AUTH_KEY = os.getenv("AUTH_KEY", "password").strip()


@dataclass
class BlenderConnection:
    host: str = DEFAULT_ADDON_HOST
    port: int = DEFAULT_ADDON_PORT
    sock: Optional[socket.socket] = None

    def connect(self) -> bool:
        if self.sock:
            return True
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(10.0)
            self.sock.connect((self.host, self.port))
            log.info(f"[fallback] connected to addon at {self.host}:{self.port}")
            return True
        except Exception as e:
            log.warning(f"[fallback] connect failed: {e}")
            self.sock = None
            return False

    def close(self):
        if self.sock:
            try:
                self.sock.close()
            finally:
                self.sock = None

    def _recv_full_json(self) -> dict:
        chunks = []
        self.sock.settimeout(20.0)
        while True:
            chunk = self.sock.recv(8192)
            if not chunk:
                break
            chunks.append(chunk)
            try:
                data = b"".join(chunks).decode("utf-8")
                return json.loads(data)
            except json.JSONDecodeError:
                continue
        data = b"".join(chunks).decode("utf-8")
        return json.loads(data)

    def send_command(self, cmd_type: str, params: Dict[str, Any] | None = None) -> Dict[str, Any]:
        if not self.sock and not self.connect():
            raise ConnectionError("Addon not reachable.")
        payload = {"type": cmd_type, "params": params or {}}
        self.sock.sendall(json.dumps(payload).encode("utf-8"))
        resp = self._recv_full_json()
        if resp.get("status") == "error":
            raise RuntimeError(resp.get("message", "Addon error"))
        return resp.get("result", {})


@dataclass
class RelayClient:
    client_id: str
    username: str
    machine_name: str
    ip: str
    reader: asyncio.StreamReader
    writer: asyncio.StreamWriter
    connected_at: datetime

    def to_public_dict(self):
        return {
            "client_id": self.client_id,
            "username": self.username,
            "machine_name": self.machine_name,
            "ip": self.ip,
            "connected_at": self.connected_at.isoformat(timespec="seconds")
        }


_clients: Dict[str, RelayClient] = {}
_clients_lock = asyncio.Lock()


async def start_uplink_server():
    server = await asyncio.start_server(_handle_relay_client, MCP_UPLINK_HOST, MCP_UPLINK_PORT)
    addrs = ", ".join(str(sock.getsockname()) for sock in server.sockets)
    log.info(f"[uplink] listening on {addrs}")
    async with server:
        await server.serve_forever()


async def _handle_relay_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    peer = writer.get_extra_info("peername")
    ip = (peer[0] if isinstance(peer, (tuple, list)) else str(peer)) or "unknown"
    log.info(f"[uplink] inbound connection from {ip}")

    # Expect first line to be register
    try:
        line = await asyncio.wait_for(reader.readline(), timeout=10.0)
        if not line:
            raise ConnectionError("EOF before register")
        reg = json.loads(line.decode("utf-8"))
        if reg.get("type") != "register":
            raise ValueError("first message must be 'register'")
        if AUTH_KEY and reg.get("auth_key") != AUTH_KEY:
            raise PermissionError("invalid auth_key")
        client_id = str(reg.get("client_id") or "").strip()
        if not client_id:
            raise ValueError("missing client_id")
        username = str(reg.get("username") or "").strip() or "unknown"
        machine_name = str(reg.get("machine_name") or "").strip() or "unknown"
    except Exception as e:
        log.warning(f"[uplink] bad register from {ip}: {e}")
        try:
            writer.write(
                (json.dumps({"type": "register_ack", "status": "error", "message": str(e)}) + "\n").encode("utf-8"))
            await writer.drain()
        except Exception:
            pass
        try:
            writer.close();
            await writer.wait_closed()
        except Exception:
            pass
        return

    rc = RelayClient(
        client_id=client_id,
        username=username,
        machine_name=machine_name,
        ip=ip,
        reader=reader,
        writer=writer,
        connected_at=datetime.utcnow()
    )

    async with _clients_lock:
        # replace existing connection if same client_id reconnects
        if client_id in _clients:
            try:
                _clients[client_id].writer.close()
                await _clients[client_id].writer.wait_closed()
            except Exception:
                pass
        _clients[client_id] = rc

    # ack
    try:
        writer.write((json.dumps({"type": "register_ack", "status": "ok"}) + "\n").encode("utf-8"))
        await writer.drain()
    except Exception:
        pass

    log.info(f"[uplink] registered client_id={client_id} user={username} host={machine_name} ip={ip}")

    # hold connection open until EOF
    try:
        await reader.read()
    except Exception as e:
        log.warning(f"[uplink] client {client_id} error: {e}")
    finally:
        async with _clients_lock:
            old = _clients.get(client_id)
            if old and old.writer is writer:
                _clients.pop(client_id, None)
        try:
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass
        log.info(f"[uplink] client disconnected: {client_id}")


async def _send_via_client(client_id: str, command: dict, timeout: float = 60.0) -> dict:
    async with _clients_lock:
        rc = _clients.get(client_id)
    if not rc:
        raise ConnectionError(f"client '{client_id}' not connected")

    # Send one JSON line request
    rc.writer.write((json.dumps(command) + "\n").encode("utf-8"))
    await rc.writer.drain()
    # Read one JSON line response
    line = await asyncio.wait_for(rc.reader.readline(), timeout=timeout)
    if not line:
        raise ConnectionError("client disconnected during response")
    resp = json.loads(line.decode("utf-8"))
    return resp


@asynccontextmanager
async def lifespan(_server: FastMCP) -> AsyncIterator[dict]:
    asyncio.create_task(start_uplink_server())
    log.info("MCP lifespan started; uplink server running")
    try:
        yield {}
    finally:
        log.info("MCP lifespan ended")


mcp = FastMCP("BlenderMCP-ChatGPT",
              lifespan=lifespan,
              host=MCP_HTTP_HOST,
              port=MCP_HTTP_PORT)


async def route_command(cmd_type: str, params: dict | None, client_id: Optional[str]) -> dict:
    if client_id:
        resp = await _send_via_client(client_id, {"type": "command", "command_type": cmd_type, "params": params or {}})
        if resp.get("status") == "error":
            raise RuntimeError(resp.get("message", "relay error"))
        return resp.get("result", {})

    async with _clients_lock:
        keys = list(_clients.keys())
    if len(keys) == 1:
        only = keys[0]
        resp = await _send_via_client(only, {"type": "command", "command_type": cmd_type, "params": params or {}})
        if resp.get("status") == "error":
            raise RuntimeError(resp.get("message", "relay error"))
        return resp.get("result", {})

    if len(keys) == 0:
        bc = BlenderConnection()
        if bc.connect():
            try:
                res = bc.send_command(cmd_type, params or {})
                return res
            finally:
                bc.close()
        raise RuntimeError("no relay connected; fallback addon not reachable")
    else:
        raise RuntimeError("multiple relays connected; please specify client_id")


@mcp.tool()
async def list_clients(ctx: Context) -> str:
    """List connected Blender clients (relays)."""
    async with _clients_lock:
        data = [rc.to_public_dict() for rc in _clients.values()]
    return json.dumps({"count": len(data), "clients": data}, indent=2)


@mcp.tool()
async def get_scene_info(ctx: Context, client_id: str | None = None) -> str:
    try:
        res = await route_command("get_scene_info", {}, client_id)
        return json.dumps(res, indent=2)
    except Exception as e:
        return f"Error: {e}"


@mcp.tool()
async def get_object_info(ctx: Context, object_name: str, client_id: str | None = None) -> str:
    try:
        res = await route_command("get_object_info", {"name": object_name}, client_id)
        return json.dumps(res, indent=2)
    except Exception as e:
        return f"Error: {e}"


@mcp.tool()
async def execute_blender_code(ctx: Context, code: str, client_id: str | None = None) -> str:
    try:
        res = await route_command("execute_code", {"code": code}, client_id)
        return f"Code executed: {res.get('result', '')}"
    except Exception as e:
        return f"Error: {e}"


@mcp.tool()
async def ping_blender(ctx: Context, client_id: str | None = None) -> str:
    try:
        await route_command("get_scene_info", {}, client_id)
        return "ok"
    except Exception as e:
        return f"error: {e}"


@mcp.tool()
async def render_current_scene(ctx: Context, client_id: str, filename: str = "render.png"):
    """Render the active Blender scene."""
    job_id = await submit_job(render_scene(client_id, filename))
    return f"Render job queued: {job_id}"


@mcp.tool()
def get_render_status(ctx: Context, job_id: str):
    """Get render job status."""
    return json.dumps(get_job_status(job_id), indent=2)


@mcp.tool()
async def import_model_from_url(ctx: Context, client_id: str, url: str):
    """Import 3D model or asset into Blender."""
    job_id = await submit_job(import_asset(client_id, url))
    return f"Import job queued: {job_id}"


@mcp.tool()
def get_render_result(ctx: Context, filename: str = "render.png"):
    """
    Return the rendered image as Base64 string.
    ChatGPT can display this inline as an image.
    """
    try:
        path = get_file_path(filename)
        data = read_temp_file(filename)
        return json.dumps({
            "status": "ok",
            "filename": filename,
            "path": path,
            "base64": data
        })
    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": str(e)
        })


@asynccontextmanager
async def lifespan(_server: FastMCP) -> AsyncIterator[dict]:
    asyncio.create_task(start_uplink_server())
    log.info("MCP lifespan started; uplink server running")
    try:
        yield {}
    finally:
        log.info("MCP lifespan ended")


# IMPORTANT: Do NOT pass host/port/path here (your FastMCP build doesn't accept them)
mcp = FastMCP("BlenderMCP-ChatGPT", lifespan=lifespan)


def main():
    print("Starting Blender MCP Server (Phase 2: public, multi-client, auth)…")
    print(f"HTTP:   http://{MCP_HTTP_HOST}:{MCP_HTTP_PORT}{MCP_HTTP_PATH}")
    print(f"UPLINK: tcp://{MCP_UPLINK_HOST}:{MCP_UPLINK_PORT}")
    if AUTH_KEY:
        print("AUTH:   AUTH_KEY is set (required)")
    else:
        print("AUTH:   AUTH_KEY not set (dev mode, no auth)")
    # Run with no args — your fastmcp version expects this
    mcp.run()


if __name__ == "__main__":
    main()
