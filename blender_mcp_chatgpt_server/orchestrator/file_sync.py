import os, tempfile, base64

_data_dir = os.path.join(tempfile.gettempdir(), "mcp_blender_tmp")
os.makedirs(_data_dir, exist_ok=True)

def save_temp_file(filename: str, data: bytes) -> str:
    """Save data bytes to a temp folder and return full path."""
    path = os.path.join(_data_dir, filename)
    with open(path, "wb") as f:
        f.write(data)
    return path

def read_temp_file(filename: str) -> str:
    """Read file and return Base64 string."""
    path = os.path.join(_data_dir, filename)
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")

def get_file_path(filename: str) -> str:
    """Return absolute path of saved file."""
    return os.path.join(_data_dir, filename)
