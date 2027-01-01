"""Blender-native presentation vocabulary for the teacher reference. Pure.

The teacher's demonstration should read like Blender itself: mode and
select-mode headers, modal header text with the live value, axis constraint
colour, and an "Adjust Last Operation" panel. These are drawn imitations of
Blender's UI around actual native-operator results; nothing here runs an
operator, changes the learner's mode, or claims to be a recording.
"""
import math

OPERATOR_TITLES={
    'mesh.extrude_region_move':'Extrude Region and Move','mesh.draw_outline':'Draw the Outline',
    'mesh.bevel':'Bevel',
    'mesh.spin':'Spin',
    'mesh.merge':'Merge',
    'mesh.edge_face_add':'Make Edge/Face',
    'mesh.normals_make_consistent':'Recalculate Normals',
    'mesh.inset':'Inset Faces',
    'transform.translate':'Move',
    'transform.rotate':'Rotate',
    'transform.resize':'Resize',
    'mesh.subdivide':'Subdivide',
    'mesh.intersect_boolean':'Intersect (Boolean)',
    'mesh.duplicate_move':'Duplicate',
    'mesh.loopcut_slide':'Loop Cut and Slide',
    'mesh.primitive_cube_add':'Add Cube',
    'mesh.primitive_cylinder_add':'Add Cylinder',
    'mesh.primitive_cone_add':'Add Cone',
    'mesh.primitive_uv_sphere_add':'Add UV Sphere',
}
SELECT_MODES=('VERT','EDGE','FACE')
# Tools that pick their target by hovering, in any select mode (Ctrl+R): no
# select-mode switch and no selecting click is demonstrated (2026-12-08).
HOVER_OPERATORS=('mesh.loopcut_slide',)
BOOLEAN_CUTTER_SPLIT=.5  # same split as native_compiler
SELECT_KEYS={'VERT':'1','EDGE':'2','FACE':'3'}
SELECT_LABELS={'VERT':'Vertex','EDGE':'Edge','FACE':'Face'}
# Blender default theme axis colours (approximate).
AXIS_COLORS={'X':(1.,.21,.32,1.),'Y':(.55,.86,0.,1.),'Z':(.16,.56,1.,1.)}
# Blender default theme colours used for the teacher mesh (approximate).
THEME={
    'header':(.19,.19,.19,.96),'header_text':(.90,.90,.90,1),
    'button':(.33,.33,.33,1),'button_active':(.28,.45,.70,1),
    'panel':(.16,.16,.16,.94),'field':(.33,.33,.33,1),'label':(.80,.80,.80,1),
    'solid':(.62,.62,.62),'wire':(0.,0.,0.,.85),'select':(1.,.48,0.,1.),
    'face_select':(1.,.65,0.,.30),'vertex':(0.,0.,0.,1.),
}


def select_mode(selector):
    if isinstance(selector,dict):return selector.get('mode','EDGE')      # {'indices', 'mode'} (recorded lessons) or {'edges_on'}
    if selector in ('highest_edges','all_edges'):return 'EDGE'
    if selector=='all_verts':return 'VERT'
    return 'FACE'


def _f(v):return format(float(v),'.4f')


MM=[None]      # mm per Blender unit of the playing lesson; lengths are shown in mm when known


def _len(v,digits='.4f'):
    """A length as Blender shows it: in mm when the lesson's scale is known."""
    if MM[0]:return format(float(v)*MM[0],'.4g' if digits=='g' else '.2f')+' mm'
    return format(float(v),digits)+(' m' if digits=='g' else '')


def constraint_axis(step):
    op=step.get('operator');args=step.get('args',{})
    if op=='mesh.extrude_region_move':return 'Z'
    if op=='transform.rotate':return args.get('orient_axis','Z')
    if op in ('transform.translate','mesh.duplicate_move'):
        v=args.get('value',[0,0,0])
        nonzero=[a for a,x in zip('XYZ',v) if abs(float(x))>1e-9]
        return nonzero[0] if len(nonzero)==1 else None
    return None


def axis_progress(values,identity,t):
    """One axis at a time (script review 2026-12-10: "scale X, Y and Z
    separately"): per-axis progress 0..1 of a Scale/Move whose axes are
    shown one after another, each done just before its hold point."""
    axes=[i for i,x in enumerate(values) if abs(float(x)-identity)>1e-6]
    out=[0.]*len(values);n=len(axes) or 1
    for k,i in enumerate(axes):out[i]=max(0.,min(1.,(t*n-k)/.9))
    return out,axes


