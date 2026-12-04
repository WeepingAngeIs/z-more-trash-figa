"""Render actual Blockbench geometry and textures in Blender, no image synthesis.

Usage: blender -b -t 4 --python render_bbmodel.py -- model.bbmodel output_dir
       [--size 1000] [--views front,three_quarter,back,face] [--samples 32]
"""
import argparse, base64, hashlib, json, math, sys
from pathlib import Path
import bpy
from mathutils import Euler, Matrix, Vector

parser = argparse.ArgumentParser()
parser.add_argument('model')
parser.add_argument('output')
parser.add_argument('--size',type=int,default=1000)
parser.add_argument('--samples',type=int,default=24)
parser.add_argument('--views',default='front,three_quarter,back,face')
parser.add_argument('--no-export',action='store_true')
parser.add_argument('--show-group',action='append',default=[],help='Render a named group even if hidden in the file')
parser.add_argument('--hide-group',action='append',default=[],help='Hide a named group for a documented expression preview')
parser.add_argument('--light-strength',type=float,default=0.45)
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
modelpath=Path(args.model).resolve(); out=Path(args.output).resolve(); out.mkdir(parents=True,exist_ok=True)
data=json.loads(modelpath.read_text())
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene
scene.render.engine='CYCLES'
scene.cycles.device='CPU';scene.cycles.samples=args.samples;scene.cycles.use_denoising=False
scene.cycles.transparent_max_bounces=32
scene.render.resolution_x=args.size;scene.render.resolution_y=args.size;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA'
scene.render.film_transparent=True
scene.view_settings.view_transform='Standard';scene.view_settings.look='Medium High Contrast' if False else 'None'
scene.view_settings.exposure=0;scene.view_settings.gamma=1
scene.world.color=(0.65,0.65,0.65)
scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs['Color'].default_value=(0.8,0.85,0.95,1)
scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=0.65

# Right-handed conversion: Blockbench X,Y,Z -> Blender X,-Z,Y (model units retained).
C=Matrix(((1,0,0,0),(0,0,-1,0),(0,1,0,0),(0,0,0,1)))
groups={g['uuid']:g for g in data.get('groups',[])}
elements={e['uuid']:e for e in data.get('elements',[])}
texture_defs=data.get('textures',[]); texture_materials=[]
texdir=out/'textures';texdir.mkdir(exist_ok=True)
for index,t in enumerate(texture_defs):
    source=t.get('source','');p=texdir/(str(index)+'_'+Path(t.get('name','texture.png')).name)
    if source.startswith('data:'):
        p.write_bytes(base64.b64decode(source.split(',',1)[1]))
    else:
        candidates=[modelpath.parent/t.get('relative_path',''),modelpath.parent.parent/t.get('name',''),Path(t.get('path',''))]
        existing=next((s for s in candidates if s.is_file()),None)
        if existing:p.write_bytes(existing.read_bytes())
        else:raise RuntimeError('Missing texture '+t.get('name',''))
    img=bpy.data.images.load(str(p),check_existing=False);img.pack()
    mat=bpy.data.materials.new(t.get('name','texture'))
    mat.use_nodes=True;mat.use_backface_culling=True
    n=mat.node_tree.nodes;links=mat.node_tree.links;bs=n.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=0.8
    bs.inputs['Specular IOR Level'].default_value=0.1
    im=n.new('ShaderNodeTexImage');im.image=img;im.interpolation='Closest';im.extension='CLIP'
    links.new(im.outputs['Color'],bs.inputs['Base Color']);links.new(im.outputs['Alpha'],bs.inputs['Alpha'])
    links.new(im.outputs['Color'],bs.inputs['Emission Color']);bs.inputs['Emission Strength'].default_value=0.13
    # Cycles ignores the material backface-culling flag: explicitly hide backfaces.
    # This matters for zero-depth cubes with different north/south UVs.
    if t.get('render_sides','auto')!='double':
        geo=n.new('ShaderNodeNewGeometry');trans=n.new('ShaderNodeBsdfTransparent');mix=n.new('ShaderNodeMixShader')
        links.new(geo.outputs['Backfacing'],mix.inputs[0]);links.new(bs.outputs['BSDF'],mix.inputs[1]);links.new(trans.outputs[0],mix.inputs[2]);links.new(mix.outputs[0],n.get('Material Output').inputs['Surface'])
    texture_materials.append(mat)

