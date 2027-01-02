"""Data-only role-based architecture finish profiles (no Blender dependency).

Colors are linear RGB. Feature sizes, tile widths/heights and relief in
metres. The Blender receiver uses the existing AgentMesh material recipes.
"""
from copy import deepcopy
from math import isfinite

def surface(recipe,color,roughness,**kw):
    return dict(recipe=recipe,color=color,roughness=roughness,**kw)

def tile(width,height,grout=(.13,.14,.13),joint=.003,relief=.001):
    return dict(size_m=(width,height),grout=grout,joint_m=joint,relief_m=relief)

DEFAULTS={
    "Concrete":surface("plaster",(.50,.52,.53),(.76,.87),feature_m=.014,relief_m=.00015),
    "Wall":surface("plaster",(.79,.75,.68),(.75,.88),relief_m=.00009),
    "Cladding":surface("plaster",(.62,.64,.63),(.57,.72),feature_m=.009,relief_m=.00009,
                       tile=tile(1.20,.60,(.16,.18,.18),.005,.0015)),
    "ExteriorInsulation":surface("fabric",(.57,.49,.31),(.86,.97),feature_m=.008),
    "ExteriorSheathing":surface("plaster",(.49,.44,.37),(.79,.91)),
    "WindowReveal":surface("powder_coat",(.22,.25,.26),(.40,.54)),
    "FacadeFlashing":surface("powder_coat",(.18,.22,.24),(.37,.48)),
    "RoofSoffit":surface("painted_wood",(.63,.60,.53),(.62,.77),feature_m=.025),
    "RoofFascia":surface("powder_coat",(.18,.21,.22),(.43,.57)),
    "Gutter":surface("brushed_metal",(.22,.25,.27),(.34,.46),metallic=.72),
    "RoofFlashing":surface("powder_coat",(.15,.19,.21),(.39,.53)),
    "RoofTimber":surface("painted_wood",(.48,.31,.17),(.48,.66),feature_m=.045),
    "PitchedRoof":surface("powder_coat",(.22,.26,.29),(.42,.58),
                          tile=tile(.48,2.4,(.10,.12,.14),.004,.001)),
    "GableWall":surface("plaster",(.54,.57,.57),(.65,.80),feature_m=.010),
    "Column":surface("plaster",(.66,.66,.62),(.65,.80),feature_m=.012),
    "Beam":surface("powder_coat",(.19,.23,.25),(.40,.55)),
    "CanopyRoof":surface("powder_coat",(.29,.33,.34),(.48,.62)),
    "Parapet":surface("plaster",(.53,.55,.55),(.64,.81),feature_m=.010),
    "ParapetCap":surface("powder_coat",(.22,.25,.27),(.42,.55)),
    "SolarShade":surface("powder_coat",(.30,.33,.34),(.36,.50)),
    "FacadeTrim":surface("powder_coat",(.16,.19,.20),(.39,.51)),
    "FacadeBand":surface("plaster",(.34,.37,.38),(.60,.75),feature_m=.012),
    "FacadePier":surface("plaster",(.46,.48,.47),(.64,.79),feature_m=.010),
    "AccessFloorPanel":surface("ceramic",(.39,.42,.44),(.58,.72),feature_m=.006),
    "Floor":surface("ceramic",(.54,.51,.43),(.32,.42),tile=tile(.60,.60)),
    "Inset":surface("ceramic",(.16,.24,.25),(.33,.44),tile=tile(.60,.60)),
    "Paving":surface("plaster",(.38,.40,.38),(.79,.92),feature_m=.011,relief_m=.00020,
                    tile=tile(.60,.60,(.12,.13,.12),.005,.002)),
    "Ceiling":surface("plaster",(.78,.78,.74),(.83,.94),feature_m=.002,relief_m=.00006),
    "Skirting":surface("powder_coat",(.16,.18,.19),(.45,.59)),
    "CeilingCove":surface("plaster",(.78,.76,.70),(.76,.90),feature_m=.005),
    "InteriorMoulding":surface("painted_wood",(.42,.31,.21),(.45,.63),feature_m=.035),
    "CeilingGrid":surface("powder_coat",(.43,.47,.47),(.38,.52)),
    "CeilingBeam":surface("powder_coat",(.26,.31,.33),(.43,.53)),
    "GlazingSeal":surface("rubber",(.028,.032,.034),(.72,.85),feature_m=.002,relief_m=.00002),
    "Frame":surface("brushed_metal",(.055,.075,.085),(.30,.38),metallic=.70),
    "ServicePipe":surface("powder_coat",(.24,.38,.43),(.36,.53)),
    "CableTray":surface("brushed_metal",(.40,.43,.45),(.38,.55),metallic=.68),
    "ServiceSupport":surface("powder_coat",(.23,.26,.28),(.41,.58)),
    "ServiceGrille":surface("powder_coat",(.17,.21,.22),(.40,.53)),
    "AcousticTile":surface("fabric",(.72,.71,.67),(.85,.97),feature_m=.003,relief_m=.00012),
    "CabinetWood":surface("painted_wood",(.38,.24,.13),(.42,.58),feature_m=.035,stretch=(.22,1,3)),
    "CabinetBack":surface("painted_wood",(.29,.20,.12),(.58,.72)),
    "CabinetFront":surface("painted_wood",(.46,.31,.18),(.36,.51),feature_m=.032,stretch=(.25,1,3)),
    "CabinetKick":surface("powder_coat",(.12,.12,.115),(.49,.62)),
    "CabinetHardware":surface("brushed_metal",(.42,.44,.46),(.25,.36),metallic=.82),
    "Countertop":surface("ceramic",(.70,.68,.61),(.25,.40),feature_m=.009),
    "InteriorPanel":surface("painted_wood",(.48,.31,.18),(.48,.65),feature_m=.045),
    "WetTile":surface("ceramic",(.58,.65,.63),(.46,.63),tile=tile(.30,.30,(.20,.23,.22),.003,.0006)),
    "Mirror":surface("brushed_metal",(.92,.94,.95),(.025,.035),metallic=1.),
    "Cooktop":surface("ceramic",(.025,.030,.033),(.13,.22)),
    "SanitarySeat":surface("abs",(.83,.84,.82),(.28,.40)),
    "PartitionInfill":surface("fabric",(.55,.50,.37),(.85,.95),feature_m=.005),
    "PartitionStud":surface("brushed_metal",(.49,.52,.54),(.43,.62),metallic=.65),
    "PartitionMasonry":surface("plaster",(.55,.53,.49),(.78,.91)),
    "PartitionBoard":surface("plaster",(.81,.79,.73),(.76,.87),feature_m=.003),
    "ScreenFrame":surface("powder_coat",(.18,.21,.23),(.42,.58)),
    "ScreenPanel":surface("fabric",(.38,.47,.49),(.76,.90),feature_m=.003,relief_m=.00012),
    "PrivacyGlass":dict(recipe="glass",color=(.77,.87,.88),roughness=(.31,.31),ior=1.45),
    "SanitaryCeramic":surface("ceramic",(.90,.89,.85),(.16,.27),relief_m=.00002),
    "Duct":surface("brushed_metal",(.47,.50,.54),(.30,.38),metallic=.70),
    "Spandrel":surface("powder_coat",(.21,.32,.35),(.32,.44)),
    "Glass":dict(recipe="glass",color=(.80,.94,.97),roughness=(.06,.06),ior=1.45),
    "Light":dict(recipe="emitter",color=(.95,.91,.78),roughness=(.64,.64),emission=(1.,.88,.66),strength=4.),
}
SURFACE_RECIPES={"abs","brushed_metal","rubber","powder_coat","painted_wood","plaster","ceramic","fabric"}
FIELDS={"recipe","color","roughness","metallic","feature_m","relief_m","stretch","color_variation","tile","ior","emission","strength"}

