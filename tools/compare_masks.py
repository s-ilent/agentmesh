"""Compare authored reference masks against a calibrated render manifest."""
import sys,json,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image
import numpy as np
from agentmesh.visual_compare import compare,overlay

def binary(path,threshold):
    im=Image.open(path)
    if im.mode not in ("1","L"):raise ValueError("Mask must be explicit single-channel PNG")
    return np.asarray(im.convert("L"))>=threshold

def run(spec,base,render_dir,out):
    render_dir=Path(render_dir);out=Path(out)
    r=json.loads((render_dir/"masks.json").read_text())
    lookup={(i["view"],i["group"]):i for i in r["images"]}
    if not spec["comparisons"]:raise ValueError("No comparisons")
    seen=set();result=[]
    out.mkdir(parents=True,exist_ok=False)
    for i,c in enumerate(spec["comparisons"]):
        key=(c["view"],c["group"])
        if key in seen or key not in lookup:raise ValueError("Unknown or duplicate view/group")
        seen.add(key);row=lookup[key]
        # Verify the exact fixed camera rather than trusting a view name.
        if spec["cameras"][key[0]]!=r["cameras"][key[0]]:raise ValueError("Camera definition mismatch")
        a=binary(base/c["reference_mask"],128);b=binary(render_dir/row["file"],r["mask_threshold"])
        if list(a.shape[::-1])!=row["image_size"]:raise ValueError("Reference dimensions do not match camera")
        valid=binary(base/c["valid_mask"],128) if "valid_mask" in c else None
        im=np.asarray(Image.open(base/c["reference_image"]).convert("RGB")) if "reference_image" in c else None
        metrics,masks=compare(a,b,valid=valid,limits=c.get("limits"))
        name=f"comparison-{i:03d}.png";Image.fromarray(overlay(masks,im)).save(out/name)
        result.append(dict(view=key[0],group=key[1],overlay=name,**metrics))
    verdicts=[x["passes"] for x in result if x["passes"] is not None]
    report=dict(comparisons=result,all_gated_pass=all(verdicts) if verdicts else None,
                gated_count=len(verdicts),ungated_count=len(result)-len(verdicts),
                camera_refitted=False,photometric_comparison=False)
    (out/"comparison.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    return report
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("spec",type=Path);p.add_argument("renders",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    r=run(json.loads(a.spec.read_text()),a.spec.parent,a.renders,a.out)
    print(json.dumps(r,indent=2,allow_nan=False))
    if r["all_gated_pass"] is False:raise SystemExit(2)