def rot(e):
    return Euler(tuple(math.radians(v) for v in e.get('rotation',[0,0,0])),'ZYX').to_matrix().to_4x4()
def pivot_matrix(e):
    p=Vector(e.get('origin',[0,0,0]))
    return Matrix.Translation(p)@rot(e)@Matrix.Translation(-p)
def texture_uv(tidx,uv):
    t=texture_defs[tidx]
    w=t.get('uv_width',t.get('width',data.get('resolution',{}).get('width',16)))
    h=t.get('uv_height',t.get('height',data.get('resolution',{}).get('height',16)))
    return (uv[0]/w,1-uv[1]/h)

stats={'visible_elements':0,'hidden_elements':0,'mesh_faces':0,'cube_faces':0,'model':modelpath.name,'source_sha256':hashlib.sha256(modelpath.read_bytes()).hexdigest(),'show_groups':args.show_group,'hide_groups':args.hide_group,'source_note':'Offline render of Blockbench geometry; not a native Figura screenshot.'}
objects=[]
def build(e,transform,path,visible):
    if not e.get('export',True):return
    vis=visible and e.get('visibility',True)
    if not vis:stats['hidden_elements']+=1;return
    verts=[];faces=[];uvs=[];tindices=[]
    if e.get('type','cube')=='mesh':
        keys=list(e['vertices']);vmap={k:i for i,k in enumerate(keys)}
        local=transform@Matrix.Translation(Vector(e.get('origin',[0,0,0])))@rot(e)
        verts=[C@local@Vector(e['vertices'][k]) for k in keys]
        for face in e.get('faces',{}).values():
            tidx=face.get('texture');fkeys=face.get('vertices',[])
            if tidx is None or len(fkeys)<3:continue
            tidx=int(tidx)
            faces.append([vmap[k] for k in fkeys]);uvs.append([texture_uv(tidx,face['uv'][k]) for k in fkeys]);tindices.append(tidx)
            stats['mesh_faces']+=1
    else:
        a=list(e['from']);b=list(e['to']);inflate=e.get('inflate',0)
        a=[x-inflate for x in a];b=[x+inflate for x in b]
        x1,y1,z1=a;x2,y2,z2=b
        fverts={
            'north':[(x2,y1,z1),(x1,y1,z1),(x1,y2,z1),(x2,y2,z1)],
            'south':[(x1,y1,z2),(x2,y1,z2),(x2,y2,z2),(x1,y2,z2)],
            'east':[(x2,y1,z2),(x2,y1,z1),(x2,y2,z1),(x2,y2,z2)],
            'west':[(x1,y1,z1),(x1,y1,z2),(x1,y2,z2),(x1,y2,z1)],
            'up':[(x1,y2,z2),(x2,y2,z2),(x2,y2,z1),(x1,y2,z1)],
            'down':[(x1,y1,z1),(x2,y1,z1),(x2,y1,z2),(x1,y1,z2)],
        }
        local=transform@pivot_matrix(e)
        for side,face in e.get('faces',{}).items():
            tidx=face.get('texture')
            if tidx is None:continue
            tidx=int(tidx);vs=fverts[side]
            # Degenerate zero-area side faces are intentionally omitted.
            if (Vector(vs[1])-Vector(vs[0])).cross(Vector(vs[2])-Vector(vs[0])).length<1e-9:continue
            # Keep opposite faces of a zero-thickness Blockbench plane just
            # apart for a ray tracer; coincident transparent backfaces can
            # otherwise skip the correctly textured front face entirely.
            normal=(Vector(vs[1])-Vector(vs[0])).cross(Vector(vs[2])-Vector(vs[0])).normalized()
            if any(abs(a[i]-b[i])<1e-9 for i in range(3)):
                vs=[Vector(v)+normal*0.00005 for v in vs]
            idx=len(verts);verts.extend(C@local@Vector(v) for v in vs);faces.append([idx+i for i in range(4)])
            u1,v1,u2,v2=face.get('uv',[0,0,1,1])
            coords=[(u1,v2),(u2,v2),(u2,v1),(u1,v1)]
            turns=int(face.get('rotation',0)/90)%4
            if turns:coords=coords[-turns:]+coords[:-turns]
            uvs.append([texture_uv(tidx,q) for q in coords]);tindices.append(tidx);stats['cube_faces']+=1
    if not faces:return
    mesh=bpy.data.meshes.new(e.get('name','part'))
    mesh.from_pydata(verts,[],faces);mesh.update()
    ob=bpy.data.objects.new('/'.join(path+[e.get('name','part')]),mesh);scene.collection.objects.link(ob)
    ob['blockbench_uuid']=e['uuid'];ob['source_path']='/'.join(path)
    for m in texture_materials:mesh.materials.append(m)
    uv=mesh.uv_layers.new(name='UVMap')
    for p,uvlist,tidx in zip(mesh.polygons,uvs,tindices):
        p.material_index=tidx
        for li,co in zip(p.loop_indices,uvlist):uv.data[li].uv=co
    stats['visible_elements']+=1;objects.append(ob)

