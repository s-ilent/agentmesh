"""Single entry point for common host-side AgentMesh commands."""
import runpy
import subprocess
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
SPECIALIST_COMMANDS={'bim':'bim/build.py','plant':'plantlab/plant.py','garment-field':'fitting/geometry/build_field.py','garment-fit':'fitting/geometry/solver.py','robust-weights':'fitting/weights/robust_weights_runtime.py'}
COMMANDS={
 'specialists':'specialists.py',
 'curiomesh-turbo':'curiomesh_turbo.py','autouv':'autouv_runtime.py','uvunwrap':'uvunwrap_runtime.py','trimesh':'trimesh_runtime.py','gltf-validator':'gltf_validator_runtime.py','xatlas':'xatlas_runtime.py','build123d':'build123d_runtime.py','material-maker':'material_maker.py','chart-mask':'chart_mask.py','compare-runtime':'compare_runtime.py','extend':'extend_workspace.py','probe':'probe_toolkits.py','sources':'acquire_sources.py','setup':'setup_backends.py','build':'build_game_asset.py','doctor':'agentmesh_doctor.py','qualify':'qualify_agentmesh.py',
 'cad':'build_cad.py','profile':'build_profile.py','roof':'build_roof.py',
 'tiles':'build_surface_tiles.py','texture':'build_texture_tile.py','trim':'build_trim.py',
 'reference':'fit_reference.py','multiview':'fit_multiview.py','compare':'compare_reference.py','compare-masks':'compare_masks.py','photo-review':'photo_review.py','photo-iterations':'compare_photo_iterations.py',
 'collision':'build_polyhedral_collision.py','coacd-collision':'build_coacd_collision.py','prism-collision':'build_collision.py',
 'box-collision':'build_orthogonal_collision.py','deform':'deform_mesh.py',
 'retopology':'retopologize_planar.py','seams':'split_chart_seams.py',
 'modules':'build_modules.py','components':'build_components.py','bevel-parent':'recover_bevel_parent.py','register':'register_mesh.py','fit':'fit_mesh.py','pose-fit':'fit_poses.py','correctives':'fit_correctives.py',
}
COMMAND_GROUPS = (
    ("Setup and qualification", (
        ("doctor", "Host; optional Blender", "Check available dependencies, not execution quality"),
        ("sources", "Host; Git for fetch", "List, verify, collect or unpack pinned sources"),
        ("setup", "Host; optional native compiler", "Provision a fresh workspace"),
        ("extend", "Host", "Add pinned source toolkits to a workspace"),
        ("probe", "Workspace; Blender for addons", "Exercise selected upstream operations"),
        ("qualify", "Host; Blender for bakes", "Run selected regression suite"),
        ("specialists", "Host; selected engine", "Discover and provision optional specialist tools"),
    )),
    ("Build and surface authoring", (
        ("build", "Host + Blender", "Construct editable HIGH/LOW meshes; optionally bake/export"),
        ("cad", "Host + CadQuery", "Build measured CAD solids and tessellations"),
        ("profile", "Host", "Extrude measured planar profiles and holes"),
        ("roof", "Host", "Construct supported convex/orthogonal roofs"),
        ("modules", "Host; Blender to build", "Generate measured module assemblies"),
        ("components", "Host; Blender to build", "Generate manufactured components and manifests"),
        ("bevel-parent", "Host", "Recover supported convex pre-bevel parent"),
        ("retopology", "Host", "Simplify supported planar geometry"),
        ("deform", "Host", "Deform a mesh with explicit constraints"),
        ("seams", "Host", "Subdivide geometry on specified chart boundaries"),
        ("tiles", "Host", "Generate chart-conforming surface tiles"),
        ("texture", "Host", "Generate periodic PBR texture tiles"),
        ("trim", "Host; Blender for export", "Prepare shared trim artwork/geometry"),
    )),
    ("Collision, fitting and reference", (
        ("collision", "Host", "Partition a supported polyhedral solid"),
        ("prism-collision", "Host", "Decompose supported prismatic shapes"),
        ("box-collision", "Host", "Decompose orthogonal solids into boxes"),
        ("coacd-collision", "Workspace + CoACD binary", "Generate guarded approximate convex hulls"),
        ("register", "Host", "Register aligned mesh candidates"),
        ("fit", "Host", "Nonrigid surface fitting with explicit correspondence"),
        ("pose-fit", "Host; Blender for capture/apply", "Fit rest geometry against named poses"),
        ("correctives", "Host; Blender for capture/apply", "Fit pose-dependent corrective shapes"),
        ("reference", "Host", "Calibrate a reference and metric feature measurements"),
        ("multiview", "Host + OpenCV", "Calibrate multiple measured views"),
        ("compare", "Host", "Compare model landmarks to calibrated references"),
        ("compare-masks", "Host", "Compare geometry silhouette masks"),
        ("photo-review", "Host + Blender", "Review model against a reference photograph"),
        ("photo-iterations", "Host + Blender", "Compare revisions with locked camera settings"),
    )),
    ("Atlas and runtime verification", (
        ("chart-mask", "Host; original bake folder", "Generate permission mask from original UV charts"),
        ("compare-runtime", "Host", "Compare static GLB geometry, bindings and map pixels"),
        ("gltf-validator", "Workspace + Dart runtime", "Run original Khronos GLB validator"),
    )),
    ("Optional upstream engines", (
        ("build123d", "Workspace + isolated CAD runtime", "Install/run original build123d BRep tools"),
        ("trimesh", "Workspace + isolated Python runtime", "Install/run original Trimesh operations"),
        ("xatlas", "Workspace + compiled binding", "Unwrap and pack geometry with original xatlas"),
        ("uvunwrap", "Host + acquired wheel; Blender for apply", "Use original compression-aligned UV unwrapper"),
        ("autouv", "Host + isolated engine", "Generate low-seam UV candidates"),
        ("curiomesh-turbo", "Workspace + native CurioMesh", "Run original accelerated retopology backend"),
        ("material-maker", "Workspace + Godot runtime", "Export PBR maps from original procedural graphs"),
    )),
    ("Specialist projects", (
        ("bim", "BIM specialist environment", "Construct and validate shared-boundary building models"),
        ("plant", "Plant Lab + selected engine", "Author procedural plants and export candidates"),
        ("garment-field", "Fitting Lab environment", "Build garment correspondence field"),
        ("garment-fit", "Fitting Lab environment", "Fit garment geometry with supplied field"),
        ("robust-weights", "Fitting Lab + native backend", "Run surface-aware skin weight transfer"),
    )),
)