def _range(v,lo,hi):
    return isinstance(v,(int,float)) and not isinstance(v,bool) and isfinite(v) and lo<=v<=hi

def _vec(v,n,lo,hi):
    return isinstance(v,(list,tuple)) and len(v)==n and all(_range(x,lo,hi) for x in v)

def resolve_profiles(overrides=None):
    """Merge per-role overrides with documented defaults; reject typos."""
    overrides={} if overrides is None else overrides
    if not isinstance(overrides,dict) or set(overrides)-set(DEFAULTS):
        raise ValueError("Unknown architectural material role")
    result=deepcopy(DEFAULTS)
    for role,patch in overrides.items():
        if not isinstance(patch,dict) or set(patch)-FIELDS:
            raise ValueError(role+": unknown material parameter")
        # A null tile removes the pattern; partial tile dictionaries inherit.
        patch=deepcopy(patch)
        if isinstance(patch.get("tile"),dict):
            patch["tile"]={**(result[role].get("tile") or tile(.60,.60)),**patch["tile"]}
        result[role].update(patch)
    for role,p in result.items():
        rec=p["recipe"]
        if rec not in SURFACE_RECIPES|{"glass","emitter"} or not _vec(p["color"],3,0,1) or not _vec(p["roughness"],2,0,1) or p["roughness"][0]>p["roughness"][1]:
            raise ValueError(role+": invalid recipe/color/roughness")
        allowed=({"recipe","color","roughness","ior"} if rec=="glass" else
                 {"recipe","color","roughness","emission","strength"} if rec=="emitter" else
                 {"recipe","color","roughness","metallic","feature_m","relief_m","stretch","color_variation","tile"})
        if set(p)-allowed:raise ValueError(role+": incompatible recipe parameters")
        for k,lo,hi in (("metallic",0,1),("feature_m",1e-7,100),("relief_m",0,.05),
                         ("color_variation",0,1),("ior",1,3),("strength",0,1000)):
            if k in p and not _range(p[k],lo,hi):raise ValueError(role+": invalid "+k)
        if rec=="glass" and "ior" not in p:raise ValueError(role+": missing ior")
        if rec=="emitter" and ("strength" not in p or not _vec(p.get("emission"),3,0,1)):
            raise ValueError(role+": invalid emission")
        if "stretch" in p and not _vec(p["stretch"],3,1e-6,1e6):
            raise ValueError(role+": invalid stretch")
        q=p.get("tile")
        if q is not None:
            if not isinstance(q,dict) or set(q)!={"size_m","grout","joint_m","relief_m"} or not _vec(q["size_m"],2,.01,100) or not _vec(q["grout"],3,0,1) or not _range(q["joint_m"],0,min(q["size_m"])/4) or not _range(q["relief_m"],0,.05):
                raise ValueError(role+": invalid metric tile profile")
    return result