def header_text(step,t):
    """Blender-style modal header at operator progress t (0..1)."""
    op=step.get('operator');a=step.get('args',{});t=max(0.,min(1.,t))
    if op=='mesh.extrude_region_move':
        d=float(a['distance'])*t
        if step.get('frames') and not step['frames'][0].get('faces'):return f'D: {_len(d)}'      # one side of an outline
        if 'direction' in a:return f'D: {_len(d)} ({_len(d)}) along normal Z'      # E on a face (recorded lessons)
        return f'D: {_len(d)} ({_len(d)}) along global Z'
    if op=='mesh.intersect_boolean':
        # Mirrors the compiler: add the cutter cube, then cut with it.
        if t<BOOLEAN_CUTTER_SPLIT and 'cutter_size' in a:
            g=t/BOOLEAN_CUTTER_SPLIT;s=a['cutter_size']
            return 'Add Cube   Size: '+'  '.join(_f(float(n)*g) for n in s)
        return 'Intersect (Boolean)   '+str(a.get('operation','DIFFERENCE')).title()+'   Solver: '+('Fast' if a.get('solver')=='FLOAT' else 'Exact')
    if op=='mesh.bevel':
        return f"Width: {_len(float(a['offset'])*t)}   Segments: {a.get('segments',1)}   Profile: 0.5000"
    if op=='mesh.inset':
        return f"Thickness: {_len(float(a['thickness'])*t)}   Depth: {_len(float(a.get('depth',0))*t)}"
    if op=='transform.translate':
        pr,axes=axis_progress(a['value'],0.,t)
        cur=max((i for i in axes if pr[i]>0.),default=axes[0] if axes else 2)    # the axis being or just dragged
        return f"D: {_len(float(a['value'][cur])*pr[cur])} along global {'XYZ'[cur]}"
    if op=='mesh.duplicate_move':
        v=[float(x)*t for x in a['value']];axis=constraint_axis(step)
        if axis:return f"D: {_len(v['XYZ'.index(axis)])} along global {axis}"
        return 'Dx: '+_len(v[0])+'  Dy: '+_len(v[1])+'  Dz: '+_len(v[2])
    if op=='mesh.loopcut_slide':
        return f"Number of Cuts: {a.get('number_cuts',1)}   Factor: {float(a['factor'])*t:.4f}"
    if op=='transform.rotate':
        return f"Rot: {math.degrees(float(a['angle'])*t):.2f}°  along global {a.get('orient_axis','Z')}"
    if op=='transform.resize':
        pr,axes=axis_progress(a['value'],1.,t)
        if len(axes)>1:
            cur=max((i for i in axes if pr[i]>0.),default=axes[0])
            return f"Scale {'XYZ'[cur]}: {_f(1+(float(a['value'][cur])-1)*pr[cur])} along global {'XYZ'[cur]}"
        v=[1+(float(x)-1)*t for x in a['value']]
        return 'Scale X: '+_f(v[0])+'  Y: '+_f(v[1])+'  Z: '+_f(v[2])
    return OPERATOR_TITLES.get(op,'Operation')


def redo_rows(step):
    """Rows of Blender's 'Adjust Last Operation' panel for this operator."""
    op=step.get('operator');a=step.get('args',{})
    if op=='mesh.extrude_region_move':
        return [('Move X',_len(0,'g')),('Y',_len(0,'g')),('Z',_len(a['distance'],'g')),('Orientation','Normal' if 'direction' in a else 'Global')]
    if op=='mesh.bevel':
        return [('Affect','Edges'),('Width Type','Offset'),('Width',_len(a['offset'],'g')),('Segments',str(a.get('segments',1)))]
    if op=='mesh.inset':
        return [('Thickness',_len(a['thickness'],'g')),('Depth',_len(a.get('depth',0),'g'))]
    if op in ('transform.translate','mesh.duplicate_move'):
        return [(k,_len(v,'g')) for k,v in zip(('Move X','Y','Z'),a['value'])]
    if op=='transform.rotate':
        return [('Angle',format(math.degrees(float(a['angle'])),'.1f')+'°'),('Axis',a.get('orient_axis','Z'))]
    if op=='transform.resize':
        return [(k,format(float(v),'g')) for k,v in zip(('Scale X','Y','Z'),a['value'])]
    if op=='mesh.subdivide':
        return [('Number of Cuts',str(a.get('number_cuts',1)))]
    if op=='mesh.loopcut_slide':
        return [('Number of Cuts',str(a.get('number_cuts',1))),('Factor',format(float(a['factor']),'.3f'))]
    if op=='mesh.intersect_boolean':
        return [('Operation',str(a.get('operation','DIFFERENCE')).title()),('Solver','Fast' if a.get('solver')=='FLOAT' else 'Exact')]
    return []


