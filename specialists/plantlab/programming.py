"""Python library for trusted task-specific modelling programs; no new DSL."""
from pathlib import Path
import json, subprocess, os, shutil
import plant
from plant_mesh import load, metrics, export_glb
from preview import sheet

def preset(engine,species,seed=42,**overrides):
    spec=plant.envelope(engine,plant.bridge(engine,'recipe',dict(species=species,seed=seed)))
    spec['recipe']=plant.merge(spec['recipe'],overrides)
    return spec

def run_native(program,spec,output,parameters=None):
    """Explicitly execute trusted local JS. Never execute scripts from untrusted recipes."""
    if spec.get('engine')!='treegen':raise ValueError('Native brush program requires TreeGen')
    output=Path(output).resolve();program=Path(program).resolve()
    if output.exists():raise FileExistsError(output)
    if not program.is_file():raise FileNotFoundError(program)
    output.mkdir(parents=True)
    try:
        data=dict(recipe=spec['recipe'],program=str(program),parameters=parameters or {})
        input_file=output/'program_input.json';plant.save(input_file,data)
        result=subprocess.run(['node',str(plant.ROOT/'adapters/bridge.mjs'),'treegen',os.environ.get('PLANT_ENGINES',str(plant.ROOT/'engines')),'program','@'+str(input_file),str(output)],capture_output=True,text=True,timeout=120)
        if result.returncode:raise RuntimeError(result.stderr[-4000:])
        m,parts=load(output);info=metrics(parts)
        plant.save(output/'inspection.json',info)
        plant.save(output/'plant.json',spec)
        plant.save(output/'program_parameters.json',parameters or {})
        export_glb(parts,output/'plant.glb')
        return info
    except Exception:
        shutil.rmtree(output)
        raise

def review(rows,output,size=420,angles=(0,45,90,135)):
    sheet([(name,load(path)[1]) for name,path in rows],output,size,angles)
