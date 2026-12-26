"""Where Blender's Properties editor has the wrench tab, "Add Modifier" and a modifier's settings
(user decision 2026-12-25: the teacher's hand points at the real button). Blender tells no script
where its buttons are, so this follows its own layout (measured in 5.3, interface sizes 1 and 1.5).
Lengths are in widget units from the top of the region. Pure logic; no Blender API."""
import re

GROUPS=(('TOOL',),('RENDER','OUTPUT','SCENE','VIEW_LAYER','COMPOSITOR','WORLD'),('COLLECTION',))    # the rest is one group
FIRST,PITCH,GAP=1.09,1.4,.37       # middle of the first tab, from tab to tab, extra between groups
ADD=(2.2,1.)                       # "Add Modifier": top, height
STACK=3.66                         # top of the first modifier
# Height of a modifier in pixels, (a, b): a × interface size + b × pixel size, measured with eight in a row, since a
# part can have 18 of them and a small error adds up. Then, for an open one as Blender adds it, the middle of its rows
# from its own top.
CLOSED=(23.35,3.7)
MODIFIERS={
    'BOOLEAN':((142.1,21.),{'operation':2.2,'object':4.65}),
    'MIRROR':((202.4,26.2),{'use_axis':2.2,'mirror_object':5.9}),
    'BEVEL':((233.5,34.8),{'width':4.55,'segments':5.8}),
    'ARRAY':((274.4,40.2),{'count':3.45,'use_relative_offset':5.,'use_constant_offset':10.,'constant_offset_x':11.55,'constant_offset_y':12.6,'constant_offset_z':13.6}),
    'SOLIDIFY':((321.1,50.5),{'thickness':3.45}),
}
ROW=1.1
OFFSET=3.8                         # what an Array's "Constant Offset" adds once its small arrow is open (Blender adds it folded)
ARROW=(1.7,.42)                    # middle of that arrow from the left, half the room around it (the tick box is next to it)
HEAD=(.98,.42)                     # the same for the arrow of the modifier itself
LETTERS=((.47,.09),(.65,.09),(.83,.09))    # the X, Y, Z buttons in a row: middle, half width, as shares of the editor's width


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


def is_open(pixels):
    """Whether the small arrow points down (open), from rows of brightness around it; None when there is no arrow."""
    back=pixels[0][0];on=[(x,y) for y,row in enumerate(pixels) for x,v in enumerate(row) if abs(v-back)>.12]
    if not on:return None
    wide,high=(max(c)-min(c) for c in zip(*on))
    return None if wide==high else wide>high


def setting(stack,index,name,opened=(),ui=(1.0416667,1.)):
    """(top, height) of the row `name` of modifier `index`; stack: [(type, open), ...];
    opened: the Arrays in it with their Constant Offset open; ui: interface size and pixel size. For a folded one, its head.
    None where it is not known."""
    if not 0<=index<len(stack) or any(t not in MODIFIERS for t,_ in stack[:index+1]):return None
    middle=MODIFIERS[stack[index][0]][1].get(name) if stack[index][1] else .68
    if middle is None:return None
    high=lambda size:(size[0]*ui[0]+size[1]*ui[1])/unit(*ui)
    return STACK+sum(high(MODIFIERS[t][0])+OFFSET*(i in opened) if shown else high(CLOSED) for i,(t,shown) in enumerate(stack[:index]))+middle-ROW/2,ROW