# Learners are Blender novices (2026-12-08). Basic transforms are named once
# on a compact card; CAD-specific operations are explained once, with why
# they suit this design and one practical tip.
TOOL_TIERS={
    'transform.translate':'basic','transform.rotate':'basic','transform.resize':'basic',
    'mesh.extrude_region_move':'core','mesh.subdivide':'core',
    'mesh.bevel':'advanced','mesh.inset':'advanced','mesh.intersect_boolean':'advanced',
    'mesh.loopcut_slide':'advanced',
    # Adding a primitive shape (Shift+A) is taught by the start turn.
    'mesh.primitive_cube_add':'basic','mesh.primitive_cylinder_add':'basic','mesh.primitive_cone_add':'basic',
    'mesh.duplicate_move':'basic',
}
TOOL_TIPS={
    'mesh.extrude_region_move':'Type a number right after E for an exact distance; Alt+E offers extrude along normals.',
    'mesh.bevel':'Scroll the mouse wheel during Ctrl+B to change segments, then set the exact width in Adjust Last Operation.',
    'mesh.inset':'Press I twice to inset faces individually; hold Ctrl while dragging to add depth.',
    'mesh.intersect_boolean':'In Edit Mode the selected faces act as the cutter; the Exact solver is the most reliable on overlapping faces.',
    'mesh.subdivide':'Use Number of Cuts in Adjust Last Operation instead of repeating Subdivide.',
    'mesh.loopcut_slide':'Scroll before the first click for more cuts; right-click instead of the second click keeps it centred.',
}


# Operators that have no toolbar tool: where Blender's own menu puts them.
# How to do the operation itself once the tool is active and the selection
# made: the drag and the finish (user request 2026-12-08: Fusion-fine steps).
DRAG_HOW={
    'transform.resize':'Drag the red, green and blue square handles one at a time until your block matches the see-through teacher, then let go.',
    'transform.translate':'Drag the arrow that points the way the teacher moved it, until yours matches the see-through teacher, then let go.',
    'transform.rotate':'Drag the coloured ring around the axis the teacher turned, until yours matches, then let go.',
    'mesh.extrude_region_move':'Drag the yellow plus handle until your face reaches the see-through teacher, then let go.',
    'mesh.bevel':'Drag the yellow handle to round the edge until it matches the see-through teacher, then let go.',
    'mesh.inset':'Drag the yellow circle inward until your inner face matches the teacher, then let go.',
    'mesh.loopcut_slide':'Point at a side edge: a yellow line appears across. Click, slide it toward the back to the teacher\'s line, click again.',
    'mesh.subdivide':'Open the Edge menu in the header and choose Subdivide.',
    'mesh.intersect_boolean':'Open the Face menu in the header and choose Intersect (Boolean).',
}


MENU_PATHS={
    'mesh.intersect_boolean':'Edit Mode menu: Face ▸ Intersect (Boolean)',
    'mesh.subdivide':'Edit Mode menu: Edge ▸ Subdivide',
}


# --- Toolbar slot estimate ---------------------------------------------------
# Blender draws the single-column toolbar with ToolSelectPanelHelper: each tool
# (or tool group) is one button of scale_y 1.75 UI units; separators start a new
# aligned column. Constants calibrated against real Blender 5.3 toolbar pixels
# (display scale 1.04: first button 9 px down, 35.6 px pitch, 6.4 px group
# gap; predicted vs actual within 2 px). Re-check if Blender changes its
# toolbar layout; callers fall back to region-level guidance when unsupported.
BUTTON=34.2
TOP_PAD=8.6
SEPARATOR_GAP=6.1
SINGLE_COLUMN_MAX=80.