def print_help():
    """Display the complete grouped catalogue without importing backends."""
    print("Usage: python am.py [--workspace DIR] COMMAND [ARGS...]")
    print("       python am.py --workspace DIR exec PROGRAM [ARGS...]")
    print("\nRun COMMAND --help for arguments. See AGENT_QUICKSTART.md for a first build.")
    for group, commands in COMMAND_GROUPS:
        print("\n" + group + ":")
        for name, backend, summary in commands:
            print(f"  {name:<19} {summary}")
    print("\nDetailed task index and evidence: docs/COMMANDS.md")
    print("Workspace setup: docs/SETUP.md; regression coverage: docs/TESTS.md")


def main():
    if len(sys.argv)>1 and sys.argv[1]=="--workspace":
        if len(sys.argv)<4:
            raise SystemExit("Usage: am.py --workspace DIR COMMAND [ARGS...]")
        from agentmesh.workspace import environment
        try:
            env=environment(sys.argv[2])
        except (OSError,ValueError) as exc:
            raise SystemExit(f"Workspace error: {exc}") from None
        args=sys.argv[3:]
        if args[0]=="exec":
            if len(args)<2:
                raise SystemExit("Usage: am.py --workspace DIR exec PROGRAM [ARGS...]")
            command=args[1:]
        else:
            command=[sys.executable,*(["-S"] if sys.flags.no_site else []),str(ROOT/"am.py"),*args]
        try:
            raise SystemExit(subprocess.run(command,env=env).returncode)
        except OSError as exc:
            raise SystemExit(f"Could not start workspace command: {exc}") from None
    if len(sys.argv)<2 or sys.argv[1] in ('-h','--help'):
        print_help()
        return
    name=sys.argv[1]
    if name in SPECIALIST_COMMANDS:
        raise SystemExit(subprocess.run([sys.executable,str(ROOT/'specialists'/SPECIALIST_COMMANDS[name]),*sys.argv[2:]]).returncode)
    if name not in COMMANDS:raise SystemExit('Unknown command: '+name+' (see am.py --help)')
    path=ROOT/'tools'/COMMANDS[name];sys.argv=[str(path),*sys.argv[2:]]
    runpy.run_path(str(path),run_name='__main__')
if __name__=='__main__':main()
