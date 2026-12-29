"""Single entry point for common host-side AgentMesh commands."""
import argparse,runpy,subprocess,sys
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
        p=argparse.ArgumentParser(description='AgentMesh host commands. Run am.py COMMAND --help for options.', epilog='For existing .blend assets, see AGENT_QUICKSTART.md: use agentmesh APIs inside Blender and retain the original production build/bake workflow.')
        p.add_argument('--workspace', metavar='DIR', help='Load a provisioned setup.json before COMMAND; also supports exec PROGRAM [ARGS...]')
        p.add_argument('command',choices=[*COMMANDS,*SPECIALIST_COMMANDS]);p.print_help();return
    name=sys.argv[1]
    if name in SPECIALIST_COMMANDS:
        raise SystemExit(subprocess.run([sys.executable,str(ROOT/'specialists'/SPECIALIST_COMMANDS[name]),*sys.argv[2:]]).returncode)
    if name not in COMMANDS:raise SystemExit('Unknown command: '+name+' (see am.py --help)')
    path=ROOT/'tools'/COMMANDS[name];sys.argv=[str(path),*sys.argv[2:]]
    runpy.run_path(str(path),run_name='__main__')
if __name__=='__main__':main()