def walk(entry,parent=Matrix.Identity(4),path=[],visible=True):
    if isinstance(entry,str):
        if entry in elements:build(elements[entry],parent,path,visible)
        return
    g=dict(groups.get(entry.get('uuid'),{}));g.update(entry)
    name=g.get('name',g.get('uuid','group'));p=path+[name]
    group_vis=g.get('visibility',True)
    if name in args.show_group or '/'.join(p) in args.show_group:group_vis=True
    if name in args.hide_group or '/'.join(p) in args.hide_group:group_vis=False
    vis=visible and group_vis and g.get('export',True)
    matrix=parent@pivot_matrix(g)
    for child in g.get('children',[]):walk(child,matrix,p,vis)
for entry in data.get('outliner',[]):walk(entry)

allv=[o.matrix_world@v.co for o in objects for v in o.data.vertices]
minv=Vector(tuple(min(v[i] for v in allv) for i in range(3)))
maxv=Vector(tuple(max(v[i] for v in allv) for i in range(3)))
center=(minv+maxv)/2
stats['bounds']=[list(minv),list(maxv)];(out/'render_stats.json').write_text(json.dumps(stats,indent=2))
def area(name,loc,energy,size,color):
    light=bpy.data.lights.new(name,'AREA');light.energy=energy*args.light_strength;light.shape='DISK';light.size=size;light.color=color
    ob=bpy.data.objects.new(name,light);scene.collection.objects.link(ob);ob.location=loc
    ob.rotation_euler=(center-ob.location).to_track_quat('-Z','Y').to_euler()
area('soft_key',(25,40,55),13000,35,(1,0.94,0.97))
area('soft_fill',(-28,28,28),9000,35,(0.9,0.94,1))
area('soft_back',(0,-25,45),11000,30,(1,0.93,0.99))
camdata=bpy.data.cameras.new('Camera');cam=bpy.data.objects.new('Camera',camdata);scene.collection.objects.link(cam);scene.camera=cam
camdata.type='ORTHO';camdata.lens=50
height=maxv.z-minv.z
views={
    'front':((0,90,center.z),(0,0,center.z),max(height*1.13, maxv.x-minv.x+3)),
    'three_quarter':((48,75,center.z+7),(0,0,center.z),height*1.15),
    'back':((0,-90,center.z+2),(0,0,center.z),height*1.13),
    'face':((0,80,25.5),(0,0,25.5),16),
    'side':((90,0,center.z),(0,0,center.z),height*1.13),
}
for view in [v for v in args.views.split(',') if v and v!='none']:
    loc,target,scale=views[view]
    cam.location=loc;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();camdata.ortho_scale=scale
    scene.render.filepath=str(out/(view+'.png'));bpy.ops.render.render(write_still=True)
    print('RENDERED',scene.render.filepath,flush=True)
if not args.no_export:
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'avatar_preview.blend'))
    bpy.ops.object.select_all(action='DESELECT')
    for ob in objects:ob.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
    # glTF already implements material backface culling. Its standard material
    # exporter needs the Principled node connected directly to Material Output.
    for mat in texture_materials:
        n=mat.node_tree.nodes;mat.node_tree.links.new(n.get('Principled BSDF').outputs['BSDF'],n.get('Material Output').inputs['Surface'])
    bpy.ops.export_scene.gltf(filepath=str(out/'avatar_preview.glb'),export_format='GLB',use_selection=True,export_yup=True)
print('COMPLETED',json.dumps(stats),flush=True)
