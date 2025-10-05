# Blender MCP Server for ChatGPT

This is a ChatGPT-compatible version of the Blender MCP server that allows ChatGPT Desktop to control Blender through the Model Context Protocol (MCP).

## 🚀 Quick Start

### 1. Install Dependencies

```bash
pip install fastmcp
```

### 2. Setup ChatGPT Configuration

Run the setup script:

```bash
python setup_chatgpt.py
```

This will:
- Install required dependencies
- Create ChatGPT Desktop configuration
- Set up environment variables

### 3. Start Blender with MCP Addon

1. Open Blender
2. Go to Edit > Preferences > Add-ons
3. Install the `addon.py` file from this repository
4. Enable the "Interface: Blender MCP" addon
5. In the 3D View sidebar (press N), find the "BlenderMCP" tab
6. Click "Connect to Claude" (this starts the socket server)

### 4. Run the MCP Server

```bash
python blender_mcp_chatgpt.py
```

The server will start on `http://127.0.0.1:8000/mcp`

### 5. Configure ChatGPT Desktop

The setup script creates a configuration file, but you may need to manually configure ChatGPT Desktop to use the MCP server.

## 🔧 Manual Configuration

### ChatGPT Desktop Configuration

Create or edit the ChatGPT Desktop configuration file:

**Windows**: `%APPDATA%\OpenAI\ChatGPT\mcp_config.json`
**macOS**: `~/Library/Application Support/OpenAI/ChatGPT/mcp_config.json`

```json
{
  "mcpServers": {
    "blender": {
      "command": "python",
      "args": ["C:\\path\\to\\blender_mcp_chatgpt.py"],
      "env": {
        "BLENDER_HOST": "localhost",
        "BLENDER_PORT": "9876"
      }
    }
  }
}
```

## 🛠️ Available Tools

The MCP server exposes the following tools to ChatGPT:

### Core Blender Tools
- `get_scene_info()` - Get detailed scene information
- `get_object_info(object_name)` - Get information about specific objects
- `get_viewport_screenshot(max_size)` - Capture viewport screenshots
- `execute_blender_code(code)` - Execute Python code in Blender

### Asset Integration
- **PolyHaven**: Download HDRIs, textures, and models
- **Sketchfab**: Search and download 3D models
- **Hyper3D Rodin**: Generate 3D models from text prompts

### Asset Management
- `get_polyhaven_status()` - Check PolyHaven integration
- `search_polyhaven_assets(asset_type, categories)` - Search PolyHaven
- `download_polyhaven_asset(asset_id, asset_type, resolution)` - Download assets
- `get_sketchfab_status()` - Check Sketchfab integration
- `search_sketchfab_models(query, categories, count)` - Search Sketchfab
- `download_sketchfab_model(uid)` - Download Sketchfab models
- `get_hyper3d_status()` - Check Hyper3D integration
- `generate_hyper3d_model_via_text(text_prompt, bbox_condition)` - Generate models
- `poll_rodin_job_status(subscription_key)` - Check generation status
- `import_generated_asset(name, task_uuid)` - Import generated models

## 🎯 Usage Examples

Once configured, you can ask ChatGPT to:

- "Create a low poly scene with a dragon and treasure"
- "Add realistic lighting using PolyHaven HDRIs"
- "Generate a 3D model of a garden gnome using Hyper3D"
- "Search for furniture models on Sketchfab"
- "Take a screenshot of the current scene"
- "Create materials and apply them to objects"

## 🔍 Troubleshooting

### Connection Issues
- Make sure Blender is running with the MCP addon enabled
- Verify the socket server is running (check Blender console)
- Ensure the MCP server can connect to Blender on localhost:9876

### ChatGPT Not Recognizing Tools
- Check ChatGPT Desktop configuration
- Restart ChatGPT Desktop after configuration changes
- Verify the MCP server is running on the correct port

### Asset Download Issues
- Check if PolyHaven/Sketchfab integrations are enabled in Blender
- Verify API keys are configured (for Sketchfab/Hyper3D)
- Check internet connection for asset downloads

## 🌐 Environment Variables

- `BLENDER_HOST` - Blender socket server host (default: localhost)
- `BLENDER_PORT` - Blender socket server port (default: 9876)

### MCP server bind settings (for cloud / fastmcp.cloud)

- `MCP_HOST` - Interface to bind (default: `0.0.0.0` for cloud)
- `MCP_PORT` - Port to bind (default: `8000`)
- `MCP_PATH` - HTTP path (default: `/mcp`)

If you deploy on a platform like `fastmcp.cloud`, set these according to the platform’s assigned host/port.

## ☁️ Deploying on fastmcp.cloud

1. Point the repo to `fastmcp.cloud` and configure build to run `python blender_mcp_chatgpt.py`.
2. Ensure `MCP_HOST`, `MCP_PORT`, `MCP_PATH` are set by the platform or in your project settings.
3. Important: The server must reach your local Blender addon socket at `BLENDER_HOST:BLENDER_PORT`.
   - If Blender runs on your local machine, a cloud server cannot access `localhost:9876` directly.
   - Solutions:
     - Run Blender and the MCP server on the same machine (local or a remote VM with Blender).
     - Or expose the Blender addon socket to the internet via a secure tunnel (e.g., `cloudflared`, `ngrok`) and set `BLENDER_HOST` to that public host.
   - Validate connectivity with a simple TCP test from the MCP container to `BLENDER_HOST:BLENDER_PORT`.

## 📝 Notes

- This version uses HTTP transport instead of stdio for better ChatGPT compatibility
- The server runs on `http://127.0.0.1:8000/mcp` by default
- All original Blender MCP functionality is preserved
- Compatible with ChatGPT Desktop and other MCP clients

## 🤝 Contributing

This is based on the original [blender-mcp](https://github.com/ahujasid/blender-mcp) project by Siddharth Ahuja, adapted for ChatGPT integration.

## 📄 License

MIT License - see LICENSE file for details.

