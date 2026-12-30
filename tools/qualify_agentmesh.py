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

import argparse,json,os,shutil,subprocess,sys,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
HOST=["test_acquisition.py","test_command_catalogue.py","test_source_tar_pins.py","test_stamp_materials.py","test_stamp_orm.py","test_chart_mask.py","test_runtime_compare.py","test_collect_sources.py","test_workspace.py","test_extend_workspace.py","test_probe_toolkits.py","test_orm.py","test_qualification_runner.py","test_polyhedral_roofs.py","test_orthogonal_collision.py","test_collision_deform.py",
      "test_cad_spatial_profiles.py","test_softgoods_roof_trim.py","test_multiview_tiles.py","test_topology_texture.py","test_surface_registration.py","test_surfacing.py","test_patch_deform.py","test_registration.py","test_nonrigid.py","test_pose_fit.py","test_corrective.py","test_modules.py","test_components.py","test_visual_compare.py","test_photo_review.py","test_photo_search.py"]
BLENDER=["test_construction_api.py","test_model_authoring.py","test_mesh_inspect.py","test_mesh_patterns.py",
         "test_softgoods_blender.py","test_correspondence_fitting.py","test_cloth_drape.py","test_surface_editing.py","test_subdivision.py","test_patch_deform_blender.py","test_normal_audit.py","test_refine.py","test_recess_detail.py","test_rounded_refine.py","test_belt_detail.py"]
def ao_plan(out,blender,python):
    """Existing standalone AO regressions, ordered by dependencies."""
    test=_ROOT/"tests"
    b=[str(blender),"-b","-t","4","--python-exit-code","1","-P"]
    steps=[
        ("doctor",[*python,str(HERE/"agentmesh_doctor.py"),"--blender",str(blender),
                   "--require","pipeline","--report",str(out/"doctor.json")],["doctor.json"]),
        ("test_orm",[*python,str(test/"test_orm.py")],[]),
    ]
    for name in ("panel-module","panel-ao-isolated","panel-ao-moving","panel-ao-rigid"):
        steps.append(("full-"+name,[*python,str(HERE/"build_game_asset.py"),
                      str(_ROOT/"examples"/(name+".json")),str(out/name),
                      "--blender",str(blender)],
                      [f"{name}/asset-report.json",f"{name}/runtime.glb"]))
    steps.extend([
        ("compare-ao",[*python,str(test/"test_occlusion_release.py"),str(out)],[]),
        ("direct-ao",[*b,str(test/"test_grouped_occlusion_blender.py"),"--",str(out/"direct")],
         ["direct/report.json"]),
        ("review-ao",[*b,str(test/"review_occlusion_blender.py"),"--",str(out/"panel-ao-rigid")],
         ["panel-ao-rigid/review_beauty.png","panel-ao-rigid/review_ao.png"]),
    ])
    return steps

def run(out,blender=None,*,bake=False,timeout=180,native=False,suite="default"):
    if suite not in ("default","ao"):raise ValueError("Unknown qualification suite")
    if suite=="ao" and (not blender or native):raise ValueError("AO suite requires Blender, not --native")
    if timeout<=0:raise ValueError("Invalid timeout")
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False)
    env=os.environ.copy();env.pop("LD_PRELOAD",None)
    checks=[]
    python=[sys.executable]+(["-S"] if sys.flags.no_site else [])
    def execute(name,cmd,artifacts=()):
        start=time.monotonic();log=out/(name+".log")
        with log.open("w") as stream:
            try:
                p=subprocess.run(cmd,cwd=_ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,timeout=timeout)
                code=p.returncode
            except subprocess.TimeoutExpired:
                code=-1;stream.write("\nQualification command timed out.\n")
            except OSError as exc:
                code=-2;stream.write(f"\nCould not start qualification command: {exc}\n")
        missing=[str(p) for p in artifacts if not (out/p).is_file() or (out/p).stat().st_size==0]
        r=dict(name=name,exit_code=code,passes=code==0 and not missing,elapsed_s=round(time.monotonic()-start,3),log=log.name)
        if missing:r["missing_artifacts"]=missing
        checks.append(r);print(json.dumps(r),flush=True)
        return r["passes"]
    if suite=="ao":
        steps=ao_plan(out,blender,python)
        for name,cmd,artifacts in steps:
            if not execute(name,cmd,artifacts):break
        result=dict(suite="ao",checks=checks,all_pass=len(checks)==len(steps) and all(x["passes"] for x in checks),
                    not_run=[name for name,_,_ in steps[len(checks):]],
                    blender_requested=True,full_bakes_requested=True,native_requested=False,
                    all_historical_tests=False,independent_agent_qualification=False)
        (out/"qualification.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
        return result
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
            for name in ("panel-module","service-opening","weathered-panel",
                         "curved-mount","smooth-surface-study"):
                execute("full-"+name,[*python,str(HERE/"build_game_asset.py"),
                        str(_ROOT/"examples"/(name+".json")),str(out/name),
                        "--blender",str(blender)],
                        [f"{name}/asset-report.json",f"{name}/runtime.glb"])
            # Generate CAD inputs in the qualification directory, never the checkout.
            cad_input=out/"cad-input"
            cad_input.mkdir()
            cad_manifest=cad_input/"cad-mount-assembly.json"
            shutil.copyfile(_ROOT/"examples"/cad_manifest.name,cad_manifest)
            if execute("cad-mesh",[*python,str(HERE/"build_cad.py"),
                       str(_ROOT/"examples/cad-mount.json"),str(cad_input/"cad-output")],
                       ["cad-input/cad-output/high.json","cad-input/cad-output/low.json"]):
                execute("full-cad-mount-assembly",[*python,str(HERE/"build_game_asset.py"),
                        str(cad_manifest),str(out/"cad-mount-assembly"),
                        "--blender",str(blender)],
                        ["cad-mount-assembly/asset-report.json","cad-mount-assembly/runtime.glb"])
            # A genuine donor miss must not be repaired by UV raster alignment.
            if (out/"curved-mount/prebake.blend").is_file():
                execute("projection-miss-control",[str(blender),"-b",
                        str(out/"curved-mount/prebake.blend"),"-t","4",
                        "--python-exit-code","1","-P",
                        str(_ROOT/"tests/test_projection_miss.py"),"--",
                        str(out/"projection-miss-control")],
                        ["projection-miss-control/negative-control.json"])
            if all((out/name/'asset-report.json').is_file() for name in ('panel-module','weathered-panel')):
                execute('surface-mask-bake',[*python,str(_ROOT/'tests/test_surface_mask_bake.py'),str(out/'weathered-panel'),str(out/'panel-module')])
    result=dict(checks=checks,all_pass=all(x["passes"] for x in checks),
                blender_requested=bool(blender),full_bakes_requested=bake,native_requested=native,all_historical_tests=False)
    (out/"qualification.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("out",type=Path);p.add_argument("--blender")
    p.add_argument("--suite",choices=("default","ao"),default="default",help="Run the legacy selected suite or the focused standalone AO regression");p.add_argument("--native",action="store_true",help="Also test the provisioned meshoptimizer backend");p.add_argument("--bake",action="store_true");p.add_argument("--timeout",type=int,default=180);a=p.parse_args()
    if (a.bake or a.native or a.suite=="ao") and not a.blender:raise ValueError("--bake/--native/--suite ao requires --blender")
    if a.timeout<=0:raise ValueError("Invalid timeout")
    r=run(a.out,a.blender,bake=a.bake,timeout=a.timeout,native=a.native,suite=a.suite)
    if not r["all_pass"]:raise SystemExit(2)
