"""Editable, JSON-safe dimensional assembly manifests (no eval)."""
import ast, math, operator, re
from copy import deepcopy

OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv}
ID=re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{0,79}$")
def number(x,parameters):
    def visit(n):
        if isinstance(n,ast.Constant) and type(n.value) in (float,int):return n.value
        if isinstance(n,ast.Name) and n.id in parameters:return parameters[n.id]
        if isinstance(n,ast.BinOp) and type(n.op) in OPS:return OPS[type(n.op)](visit(n.left),visit(n.right))
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.UAdd,ast.USub)):return (-1 if isinstance(n.op,ast.USub) else 1)*visit(n.operand)
        raise ValueError("Only parameter names and + - * / are allowed")
    if type(x) in (int,float):v=float(x)
    elif isinstance(x,str) and x.startswith("=") and len(x)<=256:
        try:v=float(visit(ast.parse(x[1:].strip(),mode="eval").body))
        except (SyntaxError,ZeroDivisionError,OverflowError) as e:raise ValueError("Invalid numeric expression") from e
    else:raise ValueError("Expected number or =expression")
    if not math.isfinite(v):raise ValueError("Nonfinite parameter")
    return v

def resolve(spec,overrides=None):
    if spec.get("schema")!=1 or spec.get("units") not in ("mm","m") or not ID.fullmatch(spec.get("id","")):raise ValueError("Expected schema 1, units mm/m and asset id")
    parameters={};overrides={} if overrides is None else dict(overrides)
    if set(overrides)-set(spec.get("parameters",{})):raise ValueError("Unknown parameter override")
    for name,p in spec.get("parameters",{}).items():
        if not name.isidentifier():raise ValueError("Invalid parameter name")
        v=number(overrides.get(name,p["value"]),parameters)
        if "min" in p and v<number(p["min"],parameters) or "max" in p and v>number(p["max"],parameters):raise ValueError("Parameter outside limits: "+name)
        if p.get("evidence","inferred") not in ("measured","reference","inferred","design"):raise ValueError("Invalid evidence status")
        parameters[name]=v
    def expr(x):
        if isinstance(x,str) and x.startswith("="):return number(x,parameters)
        if isinstance(x,list):return [expr(y) for y in x]
        if isinstance(x,dict):return {k:expr(v) for k,v in x.items()}
        return x
    result=expr(deepcopy(spec));result["resolved_parameters"]=parameters
    groups=result.get("groups",[]);parts=result.get("parts",[])
    if not parts:raise ValueError("At least one part required")
    seen=set()
    for row in groups+parts:
        name=row.get("id","")
        if not ID.fullmatch(name) or name in seen:raise ValueError("Invalid or duplicate part/group ID")
        seen.add(name)
    groupids={g["id"] for g in groups}
    for row in groups+parts:
        if row.get("parent") is not None and row["parent"] not in groupids:raise ValueError("Unknown parent group")
        for key in ("position","rotation_deg"):
            v=row.get(key,[0,0,0])
            if len(v)!=3:raise ValueError("Expected 3-vector")
            row[key]=[number(x,{}) for x in v]
    byid={g["id"]:g for g in groups}
    for row in groups:
        ancestry=set();parent=row["id"]
        while parent is not None:
            if parent in ancestry:raise ValueError("Cyclic assembly hierarchy")
            ancestry.add(parent);parent=byid[parent].get("parent")
    out=[]
    for part in parts:
        count=part.pop("repeat",None)
        if count is None:out.append(part);continue
        n=number(count["count"],{});step=[number(x,{}) for x in count["step"]]
        if int(n)!=n or not 1<=n<=128 or len(step)!=3 or (n>1 and not any(step)):raise ValueError("Invalid repeat")
        for i in range(int(n)):
            row=deepcopy(part);row["id"]=f'{part["id"]}.{i:03d}';row["position"]=[x+i*y for x,y in zip(part["position"],step)];out.append(row)
    if len({p["id"] for p in out}|groupids)!=len(out)+len(groupids):raise ValueError("Expanded ID collision")
    result["parts"]=out
    return result
