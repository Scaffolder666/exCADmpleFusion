"""Where Blender's Properties editor has the wrench tab, "Add Modifier" and a modifier's settings
(user decision 2026-12-25: the teacher's hand points at the real button). Blender tells no script
where its buttons are, so this follows its own layout (measured in 5.3, interface sizes 1 and 1.5).
Lengths are in widget units from the top of the region. Pure logic; no Blender API."""
import re

GROUPS=(('TOOL',),('RENDER','OUTPUT','SCENE','VIEW_LAYER','COMPOSITOR','WORLD'),('COLLECTION',))    # the rest is one group
FIRST,PITCH,GAP=1.09,1.4,.37       # middle of the first tab, from tab to tab, extra between groups
ADD=(2.2,1.)                       # "Add Modifier": top, height
STACK=3.66                         # top of the first modifier
CLOSED=1.4                         # height of a folded modifier
# Height of an open modifier as Blender adds it, and the middle of its rows from its own top.
MODIFIERS={
    'BOOLEAN':(8.1,{'operation':2.2,'object':4.65}),
    'MIRROR':(11.4,{'use_axis':2.2,'mirror_object':5.9}),
    'BEVEL':(13.35,{'width':4.55,'segments':5.8}),
    'ARRAY':(15.65,{'count':3.45,'use_relative_offset':5.,'use_constant_offset':10.,'constant_offset_displace':10.}),
    'SOLIDIFY':(18.5,{'thickness':3.45}),
}
ROW=1.1


def unit(ui_scale,pixel_size=1.):
    return 18*ui_scale+2*pixel_size


def tabs_from_error(text):
    """The tabs shown now. Blender names them only when asked for one that does not exist."""
    return re.findall(r"'([A-Z_]+)'",str(text).partition('not found in')[2])


def tab(tabs,name='MODIFIER'):
    """(top, height) of a tab, or None."""
    if name not in tabs:return None
    group=lambda t:next((i for i,g in enumerate(GROUPS) if t in g),len(GROUPS))
    i=tabs.index(name);gaps=sum(group(a)!=group(b) for a,b in zip(tabs[:i],tabs[1:i+1]))
    return FIRST+PITCH*i+GAP*gaps-PITCH/2,PITCH


def setting(stack,index,name):
    """(top, height) of the row `name` of modifier `index`; stack: [(type, open), ...].
    None where it is not known."""
    if not 0<=index<len(stack) or not stack[index][1] or any(t not in MODIFIERS for t,_ in stack[:index+1]):return None
    middle=MODIFIERS[stack[index][0]][1].get(name)
    if middle is None:return None
    return STACK+sum(MODIFIERS[t][0] if is_open else CLOSED for t,is_open in stack[:index])+middle-ROW/2,ROW
