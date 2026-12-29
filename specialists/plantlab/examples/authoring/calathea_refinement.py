"""Compare native tropical authoring with a rounded, soft-striped derivative."""
import sys,argparse,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from programming import preset,run_native,review
def run(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    a=preset('treegen','Prayer Plant',42,height=.56,spread=.92,leaf='#39784f',
        tips='#d4e6c3',variation=.18,roughness=.52,detail='closeup',resolution=512,
        natureOverrides={'count':16,'width':.185})
    b=preset('treegen','Prayer Plant',42,height=.56,spread=1.02,leaf='#4a8554',
        tips='#b2cead',variation=.12,roughness=.53,detail='closeup',resolution=512,
        natureOverrides={'count':14,'width':.185})
    here=Path(__file__).resolve().parent
    old=run_native(here/'orbifolia.mjs',a,out/'previous')
    new=run_native(here/'orbifolia_clump.mjs',b,out/'clump')
    review([('Previous native derivative',out/'previous'),('Rounded clump + soft bands',out/'clump')],
           out/'review.png',440,(0,45,90,135))
    return {'previous':old,'clump':new}
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('out',type=Path)
    a=ap.parse_args();print(json.dumps(run(a.out),indent=2))
