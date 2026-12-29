"""Load a trusted setup receipt without executing a shell or addon code."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIRECTORIES = {
    "AGENTMESH_PIPELINE_SRC": "pipeline",
    "AGENTMESH_CONSTRUCTION_SRC": "construction",
    "AGENTMESH_UPSTREAM_SRC": "upstream",
}
NATIVE_FILES = {
    "AGENTMESH_BOOLEAN": "native/agentmesh-boolean",
    "AGENTMESH_MESHOPT": "native/meshoptimizer/build/libmeshoptimizer.so",
}
UV_FILES = {"AGENTMESH_XATLAS": "uv/xatlas_cli"}
MANAGED = {"AGENTMESH_SRC", *DIRECTORIES, *NATIVE_FILES, *UV_FILES}
ALLOWED = MANAGED | {"PYTHONPATH"}


def environment(workspace, *, inherited=None, root=ROOT):
    """Return a child environment from an explicit local setup.json.

    No shell evaluation, installation or global preference modification.
    Existing schema-1 receipts must retain their original workspace path.
    Bind AGENTMESH_SRC to this checkout, not the setup-time checkout.
    The caller must trust the workspace and provisioned code.
    """
    workspace = Path(workspace).expanduser().resolve(strict=True)
    receipt = json.loads((workspace / "setup.json").read_text(encoding="utf-8"))
    if not isinstance(receipt, dict) or type(receipt.get("schema")) is not int or receipt["schema"] != 1 or receipt.get("status") != "provisioned_not_qualified":
        raise ValueError("Expected a schema-1 AgentMesh setup receipt")
    values = receipt.get("environment")
    if not isinstance(values, dict) or set(values) - ALLOWED or any(
        not isinstance(v, str) or not v or "\x00" in v for v in values.values()
    ):
        raise ValueError("Invalid or unsupported setup environment")
    if type(receipt.get("native_requested")) is not bool or type(receipt.get("uv_requested")) is not bool:
        raise ValueError("Missing setup backend flags")
    specialist = receipt.get("specialist_only", False)
    if type(specialist) is not bool or specialist and (receipt["native_requested"] or receipt["uv_requested"]):
        raise ValueError("Invalid specialist-only setup flags")
    directories = {"AGENTMESH_UPSTREAM_SRC": DIRECTORIES["AGENTMESH_UPSTREAM_SRC"]} if specialist else DIRECTORIES
    expected = {"AGENTMESH_SRC", *directories}
    if receipt["native_requested"]:
        expected.update(NATIVE_FILES)
    if receipt["uv_requested"]:
        expected.update(UV_FILES)
        expected.add("PYTHONPATH")
    if set(values) != expected:
        raise ValueError("Setup environment disagrees with provisioned backend flags")

    def checked(value, relative, *, directory):
        p = Path(value)
        if not p.is_absolute() or p != workspace / relative:
            raise ValueError(f"Stale or unexpected setup path: {value}; provision the workspace again")
        p = p.resolve(strict=True)
        if not p.is_relative_to(workspace):
            raise ValueError(f"Setup path escapes workspace: {value}")
        if not (p.is_dir() if directory else p.is_file()):
            raise ValueError(f"Wrong setup path type: {value}")
        return str(p)

    env = dict(os.environ if inherited is None else inherited)
    for key in MANAGED:
        env.pop(key, None)
    env["AGENTMESH_SRC"] = str(Path(root).resolve(strict=True))
    for key, rel in directories.items():
        env[key] = checked(values[key], rel, directory=True)
    for key, rel in {**NATIVE_FILES, **UV_FILES}.items():
        if key in values:
            env[key] = checked(values[key], rel, directory=False)
            if key in {"AGENTMESH_BOOLEAN", "AGENTMESH_XATLAS"} and not os.access(env[key], os.X_OK):
                raise ValueError(f"Setup executable is not executable: {env[key]}")
    if "PYTHONPATH" in values:
        paths = values["PYTHONPATH"].split(os.pathsep)
        if len(paths) != 2 or not Path(paths[1]).name.startswith("AutoUV-"):
            raise ValueError("Invalid setup UV Python paths")
        entries = [
            checked(paths[0], "uv/wheel", directory=True),
            checked(paths[1], "uv/" + Path(paths[1]).name, directory=True),
        ]
        if env.get("PYTHONPATH"):
            entries.append(env["PYTHONPATH"])
        env["PYTHONPATH"] = os.pathsep.join(entries)
    return env
