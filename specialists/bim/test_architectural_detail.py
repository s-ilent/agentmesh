import math,unittest
from agentmesh.architectural_finish import resolve_profiles
from agentmesh.architectural_detail import ceiling_bays, clipping_grid, fit_courses, fitted_tile_coordinate,jamb_frame,StairFrame,switchback_layout,glazing_grid,facade_surround,pilaster_courses,post_beam_layout,canopy_layout,gable_roof_section,gable_height,skylight_courses

class DetailTest(unittest.TestCase):
    def test_balanced_grid_and_aperture(self):
        grid=list(clipping_grid((0,0,4.17,2.84),(.6,.6),reveal=.004,openings=((1.2,0,2.3,2.1),)))
        self.assertTrue(grid)
        for a,b,c,d in grid:
            self.assertGreater(c,a);self.assertGreater(d,b)
            self.assertTrue(c<=1.2 or a>=2.3 or b>=2.1)
        self.assertEqual(fit_courses(0,.48,.15),(0.,.16,.32,.48))
        self.assertAlmostEqual(fitted_tile_coordinate(.48,0,.48,.15),3)
    def test_bays(self):
        p,b=ceiling_bays((0,0,8.59,2.18),5.10,count=(6,1),services=((1,0),(4,0)))
        self.assertEqual(len(b),6)
        self.assertEqual(sum(x['service'] for x in b),2)
        self.assertTrue(all(0<=q.bounds[0]<q.bounds[3]<=8.59+1e-8 and
                            0<=q.bounds[1]<q.bounds[4]<=2.18+1e-8 and
                            4.9-1e-8<=q.bounds[2]<q.bounds[5]<=5.10+1e-8 for q in p))
        self.assertTrue(all(q.bounds[5]==5.10 for q in p if q.role=='beam'))
        # Positive-volume overlaps are prohibited, including beam junctions.
        for i,a in enumerate(p):
            for c in p[:i]:
                self.assertFalse(all(min(a.bounds[k+3],c.bounds[k+3])-max(a.bounds[k],c.bounds[k])>1e-8 for k in range(3)),(a,c))
    def test_stair_frame(self):
        for angle,expected in [(0,(5,6)),(90,(1,8)),(180,(-1,4)),(270,(3,2))]:
            frame=StairFrame((2,5),angle)
            actual=frame.xy(3,1)
            for a,b in zip(actual,expected):self.assertAlmostEqual(a,b)
        f=StairFrame((1,2),37)
        a=f.xy(0,0); b=f.xy(5.6,0); c=f.xy(0,1.5)
        self.assertAlmostEqual(math.dist(a,b),5.6)
        self.assertAlmostEqual(math.dist(a,c),1.5)
        self.assertAlmostEqual(sum((v-u)*(w-u) for u,v,w in zip(a,b,c)),0)
    def test_switchback_and_glazing(self):
        plan=switchback_layout(StairFrame((2,3),90),2.8,1.45,3.55,gap=.28)
        lower,upper=plan["flights"]
        self.assertEqual(lower["steps"],10)
        self.assertAlmostEqual(upper["rise"]+upper["base_offset"],3.55)
        self.assertAlmostEqual(upper["origin"][0],2-3.18)
        self.assertAlmostEqual(upper["origin"][1],5.8)
        self.assertEqual(upper["heading_deg"],270)
        grid=glazing_grid(4.5,.27,2.91,.055,1.25,transoms=[.7],opaque_base=True)
        self.assertEqual(sum(role=="spandrel" for role,_ in grid),4)
        self.assertEqual(sum(role=="pane" for role,_ in grid),4)
        for i,(_,a) in enumerate(grid):
            for _,b in grid[:i]:
                self.assertFalse(min(a[2],b[2])-max(a[0],b[0])>1e-8 and
                                 min(a[3],b[3])-max(a[1],b[1])>1e-8)
        with self.assertRaises(ValueError):
            switchback_layout(StairFrame((0,0)),1.5,1.45,3.55)
    def test_finish_profiles(self):
        p=resolve_profiles({"Cladding":{"tile":{"size_m":[1.2,.6]}},"Floor":{"tile":None}})
        self.assertEqual(p["Cladding"]["tile"]["size_m"],[1.2,.6])
        self.assertIsNone(p["Floor"]["tile"])
        self.assertEqual(p["Cladding"]["tile"]["joint_m"],.005)
        for invalid in ({"Floor":{"tile":{"joint_m":.9}}},{"Wall":{"color":[2,0,0]}},{"Glass":{"feature_m":.01}},{"Typo":{}}):
            with self.assertRaises(ValueError):resolve_profiles(invalid)
    def test_facade_profiles(self):
        parts=facade_surround(2.5,.27,2.91,.09,.10,.20)
        self.assertEqual(len(parts),4)
        self.assertAlmostEqual(next(p for p in parts if p.name=="sill ledge").size[1],.20)
        self.assertTrue(all(p.bounds[1]==0 for p in parts))
        self.assertTrue(all(p.bounds[3]<=0 or p.bounds[0]>=2.5 or
                            p.bounds[5]<=.27 or p.bounds[2]>=2.91 for p in parts))
        for i,a in enumerate(parts):
            for b in parts[:i]:
                self.assertFalse(all(min(a.bounds[k+3],b.bounds[k+3])-max(a.bounds[k],b.bounds[k])>1e-8 for k in range(3)))
        pier=pilaster_courses(.20,.13,.13,3.12)
        self.assertEqual(len(pier),3)
        self.assertAlmostEqual(pier[0].bounds[5],pier[1].bounds[2])
        self.assertAlmostEqual(pier[1].bounds[5],pier[2].bounds[2])
        with self.assertRaises(ValueError):facade_surround(2,.3,2.7,.09,.2,.1)
    def test_post_beam_and_canopy(self):
        p=post_beam_layout(4,.3,.24,.32,3.25)
        self.assertEqual(len(p),3)
        self.assertAlmostEqual(p[0].bounds[5],p[-1].bounds[2])
        c=canopy_layout(2)
        self.assertEqual(len(c["parts"]),7)
        for i,a in enumerate(c["parts"]):
            for b in c["parts"][:i]:
                self.assertFalse(all(min(a.bounds[k+3],b.bounds[k+3])-max(a.bounds[k],b.bounds[k])>1e-8 for k in range(3)))
        for u,v in c["approach_samples"]:
            self.assertTrue(0<u<2 and 0<v<2.8)
        with self.assertRaises(ValueError):post_beam_layout(3,.3,.24,1.2,3.25)
        with self.assertRaises(ValueError):canopy_layout(2,width_margin=.15)
    def test_gable_section(self):
        s=gable_roof_section(4,30,.28,.10)
        self.assertAlmostEqual(gable_height(s,2),.28)
        self.assertAlmostEqual(gable_height(s,-1),gable_height(s,1))
        self.assertAlmostEqual(gable_height(s,0),.28+2*math.tan(math.radians(30)))
        with self.assertRaises(ValueError):gable_height(s,2.1)
        with self.assertRaises(ValueError):gable_roof_section(4,0,.28,.10)
    def test_skylight_courses(self):
        rect=(-5.7,.30,-1.,1.56)
        parts=skylight_courses(rect,.065,1.18)
        self.assertEqual(sum(role=="glass" for role,_ in parts),4)
        area=sum((b-a)*(H-l) for _,(a,l,b,H) in parts)
        self.assertAlmostEqual(area,4.7*1.26)
        for i,(_,a) in enumerate(parts):
            for _,b in parts[:i]:
                self.assertFalse(min(a[2],b[2])-max(a[0],b[0])>1e-8 and
                                 min(a[3],b[3])-max(a[1],b[1])>1e-8)
        with self.assertRaises(ValueError):skylight_courses((0,0,.1,1),.065,1)
    def test_hip_roof_arrangement(self):
        from agentmesh.roof_plan import resolve_hips, height
        wing=dict(center=[0,0],length=10,width=4)
        one=resolve_hips([wing])
        self.assertEqual(len(one["facets"]),4)
        self.assertEqual({s["kind"] for s in one["seams"]},{"hip","ridge"})
        self.assertAlmostEqual(one["footprint"].area,40)
        cross=resolve_hips([wing,dict(center=[2,0],length=8,width=3,heading_deg=32,pitch_deg=31)])
        self.assertIn("valley",{s["kind"] for s in cross["seams"]})
        self.assertLess(cross["max_seam_gap_m"],2e-6)
        self.assertLess(cross["coverage_error_m2"],1e-5)
        self.assertLess(cross["overlap_m2"],1e-5)
        duplicate=resolve_hips([wing,wing])
        self.assertEqual(len(duplicate["facets"]),4)
        with self.assertRaises(ValueError):
            resolve_hips([wing,dict(wing,center=[40,0])])
    def test_extended_eaves(self):
        from agentmesh.roof_plan import resolve_hips,extend_eaves,height
        from shapely.geometry import Point
        wing=dict(center=[0,0],length=10,width=4,pitch_deg=28)
        base=resolve_hips([wing],eave_height=.30)
        expanded=extend_eaves([wing],eave_height=.30,overhang=.22)
        self.assertAlmostEqual(expanded["footprint"].area,10.44*4.44)
        for xy in ((0,0),(1,1),(-4.9,0),(0,1.99)):
            a=max(height(p,*xy) for g,p in base["facets"] if g.covers(Point(*xy)))
            b=max(height(p,*xy) for g,p in expanded["facets"] if g.covers(Point(*xy)))
            self.assertAlmostEqual(a,b,places=7)
        with self.assertRaises(ValueError):
            extend_eaves([wing,dict(wing,pitch_deg=30)],eave_height=.30,overhang=.22)
    def test_service_routes(self):
        from agentmesh.service_plan import strip,pipe_mesh,stations
        import trimesh as tm
        p=[(0,0),(3,0),(3,2),(5,2)]
        self.assertAlmostEqual(strip(p,.3).area,7*.3)
        self.assertAlmostEqual(strip(p,.2).area,7*.2)
        self.assertTrue(strip(p,.3).buffer(1e-7).covers(strip(p,.2)))
        v,f=pipe_mesh(p,.075,.006,3)
        mesh=tm.Trimesh(v,f,process=False)
        self.assertTrue(mesh.is_watertight and mesh.is_winding_consistent)
        expected=16/2*math.sin(2*math.pi/16)*(.075**2-.069**2)*7
        self.assertAlmostEqual(abs(mesh.volume),expected,places=6)
        self.assertGreater(len(stations(p,1.4)),3)
        with self.assertRaises(ValueError):strip([(0,0),(3,0),(1,0)],.3)
    def test_connected_duct_network(self):
        from agentmesh.duct_network import solve
        from shapely.geometry import Point
        spec=dict(name="network",width=.2,wall=.01,nodes={"a":[0,0,3],"b":[2,0,3],
                 "c":[4,0,3],"d":[2,2,3],"e":[2,0,6]},edges=[["a","b"],["b","c"],["b","d"],["b","e"]])
        result=solve(spec,[3.5,4])
        self.assertEqual(result["junctions"],1)
        self.assertEqual(result["risers"],1)
        row=next(q for q in result["sections"] if q["lo"]<3.01<q["hi"])
        self.assertTrue(row["inner"].covers(Point(2,0)))
        self.assertFalse(row["shell"].covers(Point(2,0)))
        self.assertTrue(row["inner"].covers(Point(2,1)))
        self.assertTrue(row["inner"].covers(Point(3,0)))
        riser=next(q for q in result["sections"] if q["lo"]<3.8<q["hi"])
        self.assertAlmostEqual(riser["shell"].area,.2**2-.18**2)
        with self.assertRaises(ValueError):solve(dict(spec,edges=[["a","b"],["b","c"],["b","d"]]))
    def test_fitout_parts(self):
        from agentmesh.fitout_plan import casework,panel_courses,basin_profile
        for front,shelves in (("open",3),("doors",2),("drawers",0)):
            parts=casework(2.4,.55,1.05,bays=3,shelves=shelves,front=front)
            for i,a in enumerate(parts):
                for b in parts[:i]:
                    self.assertFalse(all(min(a.bounds[k+3],b.bounds[k+3])-max(a.bounds[k],b.bounds[k])>1e-8 for k in range(3)),(a.name,b.name))
        self.assertEqual(len(panel_courses(2.1,1.2,.5)),5)
        p=basin_profile(.48,.37,.14)
        self.assertAlmostEqual(p[-1][2],.41)
        self.assertEqual(p[0][2],.045)
        with self.assertRaises(ValueError):casework(.45,.55,1,bays=4)
    def test_room_furniture(self):
        from agentmesh.fitout_plan import furniture_parts
        for kind,w,d,h in (("table",1.8,.82,.74),("bench",1.8,.42,.46)):
            parts=furniture_parts(kind,w,d,h)
            self.assertEqual(len(parts),9)
            for i,a in enumerate(parts):
                for b in parts[:i]:
                    self.assertFalse(all(min(a.bounds[k+3],b.bounds[k+3])-max(a.bounds[k],b.bounds[k])>1e-8 for k in range(3)),(a.name,b.name))
        with self.assertRaises(ValueError):furniture_parts("table",1.8,.82,.4)
    def test_partition_plan(self):
        from agentmesh.partition_plan import split_room,screen_layout
        from shapely.geometry import box
        p=box(0,0,7,6)
        a,b=split_room(p,[(4.4,0),(4.4,6)],(1,1))
        self.assertAlmostEqual(a.area,26.4)
        self.assertAlmostEqual(a.union(b).area,p.area)
        self.assertAlmostEqual(a.intersection(b).area,0)
        with self.assertRaises(ValueError):split_room(p,[(4.4,0),(4.4,5)],(1,1))
        with self.assertRaises(ValueError):split_room(p,[(.5,0),(.5,6)],(.25,1))
        outer,frame,field=screen_layout([(.65,2),(.65,.5),(2.75,.5),(2.75,2)])
        self.assertAlmostEqual(outer.area,frame.area+field.area)
        self.assertAlmostEqual(frame.intersection(field).area,0)
        self.assertLess(outer.symmetric_difference(frame.union(field)).area,1e-6)
    def test_variable_wall_junction(self):
        from agentmesh.wall_plan import resolve,union
        from shapely.geometry import box
        rooms={"A":box(0,0,4,4),"B":box(4,0,8,4),"C":box(0,4,8,8)}
        recipe=dict(wall_thickness=.24,wall_sections=[dict(rooms=["A","B"],thickness=.12,lining=.013)])
        baseline=union(p.boundary.buffer(.12,join_style="mitre") for p in rooms.values())
        base_core=union(p.boundary.buffer(.105,join_style="mitre") for p in rooms.values())
        wall,core,custom,report=resolve(recipe,rooms,baseline,base_core)
        self.assertAlmostEqual(wall.intersection(box(3.8,1,4.2,2)).area,.12)
        self.assertAlmostEqual(wall.intersection(box(3.8,3.88,4.2,4.12)).area,.4*.24)
        self.assertGreater(report[0]["stud_m2"],0)
        self.assertAlmostEqual(custom[0]["outer"].area,custom[0]["core"].area+custom[0]["skin"].area)
        self.assertAlmostEqual(custom[0]["studs"].intersection(custom[0]["infill"]).area,0)
        # Two custom thicknesses meeting the same structural return.
        recipe["wall_sections"].append(dict(rooms=["A","C"],thickness=.18,
                                           lining=.018,construction="masonry"))
        wall,core,custom,report=resolve(recipe,rooms,baseline,base_core)
        self.assertEqual(len(custom),2)
        self.assertAlmostEqual(custom[0]["outer"].intersection(custom[1]["outer"]).area,0)
        self.assertTrue(wall.buffer(1e-7).covers(__import__("shapely").geometry.LineString([(4,0),(4,4)])))
        self.assertAlmostEqual(wall.intersection(box(1,3.8,2,4.2)).area,.18)
    def test_joined_profile_sweep(self):
        from agentmesh.curves import junction_sweep,connected_paths
        import trimesh as tm
        profile=[(-.03,-.02),(.03,-.02),(.03,.02),(-.03,.02)]
        for path,closed in (([(0,0,0),(2,0,1),(3,0,1),(3,2,1)],False),
                            ([(0,0,0),(2,0,0),(3,1.4,0),(0,2,0)],True),
                            ([(0,0,0),(2,0,0),(.35,.55,0)],False)):
            row=junction_sweep(path,profile,closed=closed)
            mesh=tm.Trimesh(row["vertices"],row["faces"],process=False)
            self.assertTrue(mesh.is_watertight and mesh.is_winding_consistent)
            self.assertGreater(mesh.volume,0)
            self.assertLess(row["max_join_error_m"],1e-7)
            self.assertLessEqual(row["max_mitre"],2.5)
            self.assertEqual(len(row["uv"]),len(row["vertices"]))
        self.assertGreater(row["connectors"],0)
        # Closed hollow duct section, including a horizontal-to-vertical
        # elbow and a vertical initial tangent. One shell, annular ends.
        outer=[(-.10,-.10),(.10,-.10),(.10,.10),(-.10,.10)]
        hole=[(-.08,-.08),(-.08,.08),(.08,.08),(.08,-.08)]
        row=junction_sweep([(0,0,0),(0,0,2),(2,0,2),(2,2,2)],outer,holes=[hole])
        mesh=tm.Trimesh(row["vertices"],row["faces"],process=False)
        self.assertTrue(mesh.is_watertight and mesh.is_winding_consistent)
        self.assertAlmostEqual(mesh.volume,(.2**2-.16**2)*6,places=6)
        self.assertEqual(mesh.euler_number,0)
        self.assertEqual(len(row["contours"]),2)
        self.assertEqual(connected_paths([[(1,0),(2,0)],[(0,0),(1,0)]]),[([(0.,0.),(1.,0.),(2.,0.)],False)])
    def test_continuous_stair_exit(self):
        from agentmesh.architectural_detail import stair_exit_guard
        from agentmesh.curves import junction_sweep
        from shapely.geometry import LineString
        for layout in ("straight","switchback"):
            for angle in (0,17,90):
                f=StairFrame((2,3),angle)
                plan=stair_exit_guard(f,2.8,1.45,layout=layout,gap=.28,landing_depth=1.65)
                self.assertTrue(LineString(plan["path"]).is_simple)
                mesh=junction_sweep([(*p,3.55) for p in plan["path"]],
                                    [(-.035,-.03),(.035,-.03),(.035,.03),(-.035,.03)])
                self.assertGreater(mesh["junctions"],5)
                self.assertLessEqual(mesh["max_mitre"],2.5)
    def test_architectural_profile_receivers(self):
        from agentmesh.architectural_profiles import backed_sweep,perimeter_frame
        from shapely.geometry import Polygon,box
        import trimesh as tm
        p=Polygon([(0,0),(6,0),(6,3),(4,3),(4,5),(1,5),(0,4)])
        cut=box(2,-.1,3,.1)
        for kind in ("skirting","cove","chair"):
            rows=backed_sweep(p,cut,kind,.035,.10,0)
            self.assertTrue(rows)
            self.assertTrue(any(q["junctions"]>2 for q in rows))
            for row in rows:
                mesh=tm.Trimesh(row["vertices"],row["faces"],process=False)
                self.assertTrue(mesh.is_watertight and mesh.is_winding_consistent)
                self.assertGreater(mesh.volume,0)
        row=perimeter_frame([(1,2),(4,3)],.3,2.6,.055,.10,.003)
        mesh=tm.Trimesh(row["vertices"],row["faces"],process=False)
        self.assertTrue(mesh.is_watertight)
        self.assertEqual(mesh.euler_number,0)
        self.assertEqual(row["junctions"],4)
        self.assertAlmostEqual(mesh.volume,(.055*.10-2*.003**2)*2*(math.sqrt(10)+2.3-.11),places=6)
    def test_layered_exterior(self):
        from agentmesh.exterior_wall import settings,layers
        from shapely.geometry import Polygon
        p=Polygon([(0,0),(5,0),(5,3),(3,3),(3,5),(0,4)])
        wall=p.boundary.buffer(.12,join_style="mitre")
        core=p.boundary.buffer(.105,join_style="mitre")
        c,s,rows=layers(p,wall,core,wall.difference(core),.24,settings(True,.24))
        from shapely import union_all
        parts=[c,s,*[g for _,_,g in rows]]
        self.assertLess(union_all(parts).symmetric_difference(wall).area,1e-6)
        self.assertAlmostEqual(sum(g.area for g in parts),wall.area,places=6)
        self.assertEqual(len(rows),3)
        self.assertTrue(all(g.intersection(p).area<1e-7 for _,_,g in rows))
        with self.assertRaises(ValueError):settings({"insulation":.13},.24)
    def test_indexed_wall_section(self):
        from agentmesh.profiles import extrude,indexed_mesh_section
        from shapely.geometry import Polygon,box
        import trimesh as tm
        plan=Polygon([(0,0),(5,0),(5,3),(4,4),(0,4)],
                     [[(.25,.25),(.25,2.75),(4.75,2.75),(4.75,.25)]])
        data=extrude(plan,3.25,z_m=1.625)
        mesh=tm.Trimesh(data["vertices"],data["faces"],process=False)
        for height in (.005,1.625,3.06,3.249):
            section=indexed_mesh_section(mesh,height)
            self.assertLess(section.symmetric_difference(plan).area,1e-7)
        self.assertIsNone(indexed_mesh_section(mesh,0))
    def test_seated_door_and_gravity_aligned_rail(self):
        from agentmesh.architectural_detail import door_rough_opening,seated_door_frame
        from agentmesh.curves import junction_sweep,connected_triangle_shell
        import trimesh as tm
        import numpy as np
        import math
        for segment in ([(0,0),(1.4,0)],[(1,2),(2.4,2.8)]):
            length=math.dist(*segment)
            rough,head=door_rough_opening(segment,2.35,.055)
            self.assertAlmostEqual(math.dist(*rough),length+.11)
            self.assertAlmostEqual(head,2.405)
            row=seated_door_frame(segment,0,2.35,.055,.275)
            mesh=tm.Trimesh(row["vertices"],row["faces"],process=False)
            self.assertTrue(mesh.is_watertight and mesh.is_winding_consistent)
            self.assertTrue(connected_triangle_shell(mesh.faces))
            self.assertAlmostEqual(mesh.volume,(2*2.35*.055+(length+.11)*.055)*.275)
        profile=[(-.035,-.03),(.035,-.03),(.035,.03),(.018,.03),
                 (.018,.004),(-.018,.004),(-.018,.03),(-.035,.03)]
        path=[(0,0,0),(2,0,1),(3,0,1),(3,2,1),(2,2,2)]
        row=junction_sweep(path,profile,upright=True)
        ring=np.asarray(row["vertices"]).reshape(len(path),len(profile),3)
        for xyz,verts in zip(path,ring):
            self.assertAlmostEqual(verts[:,2].min(),xyz[2]-.03)
            self.assertAlmostEqual(verts[:,2].max(),xyz[2]+.03)
        self.assertTrue(connected_triangle_shell(row["faces"]))
        self.assertFalse(connected_triangle_shell(np.r_[row["faces"],np.asarray(row["faces"])+len(row["vertices"])]))
        self.assertFalse(connected_triangle_shell(np.r_[row["faces"],row["faces"][:1]]))
    def test_scheduled_welded_profile(self):
        from agentmesh.curves import junction_section_sweep,connected_triangle_shell
        from shapely.geometry import box
        import trimesh as tm
        from agentmesh.profiles import indexed_mesh_section
        fields=[box(-.035,0,.035,.03),box(-.035,.97,.035,1),box(-.014,.03,.014,.97)]
        path=[(0,0,0),(.1,0,0),(1,0,.3),(1.1,0,.33),(1.1,.2,.33),(1.1,1,.33),(1.1,1.1,.33)]
        row=junction_section_sweep(path,fields,[{0,1,2},{0,1},{0,1,2},{0,1,2},{0,1},{0,1,2}])
        mesh=tm.Trimesh(row["vertices"],row["faces"],process=False)
        self.assertTrue(mesh.is_watertight and mesh.is_winding_consistent)
        self.assertTrue(connected_triangle_shell(mesh.faces))
        self.assertTrue(row["edge_uv"])
        self.assertGreater(indexed_mesh_section(mesh,.51).area,0)
        # A straight frame's volume is exactly its channel material plus
        # its post material; no overlapping/contact caps remain.
        row=junction_section_sweep([(0,0,0),(.1,0,0),(1.9,0,0),(2,0,0)],fields,
                                  [{0,1,2},{0,1},{0,1,2}])
        self.assertAlmostEqual(tm.Trimesh(row["vertices"],row["faces"],process=False).volume,
                               2*(fields[0].area+fields[1].area)+.2*fields[2].area,places=8)
    def test_welded_glazing_grid(self):
        from agentmesh.architectural_detail import welded_glazing_grid
        from agentmesh.curves import connected_triangle_shell
        from agentmesh.profiles import indexed_mesh_section
        import trimesh as tm
        for transoms in ((),(.75,1.55)):
            schedule=glazing_grid(3.7,.2,2.8,.055,1.1,transoms=transoms,opaque_base=bool(transoms))
            for bevel in (0.,.003):
                row,region=welded_glazing_grid(schedule,.10,bevel)
                mesh=tm.Trimesh(row["vertices"],row["faces"],process=False)
                self.assertTrue(mesh.is_watertight and mesh.is_winding_consistent)
                self.assertTrue(connected_triangle_shell(mesh.faces))
                self.assertEqual(mesh.euler_number,2-2*len(region.interiors))
                self.assertLess(indexed_mesh_section(mesh,0).symmetric_difference(region).area,1e-7)
                self.assertLess(indexed_mesh_section(mesh,.049).symmetric_difference(
                    region.buffer(-max(0.,bevel-.001),join_style="mitre")).area,1e-7)
                self.assertEqual(len(region.interiors),sum(role in ("pane","spandrel") for role,_ in schedule))
    def test_glazing_rebate_and_pull(self):
        from agentmesh.architectural_detail import welded_glazing_grid,door_pull_profile
        from agentmesh.profiles import indexed_mesh_section
        from agentmesh.curves import connected_triangle_shell
        from shapely.geometry import Point
        import trimesh as tm
        schedule=glazing_grid(3.7,.2,2.8,.055,1.1,transoms=(.75,1.55),opaque_base=True)
        row,region=welded_glazing_grid(schedule,.10,.003,seat_depth=.016,rebate=.006)
        mesh=tm.Trimesh(row["vertices"],row["faces"],process=False)
        self.assertTrue(connected_triangle_shell(mesh.faces))
        self.assertLess(indexed_mesh_section(mesh,.008).symmetric_difference(region).area,1e-7)
        self.assertGreater(indexed_mesh_section(mesh,.02).area,region.area)
        data=door_pull_profile(-.1,.5,.9,1.1)
        mesh=tm.Trimesh(data["vertices"],data["faces"],process=False)
        self.assertTrue(connected_triangle_shell(mesh.faces))
        self.assertAlmostEqual(mesh.bounds[1,0],-.1)
        self.assertAlmostEqual(mesh.bounds[0,0],-.124)
        middle=indexed_mesh_section(mesh,1.)
        self.assertFalse(middle.covers(Point(-.105,.5)))
    def test_assembly_hardware(self):
        from agentmesh.assembly_hardware import hinge_courses,pane_seal,rail_seal
        from shapely.geometry import box,Polygon
        from agentmesh.profiles import extrude
        from agentmesh.curves import connected_triangle_shell
        for width in (.04,.055,.075):
            courses=hinge_courses(width,-max(.055,width),.1375,1.)
            for i,(_,g,l,h) in enumerate(courses):
                data=extrude(g,h-l,z_m=(l+h)/2)
                self.assertTrue(connected_triangle_shell(data["faces"]))
                self.assertAlmostEqual(g.intersection(box(-width,-.1375,0,.1375)).area,0)
                for _,other,L,H in courses[:i]:
                    if min(h,H)>max(l,L):self.assertAlmostEqual(g.intersection(other).area,0)
        for field,l,h in pane_seal((0,0,.8,1.2),.025):
            self.assertEqual(len(field.interiors),1)
            self.assertLess(h-l,.001)
            self.assertTrue(connected_triangle_shell(extrude(field,h-l)["faces"]))
        self.assertAlmostEqual(Polygon(rail_seal()).intersection(box(-.009,.006,.009,1)).area,0)
    def test_operable_door_plan(self):
        from agentmesh.assembly_hardware import operable_door_plan
        from shapely.affinity import rotate
        from shapely.geometry import box
        for length in (.9,1.4,2.):
            for wall in (.125,.24):
                p=operable_door_plan(length,2.35,.055,wall)
                self.assertAlmostEqual(p["leaf"].bounds[2]-p["leaf"].bounds[0],length-.008)
                self.assertEqual(p["poses_checked"],91)
                self.assertLess(p["fixed"].intersection(p["pin"]).area,1e-10)
                self.assertLess(p["moving"].intersection(p["pin"]).area,1e-10)
                for angle in (0,45,90):
                    leaf=rotate(p["leaf"],angle,origin=p["pivot"])
                    self.assertTrue(p["sweep"].covers(leaf))
                    self.assertAlmostEqual(leaf.area,p["leaf"].area)
    def test_sliding_door_plan(self):
        from agentmesh.assembly_hardware import sliding_door_plan
        from shapely.geometry import box
        from shapely.affinity import translate
        for leaves in (1,2):
            for direction in (-1,1):
                p=sliding_door_plan(2.,2.4,.24,leaves=leaves,direction=direction)
                self.assertEqual(len(p["leaves"]),leaves)
                for row in p["leaves"]:
                    self.assertEqual(row["opened"].intersection(box(0,0,2,1)).area,0)
                    x,X=row["closed"]
                    for f in (0,.25,.5,.75,1):
                        g=translate(box(x,p["back"],X,p["front"]+.024),xoff=row["travel"]*f)
                        self.assertTrue(row["sweep"].buffer(1e-9).covers(g))
                if leaves==2:self.assertAlmostEqual(p["leaves"][0]["sweep"].intersection(p["leaves"][1]["sweep"]).area,0)
    def test_paired_hinged_plan(self):
        from agentmesh.assembly_hardware import paired_hinged_plan,door_mechanisms
        for span,split in ((1.4,.5),(2.,.4),(2.4,.55)):
            left,right=paired_hinged_plan(span,2.35,.055,.24,split=split)
            self.assertAlmostEqual(left["span"]+right["span"],span)
            self.assertTrue(left["strike"].is_empty and right["strike"].is_empty)
            self.assertEqual(len(left["stops"]),1)
            self.assertEqual(len(right["stops"]),1)
            self.assertAlmostEqual(left["leaf"].bounds[2]-left["leaf"].bounds[0]+
                                   right["leaf"].bounds[2]-right["leaf"].bounds[0],span-.016)
        result=door_mechanisms({"operable_doors":["a"],"sliding_doors":{"b":2},
             "door_mechanisms":{"c":{"kind":"hinged","leaves":2,"split":.4}}})
        self.assertEqual(result["c"]["split"],.4)
        self.assertEqual(result["b"]["kind"],"sliding")
        with self.assertRaises(ValueError):door_mechanisms({"operable_doors":["a"],"door_mechanisms":{"a":{"kind":"hinged"}}})
    def test_pocket_door_assembly(self):
        from agentmesh.assembly_hardware import pocket_door_plan,pocket_door_meshes
        from agentmesh.curves import junction_section_sweep
        from agentmesh.profiles import indexed_mesh_section
        from shapely.geometry import box,Polygon
        from shapely.affinity import translate
        import itertools
        import numpy as np
        import trimesh as tm
        # A wall section fixture with real voids, not a simulated parking
        # plane. Exercise the glazed and solid leaf at five actual poses.
        for span,head,t,glazed in ((1.2,2.35,.18,True),(.9,2.1,.13,False)):
            p=pocket_door_plan(span,head,t)
            data=pocket_door_meshes(p,glazed=glazed)
            h=head+.48;w=p["frame_width"];c=p["slot_half"]
            r=p["rough_head"];top=p["track_top"];L=p["track_start"];end=p["pocket_end"]
            solid=box(-t/2,0,t/2,h)
            header=box(-t/2,r,t/2,h)
            notched=header.difference(box(-c,r-.01,c,top))
            pocket=solid.difference(box(-c,.004,c,top))
            wall=junction_section_sweep([(x,0,0) for x in (-w-.35,-w,L,span+w,end,end+.35)],
                                         [solid,header,notched,pocket],[{0},{1},{2},{3},{0}])
            rows=[dict(name="partition wall",moving=False,**{k:wall[k] for k in ("vertices","faces")}),*data["parts"]]
            meshes=[tm.Trimesh(row["vertices"],row["faces"],process=False) for row in rows]
            self.assertTrue(all(m.is_watertight and m.is_winding_consistent for m in meshes))
            zs=sorted(set(round(float(z),7) for m in meshes for z in m.vertices[:,2]))
            for lo,hi in zip(zs,zs[1:]):
                if hi-lo<1e-7:continue
                z=(lo+hi)/2
                sections=[indexed_mesh_section(m,z) if m.bounds[0,2]<z<m.bounds[1,2] else Polygon() for m in meshes]
                for f in (0,.25,.5,.75,1):
                    posed=[translate(g,xoff=-p["travel"]*f) if row["moving"] else g
                           for g,row in zip(sections,rows)]
                    for i,j in itertools.combinations(range(len(rows)),2):
                        self.assertLess(posed[i].intersection(posed[j]).area,1e-7,
                                        (rows[i]["name"],rows[j]["name"],z,f))
            self.assertLess(p["opened"].intersection(box(0,-t/2,span,t/2)).area,1e-10)
            self.assertAlmostEqual(p["closed"].bounds[2]-p["closed"].bounds[0],span-.008)
        with self.assertRaises(ValueError):pocket_door_plan(1.2,2.35,.10)

    def test_frames_keep_clear(self):
        for _,(a,b,c,d) in jamb_frame((0,2.18),0,2.99,.07,threshold=True):
            self.assertTrue(c<=0 or a>=2.18 or d<=0 or b>=2.99)

if __name__=='__main__':unittest.main()
