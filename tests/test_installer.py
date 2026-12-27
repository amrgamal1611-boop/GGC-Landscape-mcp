import json
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "installer"))
import setup_app as s


@pytest.fixture
def pc(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "Local"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "Roaming"))
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    monkeypatch.setattr(s, "register", lambda *_: None)
    with zipfile.ZipFile(tmp_path / "server.zip", "w") as z:
        z.writestr("villa-landscape-mcp.exe", "x")
    dirs = [tmp_path / "Roaming/Claude", tmp_path / "Local/Packages/Claude_abc/LocalCache/Roaming/Claude"]
    for d in dirs:
        d.mkdir(parents=True)
    return dirs


def test_install_keeps_other_servers_then_removes(pc):
    old = {"theme": "dark", "mcpServers": {"autocad": {"command": "a"}}}
    before = {"theme": "dark", "mcpServers": {"autocad": {"command": "a"}, "villa": {"command": str(s.server())}}}  # installed by 0.1.1
    (pc[0] / s.CONFIG).write_text(json.dumps(before), "utf-8-sig")
    s.install("شركة تجريبية")
    for d in pc:
        new = json.loads((d / s.CONFIG).read_text("utf-8"))
        assert "villa" not in new["mcpServers"]
        assert new["mcpServers"][s.KEY]["command"] == str(s.server())
        assert new["mcpServers"][s.KEY]["env"]["VILLA_MCP_COMPANY"] == "شركة تجريبية"
    assert json.loads((pc[0] / s.CONFIG).read_text("utf-8"))["mcpServers"]["autocad"] == {"command": "a"}
    assert list(pc[0].glob("*.backup-*.json")) and s.server().exists()
    s.install()  # a second run is an update
    s.uninstall()
    assert json.loads((pc[0] / s.CONFIG).read_text("utf-8")) == old and not s.server().exists()


def test_broken_config_is_left_alone(pc):
    (pc[0] / s.CONFIG).write_text("{broken", "utf-8")
    with pytest.raises(ValueError):
        s.install()
    assert (pc[0] / s.CONFIG).read_text("utf-8") == "{broken" and not s.server().exists()


def test_no_claude(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    with pytest.raises(RuntimeError, match="not found"):
        s.install()