def toolbar_slot(entries,tool_id,ui_scale,region_width):
    """Return (offset_from_top, height) in pixels for a tool's button, or None.

    entries: toolbar items in order; None for a separator, otherwise a tuple of
    tool idnames sharing one button (a tool group)."""
    if not tool_id or ui_scale<=0 or region_width/ui_scale>SINGLE_COLUMN_MAX:return None
    h=BUTTON*ui_scale;y=TOP_PAD*ui_scale;started=False
    for entry in entries:
        if entry is None:
            if started:y+=SEPARATOR_GAP*ui_scale
            continue
        started=True
        if tool_id in entry:return y,h
        y+=h
    return None


# 3D Viewport header layout, from Blender's own text widths (user report
# 2026-12-08: fixed positions measured on Linux missed "Add" on a Mac). Units
# are pixels at UI scale 1 (measured on Blender 5.3, matched within 2 px);
# every value is multiplied by the real UI scale and the text widths are
# measured with Blender's UI font at runtime, so fonts and Retina follow.
HEADER_MODE_TEXT_X=72.0     # left edge of the mode menu's text ("Object Mode")
HEADER_MODE_ICON_X=48.0     # left edge of the mode menu
HEADER_ARROW_AFTER=14.4     # mode text end -> end of its dropdown arrow
HEADER_GAP_TEXT=16.3        # mode dropdown arrow -> start of "View" (Object Mode)
HEADER_GAP_MENU=15.6        # one menu's text end -> the next menu's text start
HEADER_SELECT_GAP=11.5      # dropdown arrow -> select-mode buttons (Edit Mode)
HEADER_SELECT_W=54.7        # the three select-mode buttons
HEADER_SELECT_AFTER=15.4    # select-mode buttons -> "View"
HEADER_MENU_PAD=8.0         # a menu button's padding either side of its text
OBJECT_MENUS=('View','Select','Add','Object')
EDIT_MENUS=('View','Select','Add','Mesh','Vertex','Edge','Face','UV')


def header_boxes(edit,width,ui):
    """{'mode', 'selectmode' (Edit Mode), 'View', 'Select', 'Add', ...: (x, w)} in
    header-region pixels. `width(text)` is the text width in pixels at this UI
    scale (Blender's UI font); `ui` the UI scale."""
    mode_text='Edit Mode' if edit else 'Object Mode'
    x=HEADER_MODE_TEXT_X*ui+width(mode_text)+HEADER_ARROW_AFTER*ui
    boxes={'mode':(HEADER_MODE_ICON_X*ui,x+3*ui-HEADER_MODE_ICON_X*ui)}
    if edit:
        sx=x+HEADER_SELECT_GAP*ui
        boxes['selectmode']=(sx-3*ui,HEADER_SELECT_W*ui+6*ui)
        x=sx+HEADER_SELECT_W*ui+HEADER_SELECT_AFTER*ui
    else:x+=HEADER_GAP_TEXT*ui
    for name in (EDIT_MENUS if edit else OBJECT_MENUS):
        w=width(name)
        boxes[name]=(x-HEADER_MENU_PAD*ui,w+2*HEADER_MENU_PAD*ui)
        x+=w+HEADER_GAP_MENU*ui
    boxes['add']=boxes['Add']
    return boxes


TOOL_BAR={'segments':(98.,152.)}       # x and width of a setting in the Bevel tool's own bar, at UI scale 1 (measured at 1, 1.25 and 2)


# When the computed layout cannot be trusted (user request 2026-12-08: "another
# person's Blender looks different"), the player frames the whole header or
# toolbar and names the control in words (plus a shortcut) instead of drawing a
# precise frame that might sit on empty space.
def header_doubt(boxes,region_width,scroll_x,translated,show_menus,prepended):
    """Why the computed header boxes may be wrong here, or None if they hold."""
    if translated:return 'language'          # menu names are not the English ones measured
    if not show_menus:return 'collapsed'     # menus folded into one button
    if prepended:return 'addon'              # an add-on draws before Blender's own header items
    if abs(scroll_x)>2:return 'scrolled'     # header scrolled sideways
    if not boxes or max(x+w for x,w in boxes.values())>region_width:return 'narrow'
    return None


def toolbar_doubt(slot,top,bottom,region_height):
    """Why a toolbar slot may be wrong or hidden, or None if it is on screen."""
    if slot is None:return 'unknown'         # wide toolbar with labels / columns, or tool not found
    if bottom<0 or top>region_height:return 'scrolled'
    return None
