"""The surface mcp-gateway's servers/smart_oil.py uses from client.py and parse.py.

The gateway loads both files by path from this checkout at runtime and its CI
only runs on gateway pushes, so a change here can break the live gateway with
nothing red. Keep this in step with servers/smart_oil.py.
"""

import inspect
import json
import subprocess
import sys
from pathlib import Path

import client
import parse

ROOT = Path(__file__).resolve().parents[1]


def params(fn):
    return [p for p in inspect.signature(fn).parameters if p != "self"]


def test_client_surface():
    assert params(client.SmartOilClient.__init__)[:2] == ["username", "password"]
    assert params(client.SmartOilClient.get_tanks) == []
    assert params(client.SmartOilClient.get_graph_data) == ["tank"]
    assert issubclass(client.SmartOilError, Exception)
    assert issubclass(client.SmartOilAuthError, client.SmartOilError)


def test_parse_surface():
    assert params(parse.tank_status) == ["tank", "now"]
    assert params(parse.usage_history) == ["tank", "graph", "include_daily_levels"]


# Run in an isolated interpreter (-I, cwd outside the repo) so a sibling import
# such as `import parse` inside client.py, which works under pytest's
# pythonpath but not for the gateway, fails here.
LOAD_BY_PATH = """
import importlib.util, json, sys, time
from pathlib import Path

root = Path(sys.argv[1])

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod

client = load("smart_oil_client", root / "src" / "client.py")
parse = load("smart_oil_parse", root / "src" / "parse.py")
c = client.SmartOilClient("user@example.com", "pw")
c.close()
fx = root / "tests" / "fixtures"
tank = json.loads((fx / "tanks_list.json").read_text())["tanks"][0]
graph = json.loads((fx / "graph_data.json").read_text())
status = parse.tank_status(tank, time.time())
history = parse.usage_history(tank, graph, include_daily_levels=True)
json.dump({"status": status, "history": history}, sys.stdout)
"""


def test_gateway_style_load_by_path(tmp_path):
    out = subprocess.run([sys.executable, "-I", "-c", LOAD_BY_PATH, str(ROOT)],
                         cwd=tmp_path, capture_output=True, text=True, check=True)
    result = json.loads(out.stdout)
    assert result["status"]["tank_name"] == "Basement"
    assert result["status"]["gallons"] == 137.5
    assert "daily_levels" in result["history"]
