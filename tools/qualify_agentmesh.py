"""Run independent general construction regression checks in a fresh folder.

No speaker/production fixture optimization, no library or repo writes.
Optional native full-pipeline smoke bakes are explicit.
"""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,json,os,subprocess,sys,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
HOST=["test_polyhedral_roofs.py","test_orthogonal_collision.py","test_collision_deform.py",
      "test_cad_spatial_profiles.py","test_softgoods_roof_trim.py","test_multiview_tiles.py","test_topology_texture.py","test_surface_registration.py","test_surfacing.py","test_patch_deform.py","test_registration.py","test_nonrigid.py","test_pose_fit.py","test_corrective.py","test_modules.py","test_components.py","test_visual_compare.py","test_photo_review.py","test_photo_search.py"]
BLENDER=["test_construction_api.py","test_model_authoring.py","test_mesh_inspect.py","test_mesh_patterns.py",
         "test_softgoods_blender.py","test_correspondence_fitting.py","test_cloth_drape.py","test_surface_editing.py","test_subdivision.py","test_patch_deform_blender.py","test_normal_audit.py","test_refine.py","test_recess_detail.py","test_rounded_refine.py","test_belt_detail.py"]
def run(out,blender=None,*,bake=False,timeout=180,native=False):
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False)
    env=os.environ.copy();env.pop("LD_PRELOAD",None)
    checks=[]
    python=[sys.executable]+(["-S"] if sys.flags.no_site else [])
    def execute(name,cmd):
        start=time.monotonic();log=out/(name+".log")
        with log.open("w") as stream:
            try:
                p=subprocess.run(cmd,cwd=_ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,timeout=timeout)
                code=p.returncode
            except subprocess.TimeoutExpired:code=-1
        r=dict(name=name,exit_code=code,passes=code==0,elapsed_s=round(time.monotonic()-start,3),log=log.name)
        checks.append(r);print(json.dumps(r),flush=True)
    execute("doctor",[*python,str(HERE/"agentmesh_doctor.py"),*(["--blender",str(blender)] if blender else [])])
    for script in HOST:execute(Path(script).stem,[*python,str(_ROOT/"tests"/script)])
    if blender:
        for script in BLENDER:
            execute(Path(script).stem,[str(blender),"-b","-t","4","--python-exit-code","1","-P",str(_ROOT/"tests"/script)])
        execute("test_legacy_asset_entrypoint",[*python,str(_ROOT/"tests/test_legacy_asset_entrypoint.py"),str(blender),str(out/"legacy-entrypoint")])
        execute("test_registration_blender",[str(blender),"-b","-t","4","--python-exit-code","1","-P",str(_ROOT/"tests/test_registration_blender.py"),"--",str(out/"registration-bridge")])
        execute("test_nonrigid_bridge",[*python,str(_ROOT/"tests/test_nonrigid_bridge.py"),str(blender),str(out/"nonrigid-bridge")])
        execute("test_pose_fit_bridge",[*python,str(_ROOT/"tests/test_pose_fit_bridge.py"),str(blender),str(out/"pose-fit-bridge")])
        execute("test_corrective_bridge",[*python,str(_ROOT/"tests/test_corrective_bridge.py"),str(blender),str(out/"corrective-bridge")])
        execute("test_modules_bridge",[*python,str(_ROOT/"tests/test_modules_bridge.py"),str(blender),str(out/"modules-bridge")])
        execute("test_components_bridge",[*python,str(_ROOT/"tests/test_components_bridge.py"),str(blender),str(out/"components-bridge")])
        execute("test_instances",[str(blender),"-b","-t","4","--python-exit-code","1","-P",str(_ROOT/"tests/test_instances.py"),"--",str(out/"instances")])
        execute("test_visual_bridge",[*python,str(_ROOT/"tests/test_visual_bridge.py"),str(blender),str(out/"visual-bridge")])
        execute("test_photo_bridge",[*python,str(_ROOT/"tests/test_photo_bridge.py"),str(blender),str(out/"photo-bridge")])
        execute("test_photo_iterations_bridge",[*python,str(_ROOT/"tests/test_photo_iterations_bridge.py"),str(blender),str(out/"photo-iterations-bridge")])
        if native:
            execute("test_advanced_surface_edit",[str(blender),"-b","-t","4","--python-exit-code","1","-P",str(_ROOT/"tests/test_advanced_surface_edit.py")])
        if bake:
            for name in ("panel-module","service-opening","weathered-panel"):
                execute("full-"+name,[*python,str(HERE/"build_game_asset.py"),str(_ROOT/"examples"/(name+".json")),str(out/name),"--blender",str(blender)])
            if all((out/name/'asset-report.json').is_file() for name in ('panel-module','weathered-panel')):
                execute('surface-mask-bake',[*python,str(_ROOT/'tests/test_surface_mask_bake.py'),str(out/'weathered-panel'),str(out/'panel-module')])
    result=dict(checks=checks,all_pass=all(x["passes"] for x in checks),
                blender_requested=bool(blender),full_bakes_requested=bake,native_requested=native,all_historical_tests=False)
    (out/"qualification.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("out",type=Path);p.add_argument("--blender")
    p.add_argument("--native",action="store_true",help="Also test the provisioned meshoptimizer backend");p.add_argument("--bake",action="store_true");p.add_argument("--timeout",type=int,default=180);a=p.parse_args()
    if (a.bake or a.native) and not a.blender:raise ValueError("--bake/--native requires --blender")
    if a.timeout<=0:raise ValueError("Invalid timeout")
    r=run(a.out,a.blender,bake=a.bake,timeout=a.timeout,native=a.native)
    if not r["all_pass"]:raise SystemExit(2)
