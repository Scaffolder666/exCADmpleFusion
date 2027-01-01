"""Writes assets/blender_icons.js from Blender's own icon files: toolbar icons (.dat) and menu icons (.svg).

Usage: make_blender_icons.py <blender>/5.3/datafiles/icons <folder with release/datafiles/icons_svg files> viewer/assets/blender_icons.js
"""
import json,re,sys
from pathlib import Path
from collections import defaultdict
dat,svg,out=map(Path,sys.argv[1:4])
TOOL={'Scale':'transform.resize','Rotate':'transform.rotate','Move':'transform.translate','Fatten':'transform.shrink_fatten','Inset':'mesh.inset',
 'Extrude':'mesh.extrude_region_move','Bevel':'mesh.bevel','Loop Cut':'mesh.loopcut_slide','Spin':'mesh.spin',
 'Outline':'gpencil.primitive_polyline','Add Cube':'mesh.primitive_cube_add_gizmo','Add Cylinder':'mesh.primitive_cylinder_add_gizmo'}
MENU={'Cube':'mesh_cube','Cylinder':'mesh_cylinder','Cone':'mesh_cone','Circle':'mesh_circle','Sphere':'mesh_uvsphere','Torus':'mesh_torus','Plane':'mesh_plane','Grid':'mesh_grid',
 'Curve':'curve_bezcurve','Boolean*':'mod_boolean','Array*':'mod_array','Mirror*':'mod_mirror','Bevel*':'mod_bevel','Solidify*':'mod_solidify','Subsurf*':'mod_subsurf','Screw*':'mod_screw',
 'Modifier*':'modifier','Duplicate':'duplicate','Delete':'trash','Fill':'facesel','Merge':'automerge_on','Recalculate Outside':'normals_face','Convert':'outliner_ob_mesh','Edit Mode':'editmode_hlt','Object Mode':'object_datamode','view':'hide_off'}
def toolbar(p):
    d=p.read_bytes();assert d[:3]==b'VCO' and d[3]==0;b=d[8:];n=len(b)//18;xy,c=b[:n*6],b[n*6:n*18];order=[];by=defaultdict(str)
    for t in range(n):
        q=xy[t*6:t*6+6];k=tuple(round(sum(c[t*12+4*v+j] for v in range(3))/3) for j in range(4))
        if k not in by:order.append(k)
        by[k]+='M%d %dL%d %dL%d %dz'%(q[0],255-q[1],q[2],255-q[3],q[4],255-q[5])
    # a hair of stroke in the same colour closes the seams between triangles
    return [22,22,211,211],''.join('<path fill="#%02x%02x%02x" stroke="#%02x%02x%02x" stroke-width="1"%s d="%s"/>'%(*k[:3],*k[:3],'' if k[3]>250 else ' opacity="%.2f"'%(k[3]/255),by[k]) for k in order)
def menu(p):
    s=p.read_text();box=[float(v) for v in re.search(r'viewBox="([^"]+)"',s)[1].split()]
    s=re.sub(r'<sodipodi:namedview.*?</sodipodi:namedview>|<sodipodi:namedview[^>]*/>','',s,flags=re.S);s=s[s.index('>',s.index('<svg'))+1:s.rindex('</svg>')]
    s=re.sub(r'\s(?:enable-background|id|(?:inkscape|sodipodi):[\w-]+)="[^"]*"','',s)
    assert set(re.findall(r'<([\w:]+)',s))<={'g','path'} and not re.search(r'\son\w+=|href|url\(',s),p
    return box,s.strip()
res={k:toolbar(dat/('ops.'+v+'.dat')) for k,v in TOOL.items()}|{k:menu(svg/(v+'.svg')) for k,v in MENU.items()}
out.write_text("/* Blender's own icons (Blender 5.3, GPL-2.0-or-later, blender.org), so a learner finds the same picture in Blender.\n   Made by tools/workflow/make_blender_icons.py; a name with * is a modifier. */\nconst BLENDER_ICONS="+json.dumps({k:{'box':' '.join('%g'%x for x in b),'svg':s} for k,(b,s) in res.items()},separators=(',',':')).replace('},','},\n')+';\n')
print(len(res),out.stat().st_size)
