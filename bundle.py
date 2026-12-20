"""Assemble only the local runtime and manifest. No collected data or network."""

import hashlib
import json
import tomllib
from pathlib import Path
from zipfile import ZipFile, ZipInfo

project = tomllib.loads(Path("pyproject.toml").read_text())["project"]
version = project["version"]
manifest = {
    "manifest_version": "0.4",
    "name": "batchbrief",
    "display_name": "BatchBrief",
    "version": version,
    "author": {"name": "natezhn"},
    "description": "Plan paginated GitHub and Stack Exchange search jobs against one shared API request budget.",
    "server": {"type": "uv", "entry_point": "start.py"},
    "tools": [
        {
            "name": "plan_batch",
            "description": "Choose page sizes and job order from target counts and observed quota.",
        }
    ],
}
Path("dist").mkdir(exist_ok=True)
path = Path("dist/batchbrief.mcpb")
with ZipFile(path, "w") as archive:
    for name in [
        "NOTICE.txt",
        "batchbrief/__init__.py",
        "batchbrief/core.py",
        "batchbrief/server.py",
    ]:
        archive.writestr(ZipInfo(name), Path(name).read_bytes())
    archive.writestr(
        ZipInfo("start.py"), "from batchbrief.server import main\nmain()\n"
    )
    archive.writestr(ZipInfo("manifest.json"), json.dumps(manifest, indent=2))
    runtime = {k: project[k] for k in ["name", "version", "requires-python"]}
    runtime["dependencies"] = project["optional-dependencies"]["mcp"]
    archive.writestr(
        ZipInfo("pyproject.toml"),
        "[project]\n"
        + "".join(f"{key} = {json.dumps(value)}\n" for key, value in runtime.items()),
    )
print(hashlib.sha256(path.read_bytes()).hexdigest(), path)

repo = project["urls"]["Repository"]
record = {
    "$schema": "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json",
    "name": "io.github.natezhn/batchbrief",
    "title": "BatchBrief",
    "description": manifest["description"],
    "repository": {"url": repo, "source": "github"},
    "version": version,
    "packages": [
        {
            "registryType": "mcpb",
            "identifier": f"{repo}/releases/download/v{version}/{path.name}",
            "fileSha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "transport": {"type": "stdio"},
        }
    ],
}
Path("server.json").write_text(json.dumps(record, indent=2) + "\n")
