"""Direct, process-local access to pinned upstream toolkit APIs.

Use with the directories produced by AgentMesh setup. No global install or
automatic addon enable. Loading third-party code is an explicit operation.
"""
import importlib
import importlib.util
import os
from pathlib import Path
import sys

# toolkit name: environment variable, import directory, module, addon support
TOOLKITS = {
    "OmooNodes": ("AGENTMESH_CONSTRUCTION_SRC", "OmooNodes/OmooNodes/src", "omoonodes", False),
    "BoltFactory": ("AGENTMESH_CONSTRUCTION_SRC", "BoltFactory/BoltFactory", "source", True),
    "tissue": ("AGENTMESH_CONSTRUCTION_SRC", "tissue", "tissue", True),
    "simple_collider": ("AGENTMESH_CONSTRUCTION_SRC", "simple_collider", "simple_collider", False),
    "NodeToPython": ("AGENTMESH_CONSTRUCTION_SRC", "NodeToPython/NodeToPython", "NodeToPython", True),
    "uv-toolkit": ("AGENTMESH_UPSTREAM_SRC", "uv-toolkit/uv-toolkit", "uv_toolkit", True),
    "CurioMesh": ("AGENTMESH_UPSTREAM_SRC", "CurioMesh", "CurioMesh", True),
    "ucupaint": ("AGENTMESH_UPSTREAM_SRC", "ucupaint", "ucupaint", True),
}


def location(name):
    env, relative, module, _ = TOOLKITS[name]
    base = os.environ.get(env)
    if not base:
        raise RuntimeError(f"{name}: set {env} from the provisioned workspace")
    directory = (Path(base) / relative).resolve(strict=True)
    expected = (directory / module / "__init__.py").resolve(strict=True)
    if not expected.is_file() or not expected.is_relative_to(directory):
        raise RuntimeError(f"{name}: invalid pinned package location")
    return directory, module, expected


def status():
    """Check source paths without importing any third-party code."""
    result = {}
    for name, (env, relative, module, addon) in TOOLKITS.items():
        row = dict(env=env, relative=relative, module=module, addon_enable=addon,
                   files_present=False, execution_qualified=False)
        try:
            _, _, expected = location(name)
            row.update(files_present=True, path=str(expected))
        except (OSError, RuntimeError) as exc:
            row["error"] = str(exc)
        result[name] = row
    return result


def load(name):
    """Return the original upstream module; reject a shadowing installation."""
    directory, module, expected = location(name)
    sys.path.insert(0, str(directory))
    try:
        spec = importlib.util.find_spec(module)
        if spec is None or not spec.origin or Path(spec.origin).resolve() != expected:
            raise RuntimeError(f"{name}: conflicting module {module}; use a fresh Blender process")
        result = importlib.import_module(module)
        if Path(result.__file__).resolve() != expected:
            raise RuntimeError(f"{name}: import escaped pinned package")
        return result
    except BaseException:
        sys.path.remove(str(directory))
        raise


def enable(name):
    """Enable an explicitly supported addon in this Blender process only.

    Use isolated Blender user resources for addon work; some upstream addons
    may write local settings. This function does not save preferences.
    """
    if not TOOLKITS[name][3]:
        raise ValueError(f"{name}: use direct library APIs, not addon operators")
    mod = load(name)
    import addon_utils
    import bpy
    if not getattr(mod, "__addon_enabled__", False):
        if addon_utils.enable(mod.__name__, default_set=True, persistent=False) is not mod:
            raise RuntimeError(f"{name}: addon enable failed")
    if mod.__name__ not in bpy.context.preferences.addons:
        raise RuntimeError(f"{name}: addon preferences missing; use a fresh process")
    return mod
