import bpy
import math
import random
from mathutils import Vector

# LaidUpSeiner
# Wooden Alaskan purse seiner, laid up on the original boatyard datum.
# Metres, Z up, bow towards -Y. One stationary mesh. No UV layout.

random.seed(1957)
rng = random.Random(1957)
V = Vector
pi = math.pi
tau = 2.0*pi
sin = math.sin
cos = math.cos
LIMIT = 20000

# ---------------------------------------------------------------------------
# Procedural material construction
# ---------------------------------------------------------------------------

materials = []

class Field:
    def __init__(self,socket):
        self.socket = socket
    def __add__(self,b):
        return op('ADD',self,b)
    def __radd__(self,a):
        return op('ADD',a,self)
    def __sub__(self,b):
        return op('SUBTRACT',self,b)
    def __rsub__(self,a):
        return op('SUBTRACT',a,self)
    def __mul__(self,b):
        return op('MULTIPLY',self,b)
    def __rmul__(self,a):
        return op('MULTIPLY',a,self)
    def __truediv__(self,b):
        return op('DIVIDE',self,b)
    def __rtruediv__(self,a):
        return op('DIVIDE',a,self)
    def __neg__(self):
        return op('MULTIPLY',self,-1.)

def connect(socket,value):
    if isinstance(value,Field):
        links.new(value.socket,socket)
    elif isinstance(value,(int,float)):
        socket.default_value = float(value)
    elif isinstance(value,(tuple,list)):
        if socket.type=='RGBA' and len(value)==3:
            socket.default_value = (*value,1.)
        else:
            socket.default_value = value
    else:
        links.new(value,socket)

def op(kind,a,b=None,clamp=False):
    node = nodes.new('ShaderNodeMath')
    node.operation = kind
    node.use_clamp = clamp
    connect(node.inputs[0],a)
    if b is not None:
        connect(node.inputs[1],b)
    return Field(node.outputs[0])

def sat(a):
    return op('MULTIPLY',a,1.,True)

def ramp(a,low,high):
    return sat((a-low)*(1./(high-low)))

def ab(a):
    return op('ABSOLUTE',a)

def mx(a,b):
    return op('MAXIMUM',a,b)

def mn(a,b):
    return op('MINIMUM',a,b)

def fract(a):
    return op('FRACT',a)

def floorf(a):
    return op('FLOOR',a)

def periodic(a):
    return ab(fract(a+.5)-.5)

def sinus(a):
    return op('SINE',a)

def sqrtf(a):
    return op('SQRT',a)

def larger(a,b):
    return op('GREATER_THAN',a,b)

def hashed(a):
    return fract(sinus(a)*437.583)

def combine(x,y,z):
    node = nodes.new('ShaderNodeCombineXYZ')
    for socket,value in zip(node.inputs,(x,y,z)):
        connect(socket,value)
    return node.outputs[0]

def scaled(x,y,z):
    return combine(X*x,Y*y,Z*z)

def attribute(name):
    node = nodes.new('ShaderNodeAttribute')
    node.attribute_name = name
    return Field(node.outputs['Fac'])

def noise(scale=1.,detail=4.,rough=.68,coord=None,distortion=0.):
    node = nodes.new('ShaderNodeTexNoise')
    node.noise_dimensions = '3D'
    connect(node.inputs['Vector'],position if coord is None else coord)
    node.inputs['Scale'].default_value = scale
    node.inputs['Detail'].default_value = detail
    node.inputs['Roughness'].default_value = rough
    node.inputs['Distortion'].default_value = distortion
    return Field(node.outputs['Fac'])

def cells(scale,coord=None,two=False):
    node = nodes.new('ShaderNodeTexVoronoi')
    node.voronoi_dimensions = '2D' if two else '3D'
    node.feature = 'F1'
    node.distance = 'EUCLIDEAN'
    connect(node.inputs['Vector'],position if coord is None else coord)
    node.inputs['Scale'].default_value = scale
    node.inputs['Randomness'].default_value = 1.
    return Field(node.outputs['Distance'])

def mix(f,a,b):
    node = nodes.new('ShaderNodeMixRGB')
    node.blend_type = 'MIX'
    connect(node.inputs[0],f)
    connect(node.inputs[1],a)
    connect(node.inputs[2],b)
    return node.outputs[0]

def material(name):
    global nodes,links,shader,position,X,Y,Z
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes = m.node_tree.nodes
    links = m.node_tree.links
    nodes.clear()
    out = nodes.new('ShaderNodeOutputMaterial')
    out.location = (1100,0)
    shader = nodes.new('ShaderNodeBsdfPrincipled')
    shader.location = (810,0)
    links.new(shader.outputs['BSDF'],out.inputs['Surface'])
    tex = nodes.new('ShaderNodeTexCoord')
    position = tex.outputs['Object']
    sep = nodes.new('ShaderNodeSeparateXYZ')
    links.new(position,sep.inputs[0])
    X,Y,Z = (Field(sep.outputs[i]) for i in range(3))
    materials.append(m)
    return len(materials)-1

def finish(color,metal,roughness,height=None,strength=.3,distance=.003):
    connect(shader.inputs['Base Color'],color)
    connect(shader.inputs['Metallic'],metal)
    connect(shader.inputs['Roughness'],roughness)
    if height is not None:
        bump = nodes.new('ShaderNodeBump')
        bump.location = (550,-245)
        bump.inputs['Strength'].default_value = strength
        bump.inputs['Distance'].default_value = distance
        connect(bump.inputs['Height'],height)
        links.new(bump.outputs['Normal'],shader.inputs['Normal'])

def aged(name,dark,light,metal=0.,rough=.68,grain=(1.,1.,1.),
         scale=5.,rust=0.,salt=.08,bump=.0025,bare=None):
    idx = material(name)
    large = noise(.69,5,.72)
    medium = noise(scale,5,.71,scaled(*grain),.25)
    fine = noise(59.,3,.72)
    color = mix(ramp(large*.47+medium*.53,.295,.702),dark,light)
    height = medium*.64+fine*.36
    if bare is not None:
        field = noise(7.3,5,.74)*.65+fine*.35
        chips = ramp(field,.578,.585)*ramp(large,.29,.58)
        lip = ramp(field,.568,.577)*(1.-chips)
        color = mix(lip*.33,color,(.235,.214,.166))
        color = mix(chips,color,bare)
        height = height-chips*.32+lip*.12
    if rust>0.:
        runs = noise(4.1,5,.72,scaled(3.3,3.8,.41),.18)
        oxide = rust*ramp(runs*.46+medium*.36+fine*.18,.43,.608)
        oxcolor = mix(medium,(.036,.012,.006),(.218,.059,.016))
        color = mix(oxide,color,oxcolor)
        metal = metal*(1.-oxide*.95)
        height = height+oxide*.21
        rough = rough+oxide*.18
    if salt>0.:
        bloom = salt*ramp(large*.46+fine*.54,.488,.644)
        color = mix(bloom,color,(.455,.466,.411))
    finish(color,metal,sat(rough+(medium-.5)*.39),height,.39,bump)
    return idx

def marine_crust(zone,scale=45.,scraped=None,uv=None,density=.52):
    coarse = noise(2.76,4,.69,distortion=.28)
    group = noise(8.91,3,.67,distortion=.17)
    fine = noise(118.,2,.62)
    occupied = ramp(coarse*.62+group*.38,density,density+.041)*zone
    if scraped is not None:
        occupied = occupied*(1.-scraped)
    if uv is None:
        c1 = cells(scale)
        c2 = cells(scale*1.43,combine(X+1.293,Y-2.41,Z+.762))
    else:
        a,b = uv
        c1 = cells(scale,combine(a,b,0.),True)
        c2 = cells(scale*1.43,combine(a+1.293,b-2.41,0.),True)
    radius1 = .267+(coarse-.5)*.073+(fine-.5)*.008
    radius2 = .216+(group-.5)*.054
    ring1 = 1.-ramp(ab(c1-radius1),.026,.048)
    ring2 = 1.-ramp(ab(c2-radius2),.024,.043)
    secondary = ramp(group,.535,.602)
    ring = mx(ring1,ring2*secondary)*occupied
    center = mx(1.-ramp(c1,.112,.207),
                (1.-ramp(c2,.069,.153))*secondary)*occupied
    shell = ramp(group*.55+fine*.45,.592,.633)
    shell = shell*occupied*(1.-ramp(c1,.206,.29))
    return ring,center,shell

def deposit(color,zone,scale=45.,scraped=None,uv=None,density=.52):
    rings,centers,crust = marine_crust(zone,scale,scraped,uv,density)
    color = mix(centers*.36,color,(.043,.040,.029))
    color = mix(crust*.77,color,(.301,.302,.246))
    color = mix(rings*.94,color,(.571,.569,.489))
    return color,rings*.81+crust*.43-centers*.16

# ---------------------------------------------------------------------------
# Carvel planking, lifted paint, putty, stains and fouling
# ---------------------------------------------------------------------------

HULL = material('Carvel | lifted enamel, exposed coats and checked cedar')

course = attribute('course')
run = attribute('run')
wear = attribute('wear')
section_field = attribute('section')
side = larger(X,0.)
sun = ramp(X,-.5,1.7)

macro = noise(.373,5,.72,distortion=.26)
patch = noise(1.46,5,.73,distortion=.43)
flake = noise(5.67,5,.75,distortion=.39)
fine = noise(49.,4,.7)
micro = noise(126.,2,.7)
vertical = noise(1.,5,.7,scaled(9.7,12.6,.54),.18)
narrow = noise(1.,4,.7,scaled(23.,31.,.71),.14)

u = course*5.78+(fine-.5)*.011+(patch-.5)*.022
board_id = floorf(u)
near_course = floorf(u+.5)
board_tone = hashed(board_id*12.781+side*6.318+1.27)
board_age = hashed(board_id*23.136+side*8.403+2.43)
edge = periodic(u)

grain = noise(1.,5,.72,combine(run*.84,course*43.2,X*1.91+side*17.3),.43)
fiber = noise(1.,4,.69,combine(run*2.5,course*115.,X*3.72),.29)
finegrain = noise(1.,3,.66,combine(run*3.1,course*204.,X*4.86),.18)
longgrain = noise(1.,4,.71,combine(run*.46,course*18.3,X*.91+side*6.2),.42)

seamfield = noise(1.,3,.66,combine(run*.82,near_course*3.79,side*7.5+1.9),.18)
breakfield = noise(1.,4,.72,combine(run*1.41,near_course*5.32,side*11.6),.27)
failure = ramp(seamfield*.69+breakfield*.31,.511,.582)
failure = failure*ramp(patch*.36+grain*.64,.335,.515)
thin_line = 1.-ramp(edge,.004,.028)
open_line = 1.-ramp(edge,.012,.047)
opened = open_line*failure
putty_width = 1.-ramp(edge,.025,.071)
putty_loss = ramp(grain*.43+fine*.32+breakfield*.25,.462,.584)
remains = putty_width*failure*putty_loss*(1.-open_line*.77)

butt_offset = hashed(board_id*5.63+side*13.8)
butt_dist = periodic(run*.142+butt_offset)
butt_mask = (1.-ramp(butt_dist,.00027,.00113))*ramp(board_age,.15,.59)
end_wear = (1.-ramp(butt_dist,.002,.039))*ramp(board_age,.15,.59)

water_z = 3.125+(noise(.91,4,.67)-.5)*.067+(fine-.5)*.014
relative_water = Z-water_z
above = ramp(relative_water,-.004,.004)
bottom = 1.-above
high = ramp(Z,3.31,4.76)
chalk = sat(.085+high*.46+sun*.21+(macro-.5)*.63)

blue = mix(ramp(macro*.55+patch*.45,.297,.706),
           (.019,.067,.104),(.077,.195,.258))
blue = mix(chalk*.66,blue,(.167,.301,.352))
blue = mix(board_tone*.16,blue,(.099,.192,.238))
old_red = mix(ramp(macro*.58+patch*.42,.275,.711),
              (.079,.019,.012),(.232,.059,.032))
old_red = mix(board_tone*.18,old_red,(.152,.044,.027))
old_red = mix(ramp(patch*.7+flake*.3,.535,.589)*.63,
              old_red,(.118,.031,.019))
old_red = mix(ramp(macro*.54+flake*.46,.561,.61)*.53,
              old_red,(.227,.067,.035))
paint = mix(above,old_red,blue)
repair = ramp(patch*.71+flake*.19+fine*.10+board_tone*.045,.552,.598)
paint = mix(repair*.51,paint,mix(above,(.172,.044,.026),(.035,.114,.157)))

rail_wear = 1.-ramp(ab(course+.076),.062,.395)
bow_wear = 1.-ramp(Y,-9.45,-7.51)
stem_wear = (1.-ramp(ab(X),.15,.88))*bow_wear
garboards = (1.-ramp(ab(X),.17,1.14))*bottom
bilge = (1.-ramp(ab(course+2.1),.18,.85))*bottom
keel_wear = (1.-ramp(Z,1.41,1.79))*bottom

bow_clear = 1.-ramp(ab(Y+7.52),.54,.86)
bow_clear = bow_clear*(1.-ramp(ab(Z-3.753),.149,.266))
stern_clear = ramp(Y,8.37,8.74)*(1.-ramp(ab(X),.92,1.31))
stern_clear = stern_clear*(1.-ramp(ab(Z-4.025),.125,.241))
clear_paint = mx(bow_clear,stern_clear)

fittings = [
    (-1.,-5.32,3.35,.75,.155),(-1.,3.36,3.37,.83,.129),
    (1.,-3.70,3.04,.82,.179),(1.,-2.95,3.21,.59,.126),
    (1.,2.08,2.87,.73,.142),(1.,5.08,3.63,.64,.121),
    (-1.,1.034,4.35,1.38,.133),(1.,1.034,4.35,1.17,.138),
    (-1.,8.002,4.32,.91,.163),(1.,8.002,4.32,1.05,.154),
    (-1.,-6.787,4.55,.94,.211),(1.,-6.787,4.55,1.02,.218),
    (-1.,5.404,4.206,.93,.144),(1.,5.404,4.206,.87,.147),
    (-1.,7.146,4.296,.74,.159),(1.,7.146,4.296,.77,.151)
]
fitting_damage = 0.
fitting_drip = 0.
for s,yy,zz,length,size in fittings:
    valid = side if s>0. else 1.-side
    dy = ab(Y-yy)
    dz = zz-Z
    proximity = 1.-ramp(dy*.74+ab(dz),size*.43,size*2.01)
    fitting_damage = mx(fitting_damage,proximity*valid)
    trace = ab(Y-yy+(vertical-.5)*.023)
    taper = 1.-ramp(dz,.024,length)
    shaft = (1.-ramp(trace,.005,.051))*ramp(dz,-.025,.024)*taper
    wash = (1.-ramp(trace,.027,.151))*ramp(dz,-.031,.082)*taper
    fitting_drip = mx(fitting_drip,valid*(shaft*.85+wash*.31))

harsh = sat(mx(mx(rail_wear*.93,stem_wear),
               mx(garboards*.69,keel_wear*.75))
            +fitting_damage*.92+bow_wear*.18+bilge*.16)
island_field = macro*.22+patch*.39+flake*.23+longgrain*.09+fine*.07
island_field = island_field+(board_age-.5)*.036+harsh*.084
island_field = island_field+(wear-.32)*.015+(micro-.5)*.025
edge_zone = 1.-ramp(edge,.038,.252)
chip_field = longgrain*.31+grain*.24+flake*.21+fine*.14+micro*.10
chip_field = chip_field+(board_age-.5)*.071
scuff_field = noise(1.,5,.71,combine(run*.86,course*11.9,X*2.35),.52)
scuff_raw = scuff_field*.55+fiber*.20+flake*.25
chip_long = noise(1.,4,.73,
                  combine(run*3.64+board_age*13.7,
                          fract(u)*3.87+board_id*8.71,
                          X*.99+side*13.6),.37)
chip_small = noise(1.,4,.72,
                   combine(run*10.1+board_tone*7.4,
                           course*71.3,board_id*2.07+side*14.1),.31)
torn = (chip_long-.5)*.059+(chip_small-.5)*.049
torn = torn+(fiber-.5)*.026+(micro-.5)*.017
end_bias = end_wear*.017
edge_cut = (1.-ramp(edge,.002,.017))*.027

field_a = island_field-.579+torn+end_bias-edge_cut-(1.-harsh)*.027
field_b = chip_field+edge_zone*.105-.584+torn*.71+end_bias-edge_cut
field_b = field_b-(1.-edge_zone)*.037
field_c = scuff_raw-.605+torn*.54-(1.-sat(bilge*.61+harsh*.39))*.027
loss = mx(field_a,mx(field_b,field_c))-clear_paint*.105

outer = ramp(loss,-.0034,-.0018)
lift = ramp(loss,-.0068,-.0048)*(1.-outer)
dark_lip = outer*(1.-ramp(loss,.0003,.0021))
oldcoat = ramp(loss,.0013,.0031)
primer = ramp(loss,.0085,.0101)
damage = ramp(loss,.0158,.0174)

wood = mix(ramp(grain*.42+fiber*.27+longgrain*.31,.30,.70),
           (.037,.029,.019),(.196,.166,.121))
wood = mix(ramp(macro*.53+finegrain*.47,.353,.662)*.57,
           wood,(.157,.153,.134))
wood = mix(ramp(fiber*.63+finegrain*.37,.49,.672)*.31,
           wood,(.221,.202,.165))

grey_primer = mix(grain,(.118,.113,.094),(.239,.228,.194))
white_undercoat = mix(grain,(.186,.187,.161),(.367,.349,.277))
green_undercoat = mix(flake,(.036,.070,.051),(.101,.153,.111))
old_layer = mix(ramp(patch*.67+grain*.33,.437,.579),
                green_undercoat,white_undercoat)
old_layer = mix(above,mix(flake,(.084,.029,.017),(.205,.075,.039)),old_layer)
pale_lip = mix(above,(.259,.158,.108),(.376,.415,.372))
paint = mix(lift*.68,paint,pale_lip)
paint = mix(outer,paint,old_layer)
paint = mix(oldcoat,paint,old_layer)
paint = mix(primer,paint,grey_primer)
paint = mix(damage,paint,wood)
paint = mix(dark_lip*.86,paint,(.019,.016,.010))

checks_field = noise(1.,4,.70,combine(run*.61,course*63.,X*2.1),.39)
checks = 1.-ramp(ab(checks_field-.421),.002,.014)
checks = checks*ramp(longgrain*.7+patch*.3,.434,.577)
checks = checks*sat(damage*.93+primer*.16+bilge*.12)
hairline = 1.-ramp(ab(finegrain-.372),.002,.013)
hairline = hairline*damage*ramp(fiber,.42,.61)
paint = mix(checks*.91,paint,(.009,.008,.006))
paint = mix(hairline*.61,paint,(.019,.015,.010))

scrape_noise = noise(1.,3,.64,
                     combine(run*1.84,course*93.+run*4.3+
                             (patch-.5)*1.13,X*3.6),.10)
scrape = 1.-ramp(ab(scrape_noise-.482),.002,.022)
scrape = scrape*ramp(scuff_field*.58+patch*.42,.51,.632)
scrape = scrape*bottom*(.26+.74*bilge)
paint = mix(scrape*.68,paint,(.178,.147,.101))
paint = mix(thin_line*.43,paint,(.025,.030,.026))
paint = mix(opened*.94,paint,(.008,.010,.008))
paint = mix(remains*.88,paint,(.385,.373,.318))
paint = mix(butt_mask*.64,paint,(.022,.019,.014))

source = noise(1.,3,.68,combine(run*2.04,near_course*4.87,side*8.36))
lost_run = ramp(source*.63+seamfield*.37,.534,.610)
down_course = fract(-u)
seam_stain = lost_run*ramp(down_course,.014,.084)
seam_stain = seam_stain*(1.-ramp(down_course,.13,.98))
seam_stain = seam_stain*ramp(vertical*.67+narrow*.33,.452,.601)
guard_source = noise(1.,4,.69,combine(run*2.37,side*11.31,3.177))
guard_rust = ramp(guard_source,.49,.625)
guard_rust = guard_rust*ramp(vertical*.59+narrow*.41,.475,.608)
guard_rust = guard_rust*ramp(course,-1.78,-.086)
guard_rust = guard_rust*(1.-ramp(course,-.02,.145))

frame_coord = run*1.878
frame_index = floorf(frame_coord+.5)
plug_row = larger(fract(u),.5)
seed = frame_index*13.273+board_id*7.813+side*9.481+plug_row*4.133
nail_random = hashed(seed)
nail_offset = hashed(seed*1.437+3.21)
nail_dx = (fract(frame_coord+.5)-.5)/1.878+(nail_offset-.5)*.026
nail_dz = (fract(u)-.235-plug_row*.528-(nail_offset-.5)*.067)/5.78
nail_r = sqrtf(nail_dx*nail_dx+nail_dz*nail_dz)
plug_radius = .013+.004*hashed(seed*2.141)
nail_visible = .09+.58*ramp(nail_random,.16,.94)
nail_visible = nail_visible*sat(.69+primer*.38+failure*.24+bilge*.11)
nail_visible = nail_visible*(1.-clear_paint*.89)
plug = (1.-ramp(nail_r,plug_radius-.002,plug_radius))*nail_visible
nail_lip = (1.-ramp(ab(nail_r-plug_radius),.0008,.0034))*nail_visible
failed_plug = ramp(nail_random,.854,.983)
nail = (1.-ramp(nail_r,.004,.008))*failed_plug*nail_visible
plug_color = mix(above,(.112,.033,.021),(.061,.133,.171))
paint = mix(plug*.53,paint,plug_color)
paint = mix(nail_lip*.56,paint,(.038,.035,.026))
nail_run = 1.-ramp(ab(nail_dx+(narrow-.5)*.006),.002,.016)
nail_run = nail_run*ramp(-nail_dz,.002,.016)
nail_run = nail_run*(1.-ramp(-nail_dz,.021,.114))
nail_run = nail_run*failed_plug*nail_visible
rust_mask = sat(mx(fitting_drip,mx(guard_rust*.92,seam_stain*.69))
                +nail_run*.91)
rust_mask = rust_mask*(1.-clear_paint*.86)
rust_color = mix(ramp(flake,.32,.68),
                 (.047,.014,.005),(.248,.066,.014))
paint = mix(rust_mask,paint,rust_color)
paint = mix(nail_lip*failed_plug*.78,paint,(.113,.044,.017))
paint = mix(nail*.93,paint,(.026,.021,.015))

thread_field = noise(1.,3,.66,combine(run*45.,near_course*8.11,side*4.6),.18)
thread = 1.-ramp(ab(thread_field-.522),.002,.034)
thread = thread*failure*ramp(breakfield,.492,.633)
thread = thread*ramp(down_course,.006,.049)
thread = thread*(1.-ramp(down_course,.092,.48))
paint = mix(thread*.83,paint,(.102,.072,.039))

damp = ramp(macro*.59+vertical*.41,.473,.649)*bottom
damp = damp*(.21+.34*(1.-ramp(Z,1.61,3.09)))
paint = mix(damp,paint,(.039,.034,.023))
mud = 1.-ramp(Z+(patch-.5)*.49,1.32,1.72)
mud = mud*ramp(flake*.57+macro*.43,.334,.604)
paint = mix(mud*.78,paint,(.066,.047,.027))

weed_large = noise(.78,5,.73,distortion=.63)
weed_medium = noise(4.17,5,.73,distortion=.52)
weed_fine = noise(14.8,4,.71,distortion=.38)
weed_thin = noise(1.,4,.72,scaled(18.,23.,1.65),.31)
weed_cover = noise(1.,4,.70,combine(run*.68,X*.42+side*10.7,Z*.44),.34)
width = .047+.235*ramp(weed_large*.61+weed_medium*.39,.37,.625)
upper_edge = width*.29+(weed_medium-.5)*.086+(weed_fine-.5)*.044
lower_edge = -width*.71+(weed_medium-.5)*.078+(weed_fine-.5)*.058
drips = ramp(weed_thin*.69+weed_medium*.31,.515,.631)
lower_edge = lower_edge-drips*(.058+.102*weed_large)
band = ramp(relative_water-lower_edge,-.009,.012)
band = band*(1.-ramp(relative_water-upper_edge,-.009,.012))
colonies = ramp(weed_cover*.51+weed_large*.22+
                weed_medium*.18+fine*.09,.447,.532)
gaps = ramp(weed_medium*.37+weed_fine*.43+fine*.20,.349,.502)
weed = band*colonies*gaps
weed_color = mix(ramp(weed_medium*.53+grain*.47,.31,.68),
                 (.035,.028,.017),(.153,.126,.087))
weed_color = mix(ramp(weed_fine,.438,.638)*.68,
                 weed_color,(.118,.111,.083))
paint = mix(weed*.96,paint,weed_color)
slime = weed*ramp(weed_thin*.55+weed_large*.45,.514,.646)
paint = mix(slime*.58,paint,(.034,.056,.022))
dryweed = weed*ramp(fine*.41+weed_medium*.59,.492,.637)
paint = mix(dryweed*.68,paint,(.188,.172,.131))

cooler_long = ramp(Y,-1.90,-1.72)*(1.-ramp(Y,2.72,2.89))
cooler_band = ramp(section_field,4.98,5.24)
cooler_band = cooler_band*(1.-ramp(section_field,6.61,6.91))
cooler_zone = (1.-side)*cooler_long*cooler_band
clamp_distance = mn(mn(ab(Y+1.76),ab(Y+.63)),
                    mn(ab(Y-1.38),ab(Y-2.72)))
sheltered = 1.-ramp(clamp_distance,.042,.239)
cooler_cluster = ramp(noise(5.31,3,.68,
                      combine(run,course*1.26,side*3.71),.11),.507,.568)
cooler_zone = cooler_zone*sat(sheltered*.82+cooler_cluster*.73)
stern_zone = ramp(Y,4.77,6.54)*(1.-ramp(Z,3.31,3.64))
stern_zone = stern_zone*(1.-ramp(ab(X),.38,1.47))
garboard_zone = (1.-ramp(ab(X),.25,.61))*(1.-ramp(Z,1.49,1.92))
garboard_zone = garboard_zone*ramp(Y,-7.4,-4.9)
water_zone = (1.-ramp(ab(relative_water),.047,.176))
water_zone = water_zone*ramp(Y,4.82,7.21)*weed
fouled = sat(cooler_zone+garboard_zone*.84+stern_zone*.8+water_zone*.5)
clean_lanes = noise(1.,4,.62,combine(run*.43,course*4.29,X*.76),.12)
clean_lanes = ramp(clean_lanes*.78+grain*.22,.526,.559)
paint,marine_height = deposit(paint,fouled,42.,clean_lanes,
                              (run,course),.526)
salt = ramp(vertical*.36+fine*.39+patch*.25,.521,.645)
paint = mix(salt*.102,paint,(.489,.501,.454))

relief = (grain*.155+fiber*.124+finegrain*.087+fine*.095+
          marine_height+weed*.153-thin_line*.19-opened*.79-
          butt_mask*.55-outer*.165-oldcoat*.078-primer*.112-
          damage*.125+lift*.203-dark_lip*.128-checks*.51-
          hairline*.24-scrape*.29-nail_lip*.052-
          nail*.15+thread*.19)
rough = sat(.642+fine*.167+damage*.103+weed*.069-
            damp*.195-slime*.184)
finish(paint,0.,rough,relief,.69,.0068)

# ---------------------------------------------------------------------------
# Deck, bulwark caps, deadwood and rudder
# ---------------------------------------------------------------------------

DECK = material('Deck | grey caulked fir')
macro = noise(.76,5,.72)
grain = noise(1.,5,.72,scaled(37.,1.02,9.1),.39)
micro = noise(71.,3,.71)
u = X*7.47+(micro-.5)*.016
plank = floorf(u)
h = hashed(plank*8.971)
seams = 1.-ramp(periodic(u),.011,.034)
ends = 1.-ramp(periodic(Y*.217+h),.0004,.0017)
joints = mx(seams,ends)
deck_color = mix(ramp(macro*.38+grain*.62,.26,.73),
                 (.059,.047,.031),(.262,.235,.188))
deck_color = mix(h*.23,deck_color,(.174,.181,.163))
deck_color = mix(joints*.89,deck_color,(.012,.015,.012))
finish(deck_color,0.,.66+micro*.20,grain*.43-joints*.73,.56,.006)

def working_paint(name,dark,light,red=False,white=False,rudder=False):
    idx = material(name)
    wear = attribute('wear')
    macro = noise(.63,5,.72)
    patch = noise(2.81,5,.72,distortion=.39)
    flakes = noise(10.4,5,.75,distortion=.24)
    grain = noise(1.,5,.71,scaled(22.,1.49,31.),.39)
    fine = noise(71.,3,.69)
    fiber = noise(1.,4,.7,scaled(49.,2.1,87.),.21)
    color = mix(ramp(macro*.53+patch*.47,.299,.693),dark,light)
    field = patch*.39+flakes*.28+grain*.12+fine*.21+(wear-.25)*.056
    if red:
        field = field+(1.-ramp(Z,1.13,2.04))*.021
    exposed = ramp(field,.575,.578)
    grey = mix(ramp(grain*.61+fiber*.39,.306,.697),
               (.037,.028,.018),(.179,.152,.108))
    grey = mix(macro*.34,grey,(.145,.138,.116))
    undercoat = ramp(field,.560,.564)
    lip = ramp(field,.553,.557)*(1.-undercoat)
    shadow = undercoat*(1.-ramp(field,.564,.568))
    color = mix(lip*.61,color,(.311,.277,.217))
    color = mix(undercoat*.86,color,(.154,.146,.119))
    color = mix(exposed,color,grey)
    color = mix(shadow*.72,color,(.023,.017,.012))
    wet = ramp(macro*.62+patch*.38,.461,.668)
    checking = (1.-ramp(ab(fiber-.423),.003,.018))*exposed
    checking = checking*ramp(grain,.412,.602)
    color = mix(checking*.82,color,(.014,.011,.007))
    height = grain*.29+fine*.18+fiber*.14-exposed*.34
    height = height-checking*.51+lip*.19-undercoat*.12
    if red:
        lower = 1.-ramp(Z,1.26,1.72)
        mud = lower*ramp(flakes*.57+macro*.43,.371,.615)
        color = mix(wet*.29,color,(.052,.032,.018))
        color = mix(mud*.73,color,(.064,.049,.029))
        region = sat(ramp(Y,3.3,6.21)*.94+lower*.79)
        if rudder:
            lead = 1.-ramp(Y,6.99,7.32)
            trailing = ramp(Y,7.88,8.19)
            end = mx(1.-ramp(Z,1.39,1.86),ramp(Z,2.81,3.21))
            region = sat(.19+end*.56+mx(lead,trailing)*.33+
                         end*mx(lead,trailing)*.53)
        lanes = ramp(noise(1.,4,.68,scaled(3.1,.86,6.3),.18),.549,.586)
        color,crust = deposit(color,region,48.,lanes,(Y,Z),.512)
        height = height+crust
    else:
        grime = noise(1.,4,.7,scaled(8.7,13.1,.86),.32)
        color = mix(ramp(grime,.526,.666)*.23,color,(.087,.051,.024))
        if white:
            color = mix(ramp(patch,.47,.63)*.14,color,(.334,.344,.302))
    finish(color,0.,sat(.675+fine*.167-wet*.135),height,.55,.0047)
    return idx

CAP = working_paint('Caprail | rubbed ivory oak',
                    (.296,.284,.231),(.584,.567,.465),white=True)
BLUE = working_paint('Structural timber | faded blue',
                     (.018,.057,.081),(.076,.161,.199))
RED = working_paint('Deadwood | old red oxide',
                    (.078,.019,.011),(.212,.051,.026),red=True)
RUDDER = working_paint('Rudder | scraped antifouling and corner colonies',
                       (.078,.019,.011),(.212,.051,.026),
                       red=True,rudder=True)

# ---------------------------------------------------------------------------
# Boatyard timber
# ---------------------------------------------------------------------------

def shoring(name,direction,dark,light,grey_amount=.49):
    idx = material(name)
    piece = attribute('piece')
    if direction=='Z':
        along,across,across2 = Z,X,Y
    elif direction=='Y':
        along,across,across2 = Y,X,Z
    else:
        along,across,across2 = X,Y,Z
    large = noise(.73,5,.72)
    coarse = noise(1.,5,.73,combine(along*.83,across*13.2,across2*16.8),.68)
    grain = noise(1.,5,.72,combine(along*1.86,across*48.,across2*47.),.53)
    fine = noise(1.,3,.69,combine(along*5.1,across*103.,across2*108.),.31)
    saw = noise(1.,4,.69,combine(along*59.,across*4.2,across2*4.9),.23)
    checking = noise(1.,4,.68,combine(along*.71,across*21.,across2*28.),.63)
    longsplit = 1.-ramp(ab(checking-.403),.002,.018)
    longsplit = longsplit*ramp(coarse*.6+large*.4,.403,.547)
    splinters = ramp(grain*.6+fine*.4,.59,.677)
    base = mix(ramp(coarse*.43+large*.32+grain*.25,.3,.69),dark,light)
    base = mix(piece*.31,base,(.208,.186,.143))
    grey = ramp(large*.53+coarse*.47,.341,.622)
    base = mix(grey*grey_amount,base,(.171,.169,.147))
    base = mix(longsplit*.92,base,(.009,.008,.005))
    base = mix(splinters*.36,base,(.302,.256,.181))
    bottom = 1.-ramp(Z+(large-.5)*.32,.694,1.122)
    stain = bottom*ramp(coarse*.51+large*.49,.284,.625)
    base = mix(stain*.82,base,(.044,.039,.022))
    green = ramp(large*.55+grain*.45,.501,.65)*bottom
    base = mix(green*.47,base,(.042,.054,.023))
    height = grain*.32+fine*.27+saw*.18-longsplit*.89-splinters*.2
    finish(base,0.,sat(.766+fine*.172-stain*.125),height,.65,.008)
    return idx

OAK = shoring('Groundways | wet grey oak','Y',
              (.026,.021,.013),(.158,.127,.083))
BLOCK = shoring('Sole plates and cribbing | checked fir','X',
                (.047,.035,.022),(.234,.188,.124))
PROPWOOD = shoring('Side shores | rough sawn spruce','Z',
                   (.057,.049,.031),(.288,.238,.159))
CEDAR = shoring('Replacement shores | dark red cedar','Z',
                (.045,.024,.013),(.198,.111,.051),.27)
SILVERWOOD = shoring('Salvaged shores | silvered fir','Z',
                     (.069,.064,.047),(.267,.251,.196),.79)
WEDGE = shoring('Driven wedges | split hardwood','X',
                (.064,.034,.016),(.264,.164,.079),.24)
BOARD = shoring('Window boarding | weathered salvage','X',
                (.055,.049,.032),(.275,.246,.179))

# ---------------------------------------------------------------------------
# Wheelhouse
# ---------------------------------------------------------------------------

IVORY = material('House | chalked ivory, cracked corners and ledge runoff')
wear = attribute('wear')
large = noise(.66,5,.73)
middle = noise(3.69,5,.72,distortion=.33)
fine = noise(55.,3,.72)
flake = noise(10.7,5,.75,distortion=.38)
vertical = noise(1.,5,.71,scaled(15.,15.,.65),.22)
thin_run = noise(1.,4,.68,scaled(46.,42.,1.53),.17)
grain = noise(1.,5,.7,scaled(23.,27.,1.31),.39)

base = mix(ramp(large*.49+middle*.51,.287,.692),
           (.413,.401,.338),(.648,.627,.533))
sill = 1.-ramp(ab(Z-5.605),.054,.212)
eaves = ramp(Z,6.398,6.754)*(1.-ramp(Z,6.84,7.015))
corner = ramp(ab(X),1.959,2.273)
corner = corner*mx(1.-ramp(Y,-4.996,-4.184),ramp(Y,-1.263,-.392))
doorbase = 1.-ramp(Z,4.094,4.402)
north = 1.-ramp(X,-2.158,-.83)
sidewall = ramp(ab(X),1.97,2.19)

name_space = sidewall*(1.-ramp(ab(Y+3.25),.69,.89))
name_space = name_space*(1.-ramp(ab(Z-4.874),.249,.389))
door_area = sidewall*(1.-ramp(ab(Y+1.201),.358,.547))
handle_area = (1.-ramp(ab(Y+.966),.094,.224))*sidewall
handle_area = handle_area*(1.-ramp(ab(Z-4.82),.091,.21))
handrub = sat(door_area*.59+handle_area*.95+name_space*.96)

post_y = ab(Y+4.655)
for yy in (-3.687,-2.689,-1.708,-.651):
    post_y = mn(post_y,ab(Y-yy))
post_x = mn(ab(ab(X)-.454),ab(ab(X)-1.309))
post_dist = mn(post_y+(1.-sidewall)*3.,post_x+sidewall*3.)
post_zone = 1.-ramp(post_dist,.028,.153)
window_corner = post_zone*mx(1.-ramp(ab(Z-5.733),.036,.183),
                             1.-ramp(ab(Z-6.524),.029,.151))
sill_edge = sat(sill*.72+corner*.57+wear*.49+doorbase*.43+
                eaves*.28+window_corner*.83)
sill_edge = sill_edge*(1.-handrub*.76)

crackfield = noise(1.,4,.71,scaled(29.,31.,1.95),.48)
checks = 1.-ramp(ab(crackfield-.492),.001,.009)
checks = checks*ramp(middle,.39,.587)*sill_edge
straight_checks = noise(1.,3,.66,scaled(23.6,27.4,.87),.16)
long_checks = 1.-ramp(ab(straight_checks-.437),.0015,.009)
long_checks = long_checks*ramp(grain,.462,.625)*sill_edge
corner_splits = 1.-ramp(ab(straight_checks-.515),.002,.014)
corner_splits = corner_splits*window_corner
damage = middle*.35+flake*.35+fine*.19+grain*.11
damage = damage+sill_edge*.083-handrub*.083
chips = ramp(damage,.605,.609)
undercoat = ramp(damage,.589,.594)
lip = ramp(damage,.583,.587)*(1.-undercoat)
wood = mix(ramp(grain,.321,.68),(.049,.038,.025),(.209,.178,.127))
base = mix(lip*.63,base,(.699,.667,.559))
base = mix(undercoat*.70,base,(.267,.249,.197))
base = mix(chips,base,wood)
base = mix(mx(checks,mx(long_checks,corner_splits))*.83,
           base,(.054,.045,.031))

from_sill = ramp(Z,4.16,5.568)*(1.-ramp(Z,5.584,5.709))
from_roof = ramp(Z,5.716,6.628)*(1.-ramp(Z,6.65,6.84))
run_source = noise(1.,4,.68,combine(X*5.3,Y*5.8,.237),.27)
source_mask = ramp(run_source,.414,.593)
runs = ramp(vertical*.54+thin_run*.31+run_source*.15,.491,.583)
runs = runs*sat(from_sill*(.47+post_zone*.63)+from_roof*.61)
runs = runs*(.41+.59*source_mask)*(1.-handrub*.86)
base = mix(runs*.56,base,(.138,.118,.078))

shelter = sat(eaves*.94+sill*.71+north*.49+doorbase*.25+
              north*from_sill*.31+corner*.39)
shelter = shelter*(1.-handrub*.93)
mildew = ramp(large*.43+vertical*.37+run_source*.20,.479,.611)
mildew = mildew*shelter
black_mould = ramp(thin_run*.46+vertical*.34+flake*.20,.548,.605)
black_mould = black_mould*shelter
base = mix(mildew*.59,base,(.066,.086,.048))
base = mix(black_mould*.47,base,(.022,.032,.021))
toes = doorbase*ramp(middle,.33,.62)*(1.-handrub*.78)
base = mix(toes*.52,base,(.089,.084,.052))
base = mix(handrub*.21,base,(.562,.541,.451))
finish(base,0.,sat(.63+middle*.15+chips*.09-handrub*.083),
       middle*.12+fine*.16-chips*.53-checks*.59-
       long_checks*.49-corner_splits*.63+mildew*.07+lip*.14,
       .54,.0041)

def dusty_glass(name,cracked=False):
    idx = material(name)
    dust = noise(2.43,5,.71,distortion=.32)
    fine = noise(64.,3,.72)
    runs = noise(1.,4,.69,scaled(17.,18.,.88),.31)
    grime = ramp(dust*.43+fine*.31+runs*.26,.446,.627)
    col = mix(dust,(.004,.009,.012),(.022,.043,.051))
    col = mix(grime*.57,col,(.114,.125,.116))
    height = fine*.045
    if cracked:
        crack = 0.
        def fracture(x0,z0,x1,z1,width):
            dx,dz = x1-x0,z1-z0
            t = sat(((X-x0)*dx+(Z-z0)*dz)/(dx*dx+dz*dz))
            sx = X-(x0+t*dx)
            sz = Z-(z0+t*dz)
            return 1.-ramp(sqrtf(sx*sx+sz*sz)+(fine-.5)*.0024,
                           width*.24,width)
        for segment in [
            (.091,6.153,.143,6.241,.0041),
            (.143,6.241,.117,6.327,.0035),
            (.117,6.327,.188,6.449,.0028),
            (.091,6.153,.004,6.119,.0038),
            (.004,6.119,-.128,6.147,.0031),
            (-.128,6.147,-.264,6.074,.0026),
            (.091,6.153,.129,6.013,.0032),
            (.129,6.013,.203,5.922,.0024),
            (.091,6.153,.237,6.188,.0030),
            (.237,6.188,.314,6.262,.0024),
            (.143,6.241,.222,6.284,.0022),
            (.004,6.119,-.023,6.042,.0022)
        ]:
            crack = mx(crack,fracture(*segment))
        col = mix(crack*.78,col,(.381,.411,.389))
        height = height-crack*.24
    finish(col,.13,sat(.31+grime*.35),height,.27,.0015)
    return idx

GLASS = dusty_glass('Glazing | dust and old condensation')
CRACKED = dusty_glass('Glazing | fractured forward pane',True)

# ---------------------------------------------------------------------------
# Ironwork, running gear, zinc and cork
# ---------------------------------------------------------------------------

IRON = aged('Iron | laminar rust and wet scale',
            (.009,.012,.012),(.049,.057,.052),
            metal=.66,rough=.48,scale=5.83,rust=.98,salt=.09,bump=.0041)
STEEL = aged('Galvanised fittings | worn zinc and rust',
             (.049,.061,.062),(.173,.192,.184),
             metal=.68,rough=.52,scale=8.4,rust=.68,salt=.115,bump=.0025)
RAIL = aged('Rail tubes | failed galvanising',
            (.029,.037,.038),(.132,.149,.143),
            metal=.58,rough=.535,scale=5.9,rust=.94,salt=.132,bump=.0032)
RUDIRON = aged('Rudder straps | thick iron oxide',
               (.016,.014,.011),(.071,.053,.034),
               metal=.49,rough=.61,scale=9.1,rust=1.,salt=.085,bump=.0048)
BLACK = aged('Spars and stack | chalked black enamel',
             (.005,.008,.009),(.032,.042,.042),
             metal=.32,rough=.52,scale=4.1,rust=.41,salt=.055,
             bare=(.073,.065,.052))
BEARING = aged('Stern bearing | old greased bronze',
               (.031,.025,.013),(.142,.102,.043),
               metal=.72,rough=.475,scale=8.,salt=.065,bump=.0022,
               bare=(.041,.092,.065))
DARK = aged('Recesses | grease and tar',
            (.003,.004,.003),(.013,.016,.012),
            rough=.84,scale=12.,salt=.009)
WIRE = aged('Standing rigging | weathered wire rope',
            (.019,.026,.027),(.093,.111,.101),
            metal=.67,rough=.54,scale=15.,rust=.39,salt=.07)
ROPE = aged('Running gear | frayed tarred manila',
            (.042,.032,.019),(.172,.133,.075),
            rough=.87,scale=22.,salt=.105,bump=.0027)
OAKUM = aged('Oakum | loose tarred fibres',
             (.012,.008,.004),(.088,.055,.024),
             rough=.91,scale=38.,salt=.035,bump=.0021)
COTTON = aged('Caulking | exposed cotton and oakum',
              (.076,.055,.032),(.292,.257,.177),
              grain=(3.,4.,1.),rough=.89,scale=32.,salt=.10,bump=.002)
ROOF = aged('House roof | patched weathered canvas',
            (.089,.111,.111),(.232,.253,.231),
            rough=.82,grain=(1.4,.44,2.5),scale=4.,salt=.17,
            bump=.0031,bare=(.103,.104,.082))

BILGEIRON = material('Bilge shoe | continuous rubbed iron')
long_rust = noise(1.,4,.69,scaled(7.3,.82,8.1),.19)
fine = noise(43.,3,.71)
patina = noise(2.43,5,.71,distortion=.32)
color = mix(ramp(long_rust*.61+patina*.39,.319,.676),
            (.013,.016,.015),(.064,.057,.039))
oxide = ramp(patina*.56+fine*.44,.508,.64)
color = mix(oxide*.69,color,(.109,.036,.012))
finish(color,.38-oxide*.22,.61+fine*.17,
       long_rust*.31+fine*.24+oxide*.19,.39,.0028)

BEDDING = material('Bilge keel | thin red lead bedding compound')
bedding_grain = noise(1.,3,.64,scaled(8.,1.3,13.),.11)
bedding_fine = noise(67.,2,.61)
bedcolor = mix(bedding_grain,(.068,.022,.013),(.146,.052,.028))
bedcolor = mix(ramp(bedding_fine,.574,.641)*.19,bedcolor,(.185,.136,.084))
finish(bedcolor,0.,.74+bedding_fine*.10,
       bedding_grain*.21+bedding_fine*.14,.24,.0013)

COOLER = material('Grid cooler | dark copper and sharply edged verdigris')
under = attribute('wear')
large = noise(1.78,5,.73,distortion=.32)
mid = noise(9.82,4,.71,distortion=.25)
fine = noise(74.,3,.68)
etch = noise(145.,2,.62)
lengthgrain = noise(1.,4,.67,scaled(39.,3.9,41.),.17)
distance_to_clamp = mn(mn(ab(Y+1.76),ab(Y+.63)),
                       mn(ab(Y-1.38),ab(Y-2.72)))
clamped = 1.-ramp(distance_to_clamp,.024,.139)
lower = ramp(under,.54,.91)
protected = sat(clamped*.97+lower*.69)
corrosion = mid*.46+fine*.29+lengthgrain*.15+etch*.10
corrosion = corrosion+protected*.093
patina = ramp(corrosion,.588,.597)*protected
rim = ramp(corrosion,.577,.586)*(1.-patina)*protected
copper = mix(ramp(large*.53+lengthgrain*.47,.282,.713),
             (.022,.009,.004),(.092,.038,.014))
oxide = mix(mid,(.009,.026,.019),(.036,.077,.052))
copper = mix(patina*.94,copper,oxide)
copper = mix(rim*.64,copper,(.076,.124,.087))
salt = ramp(fine*.55+etch*.45+clamped*.072,.644,.660)
salt = salt*sat(clamped*.88+lower*.46)
copper = mix(salt*.61,copper,(.283,.289,.229))
rub = ramp(lengthgrain*.53+mid*.31+fine*.16,.568,.58)
rub = rub*(1.-protected*.92)*(1.-patina)
copper = mix(rub*.86,copper,(.149,.068,.025))
pits = (1.-ramp(cells(105.),.056,.134))*ramp(mid,.45,.608)
copper = mix(pits*.41,copper,(.012,.007,.004))
finish(copper,sat(.59-patina*.40-salt*.25+rub*.15),
       sat(.58+patina*.19+salt*.12-rub*.15),
       lengthgrain*.13+fine*.12+patina*.28+rim*.15+
       salt*.43-pits*.36,.53,.0024)

BRONZE = material('Screw | aged brown bronze with sheltered verdigris')
edgewear = attribute('wear')
hollow_field = attribute('section')
macro = noise(1.75,5,.72,distortion=.48)
flor = noise(5.3,5,.74,distortion=.57)
grain = noise(24.,5,.7)
fine = noise(93.,3,.69)
pitfield = noise(14.3,4,.73,distortion=.26)
radius = sqrtf(X*X+(Z-2.137)*(Z-2.137))
root = 1.-ramp(radius,.207,.449)
hub = 1.-ramp(radius,.171,.229)
outer_blade = ramp(radius,.373,.515)
hollow = sat(root*.78+hollow_field*.81+hub*.26)
hollow = hollow*(1.-outer_blade*.975)*(1.-edgewear*.78)
patina_field = macro*.31+flor*.36+grain*.19+pitfield*.14
patina = ramp(patina_field+hollow*.044,.498,.529)*hollow
base = mix(ramp(flor*.66+macro*.34,.28,.69),
           (.047,.023,.009),(.165,.079,.026))
satin_brown = mix(ramp(grain*.53+macro*.47,.31,.68),
                  (.059,.028,.010),(.184,.093,.032))
base = mix(outer_blade*.74,base,satin_brown)
green = mix(ramp(grain*.43+macro*.57,.33,.665),
            (.012,.034,.022),(.068,.125,.083))
base = mix(patina*.96,base,green)
verdigris = ramp(flor*.43+grain*.4+fine*.17,.555,.581)*hollow
base = mix(verdigris*.74,base,(.139,.217,.154))
scale = ramp(macro*.26+flor*.34+fine*.4,.594,.616)*hollow
base = mix(scale*.75,base,(.372,.389,.312))
rings,centers,crust = marine_crust(ramp(flor,.438,.60)*hollow,49.,
                                  density=.54)
base = mix(centers*.45,base,(.028,.024,.014))
base = mix(crust*.77,base,(.283,.292,.219))
base = mix(rings*.85,base,(.513,.512,.403))
edge_polish = ramp(edgewear,.67,.97)
edge_polish = edge_polish*(.46+.54*ramp(grain,.34,.66))
base = mix(edge_polish*.73,base,(.199,.113,.040))
nick = edge_polish*ramp(grain*.53+flor*.47,.603,.627)
base = mix(nick*.68,base,(.276,.154,.048))
metal = sat(.65-patina*.39-verdigris*.18-scale*.25-crust*.21+
            edge_polish*.18)
rough = sat(.55+patina*.19+scale*.11+crust*.09-edge_polish*.12)
finish(base,metal,rough,
       grain*.17+fine*.15+verdigris*.24+rings*.79+
       crust*.43+scale*.31-centers*.17,.51,.0028)

ZINC = material('Anodes | wasted zinc bar and powdery corrosion')
macro = noise(4.2,5,.73)
medium = noise(19.3,5,.76,distortion=.49)
fine = noise(97.,3,.72)
pits = (1.-ramp(cells(66.),.081,.221))*ramp(medium,.327,.581)
powder = ramp(macro*.29+medium*.38+fine*.33,.459,.556)
zinc = mix(medium,(.087,.096,.088),(.243,.252,.227))
zinc = mix(powder*.84,zinc,(.477,.483,.417))
zinc = mix(pits*.83,zinc,(.054,.058,.047))
finish(zinc,sat(.43-powder*.34),sat(.678+powder*.193),
       medium*.47+fine*.23+powder*.31-pits*.98,.78,.0068)

# ---------------------------------------------------------------------------
# Heavy canvas and its exposed contents
# ---------------------------------------------------------------------------

anchor_indices = (1,7,15,21)
anchor_angles = [-.92+4.98*j/22. for j in anchor_indices]
corner_angle = 1.546

def canvas_material(name,reverse=False):
    idx = material(name)
    cloth_u = attribute('run')
    cloth_v = attribute('piece')
    hem_distance = attribute('course')
    exposure = attribute('wear')
    rain_field = attribute('section')

    cloud = noise(.79,5,.72,distortion=.41)
    stain = noise(2.87,5,.72,distortion=.55)
    mottle = noise(10.7,5,.74,distortion=.38)
    fine = noise(62.,3,.69)
    tooth = noise(173.,2,.65)
    runoff = noise(1.,5,.72,scaled(18.,15.,1.27),.39)
    fibres = noise(1.,4,.66,combine(cloth_u*48.,cloth_v*3.,Z*5.),.25)

    # Four radial lashing tracks, each with branching pressure wrinkles.
    # The shallow grooves are material relief over the larger mesh folds.
    local_y = Y-4.
    radius = sqrtf(X*X+local_y*local_y)
    crown_mask = ramp(Z,4.79,5.055)
    fan_shadow = 0.
    fan_light = 0.
    track = 0.
    track_ridge = 0.
    wrinkle_rng = random.Random(44321)

    for index,a in enumerate(anchor_angles):
        longitudinal = X*cos(a)+local_y*sin(a)
        transverse = local_y*cos(a)-X*sin(a)
        direction_mask = ramp(longitudinal,.015,.19)
        contact = direction_mask*crown_mask
        dist = ab(transverse)
        track = mx(track,(1.-ramp(dist,.010,.042))*contact)
        track_ridge = mx(track_ridge,
                         (1.-ramp(ab(dist-.064),.009,.051))*contact)

        for k in range(6):
            start = (1.81,1.74,1.66,1.52,1.21,.83)[k]
            start += wrinkle_rng.uniform(-.052,.052)
            length = wrinkle_rng.uniform(.27,.785)
            spread = (-.65,-.37,-.19,.21,.445,.735)[k]
            spread += wrinkle_rng.uniform(-.076,.072)
            t = (start-longitudinal)/length
            extent = ramp(t,-.045,.035)*(1.-ramp(t,.70,1.))
            extent = extent*contact
            bend = wrinkle_rng.uniform(-.11,.11)
            centerline = (start-longitudinal)*spread
            centerline = centerline+bend*t*(1.-t)
            wander = (mottle-.5)*.008+(fine-.5)*.002
            signed = transverse-centerline+wander
            width = wrinkle_rng.uniform(.009,.019)
            fold = (1.-ramp(ab(signed),.0015,width))*extent
            shoulder = (1.-ramp(ab(signed-width*1.21),
                                 .002,width*1.28))*extent
            fan_shadow = mx(fan_shadow,fold)
            fan_light = mx(fan_light,shoulder)

    # Vertical break lines in the hanging folds.
    angular = op('ARCTAN2',local_y,X)
    hanging = 1.-ramp(hem_distance,.36,.96)
    gathered = periodic(angular*2.865+
                        .081*sinus(angular*7.0+Z*2.97)+
                        .047*sinus(Z*5.17+angular*3.7)+
                        (stain-.5)*.038)
    hanging_crease = (1.-ramp(gathered,.012,.068))*hanging
    hanging_ridge = (1.-ramp(ab(gathered-.098),.012,.074))*hanging

    low = sat((1.-exposure)*.83+rain_field*.86+
              fan_shadow*.44+track*.42+hanging_crease*.32)
    ridge = sat(exposure*.86+fan_light*.53+
                hanging_ridge*.43+track_ridge*.49)
    foot = 1.-ramp(hem_distance,.039,.31)

    canvas = mix(ramp(cloud*.52+stain*.48,.285,.707),
                 (.047,.062,.046),(.156,.176,.131))
    panel_number = floorf((cloth_u+.138)/.9)
    panel_age = hashed(panel_number*19.413+3.281)
    canvas = mix(panel_age*.17,canvas,(.192,.199,.151))

    bleach = sat(ridge*.86+ramp(Z,4.83,5.52)*.21)
    bleach = bleach*ramp(cloud*.33+stain*.49+mottle*.18,.238,.642)
    canvas = mix(bleach*.83,canvas,(.352,.356,.287))
    chalk = ramp(stain*.29+mottle*.46+fine*.25,.475,.645)*ridge
    canvas = mix(chalk*.39,canvas,(.416,.405,.326))

    if reverse:
        canvas = mix(.58,canvas,(.293,.284,.208))
        canvas = mix(stain*.24,canvas,(.385,.366,.273))

    pocket = sat(rain_field*.87+low*.68+foot*.39)
    mildew_source = cloud*.19+stain*.32+mottle*.34+fine*.15
    mildew = ramp(mildew_source+pocket*.13,.489,.621)*pocket
    mould = ramp(mottle*.53+fine*.34+tooth*.13,.536,.600)*pocket
    canvas = mix(low*.41,canvas,(.021,.031,.018))
    canvas = mix(mildew*.83,canvas,(.013,.026,.012))
    canvas = mix(mould*.74,canvas,(.005,.010,.005))
    wash = ramp(runoff*.67+stain*.33,.497,.635)
    wash = wash*sat(foot*.8+low*.48+rain_field*.34)
    canvas = mix(wash*.47,canvas,(.052,.046,.028))

    pool_edge = ab(rain_field-.53+(mottle-.5)*.102)
    tide_mark = (1.-ramp(pool_edge,.012,.061))*ramp(stain,.34,.61)
    sediment = ramp(rain_field+(stain-.5)*.26,.391,.788)
    canvas = mix(sediment*.63,canvas,(.041,.036,.021))
    canvas = mix(tide_mark*.49,canvas,(.104,.079,.041))
    grit = ramp(mottle*.41+fine*.42+tooth*.17,.566,.625)*sediment
    canvas = mix(grit*.71,canvas,(.143,.112,.061))

    # Continuous flat double-felled seams with fine recessed sewing.
    seam_coord = (cloth_u+.138+(fibres-.5)*.0018)/.9
    sd = periodic(seam_coord)*.9
    lap = 1.-ramp(sd,.017,.021)
    edge_line = 1.-ramp(ab(sd-.018),.0007,.0023)
    stitch_track = 1.-ramp(ab(sd-.0118),.00045,.00155)
    stitch_phase = periodic(cloth_v*143.+(fine-.5)*.14+panel_age*3.1)
    thread = stitch_track*(.61+.39*(1.-ramp(stitch_phase,.24,.41)))
    thread = thread*(.64+.36*ramp(stain,.32,.60))
    canvas = mix(lap*.23,canvas,(.112,.123,.091))
    canvas = mix(edge_line*.39,canvas,(.037,.046,.032))
    canvas = mix(thread*.48,canvas,(.253,.245,.186))

    hem = 1.-ramp(hem_distance,.044,.055)
    hem_top = 1.-ramp(ab(hem_distance-.046),.0015,.0045)
    hem_stitches = mx(1.-ramp(ab(hem_distance-.017),.0006,.002),
                      1.-ramp(ab(hem_distance-.037),.0006,.002))
    hem_stitches = hem_stitches*(.63+.37*(1.-ramp(
        periodic(cloth_u*129.3+cloth_v*61.1),.24,.42)))
    canvas = mix(hem*.29,canvas,(.067,.079,.054))
    canvas = mix(hem_top*.52,canvas,(.032,.037,.023))
    canvas = mix(hem_stitches*.49,canvas,(.273,.249,.175))

    # A faded sewn repair on the forward shoulder.
    px = (X+.697)*.953+(Y-3.129)*.303
    py = (Y-3.129)*.953-(X+.697)*.303
    patch_dist = mx(ab(px)-.252,ab(py)-.183)+(fine-.5)*.003
    patch_mask = (1.-ramp(patch_dist,-.002,.003))*ramp(Z,5.09,5.28)
    patch_edge = (1.-ramp(ab(patch_dist),.001,.004))*ramp(Z,5.09,5.28)
    patch_stitch = 1.-ramp(ab(patch_dist+.014),.0006,.0021)
    patch_stitch = patch_stitch*(.56+.44*(1.-ramp(
        periodic((px+py)*121.6),.26,.414)))*patch_mask
    repair_color = mix(stain,(.092,.103,.070),(.199,.202,.139))
    canvas = mix(patch_mask*.87,canvas,repair_color)
    canvas = mix(patch_edge*.73,canvas,(.039,.041,.024))
    canvas = mix(patch_stitch*.53,canvas,(.341,.302,.207))

    # Corroded eyelets and the short runoff stains beneath them.
    eye_phase = angular*(18./tau)+.114
    eye_x = periodic(eye_phase)*.665
    eye_y = hem_distance-.072
    eye_r = sqrtf(eye_x*eye_x+eye_y*eye_y)
    eye_zone = 1.-ramp(hem_distance,.132,.167)
    eye_ring = (1.-ramp(ab(eye_r-.019),.0024,.005))*eye_zone
    eye_hole = (1.-ramp(eye_r,.009,.013))*eye_zone
    eye_rust = (1.-ramp(eye_r+(mottle-.5)*.021,.019,.053))*eye_zone
    rust_rim = 1.-ramp(ab(eye_r-.029+(fine-.5)*.005),.002,.008)
    eye_run = (1.-ramp(eye_x,.003,.017))*ramp(.071-hem_distance,.008,.044)
    eye_run = eye_run*(1.-ramp(.071-hem_distance,.049,.076))
    eye_run = eye_run*ramp(stain,.29,.627)
    canvas = mix(eye_rust*.79,canvas,(.126,.043,.010))
    canvas = mix(rust_rim*eye_zone*.72,canvas,(.189,.064,.013))
    canvas = mix(eye_run*.79,canvas,(.122,.038,.009))
    canvas = mix(eye_ring*.95,canvas,(.067,.039,.017))
    canvas = mix(eye_hole*.98,canvas,(.006,.008,.004))

    # A single 150 mm split with fraying along the torn warp.
    tx = (X-.914)*.832+(Y-3.418)*.555
    ty = (Y-3.418)*.832-(X-.914)*.555
    cut_extent = 1.-ramp(ab(tx),.064,.075)
    cut_width = .009*(1.-ramp(ab(tx),.018,.075))
    cut_width = cut_width*(.67+.67*fine)
    cut_dist = ab(ty+(mottle-.5)*.009+(fine-.5)*.003)
    cut_support = cut_extent*ramp(Z,4.99,5.18)
    tear_mask = (1.-ramp(cut_dist-cut_width,-.001,.0014))*cut_support
    tear_lip = (1.-ramp(ab(cut_dist-cut_width-.0024),
                          .0004,.0031))*cut_support
    loose_warp = (1.-ramp(periodic(tx*203.+fine*.26),.04,.16))
    loose_warp = loose_warp*(1.-ramp(cut_dist,.005,.018))*cut_support
    canvas = mix(tear_mask*.99,canvas,(.003,.006,.003))
    canvas = mix(tear_lip*.81,canvas,(.290,.256,.172))
    canvas = mix(loose_warp*.61,canvas,(.215,.186,.117))

    # Irregular chalky gull droppings with dark centres and satellite marks.
    dropping = 0.
    core = 0.
    droplet_rng = random.Random(9167)
    for dx,dy,rx,ry,angle in [
        (-.95,3.56,.044,.066,.39),
        (.38,2.99,.027,.046,-.31),
        (1.08,4.72,.037,.054,.69),
        (-.23,4.94,.028,.037,.22)
    ]:
        du = (X-dx)*cos(angle)+(Y-dy)*sin(angle)
        dv = (Y-dy)*cos(angle)-(X-dx)*sin(angle)
        shape = sqrtf((du/rx)*(du/rx)+(dv/ry)*(dv/ry))
        shape = shape+(fine-.5)*.52+(mottle-.5)*.37
        body = (1.-ramp(shape,.79,1.05))*ramp(Z,4.98,5.15)
        dropping = mx(dropping,body)
        core = mx(core,(1.-ramp(shape,.19,.54))*body)
        for j in range(3):
            ox = droplet_rng.uniform(-.081,.081)
            oy = droplet_rng.uniform(-.077,.094)
            size = droplet_rng.uniform(.003,.010)
            distance = sqrtf((du-ox)*(du-ox)+(dv-oy)*(dv-oy))
            spot = (1.-ramp(distance,size*.56,size))*ramp(Z,4.98,5.15)
            dropping = mx(dropping,spot)
    canvas = mix(dropping*.89,canvas,(.526,.508,.404))
    canvas = mix(core*.76,canvas,(.090,.083,.049))

    # Small leaves caught in the dirty saddle.
    leaf_rng = random.Random(7331)
    leaf_mask = 0.
    leaf_vein = 0.
    leaf_brown = 0.
    for index in range(11):
        lx = leaf_rng.uniform(-.56,.55)
        ly = 4.105+.115*lx+leaf_rng.uniform(-.168,.158)
        orientation = leaf_rng.uniform(-pi,pi)
        length = leaf_rng.uniform(.026,.059)
        width = leaf_rng.uniform(.010,.023)
        lu = ((X-lx)*cos(orientation)+(Y-ly)*sin(orientation))/length
        lv = ((Y-ly)*cos(orientation)-(X-lx)*sin(orientation))/width
        margin = ab(lv+(lu*lu)*.12)+lu*lu+(fine-.5)*.15
        leaf = (1.-ramp(margin,.888,1.057))*ramp(rain_field,.12,.4)
        vein = (1.-ramp(ab(lv+lu*lu*.12),.024,.083))*leaf
        leaf_mask = mx(leaf_mask,leaf)
        leaf_vein = mx(leaf_vein,vein)
        leaf_brown = mx(leaf_brown,leaf*leaf_rng.uniform(.14,.96))
    leaf_color = mix(leaf_brown,(.058,.038,.014),(.175,.092,.024))
    canvas = mix(leaf_mask*.93,canvas,leaf_color)
    canvas = mix(leaf_vein*.56,canvas,(.221,.148,.052))

    # Small-scale fabric weave only affects the baked normal.
    warp = sinus(cloth_u*2280.+(fibres-.5)*1.31)
    weft = sinus(cloth_v*2460.+(fine-.5)*1.21)
    weave = warp*weft*.014+tooth*.026
    canvas_height = (weave+fine*.043+mottle*.046+
                     lap*.068-edge_line*.074+thread*.041+
                     hem*.111-hem_top*.071+hem_stitches*.063+
                     patch_mask*.135-patch_edge*.09+patch_stitch*.067+
                     eye_ring*.29-eye_hole*.43-tear_mask*.69+
                     tear_lip*.26+loose_warp*.116+
                     leaf_mask*.145+leaf_vein*.057+grit*.048+
                     dropping*.12-core*.037-
                     fan_shadow*.95+fan_light*.56-
                     hanging_crease*.78+hanging_ridge*.46-
                     track*.44+track_ridge*.25)
    canvas_rough = sat(.841+fine*.087+mildew*.054-
                       sediment*.125-low*.038+dropping*.057)
    finish(canvas,eye_ring*.27,canvas_rough,canvas_height,.71,.0072)
    return idx

CANVAS = canvas_material('Seine cover | stiff bleached flax and mould')
LINING = canvas_material('Seine cover | folded pale reverse',True)

NET = material('Exposed seine | dark brown-green bunched twine')
net_u = attribute('run')
net_v = attribute('piece')
large = noise(1.36,5,.73,distortion=.61)
medium = noise(7.9,5,.74,distortion=.48)
small = noise(36.,4,.72)
fine = noise(112.,3,.67)
crumple = noise(1.,4,.72,scaled(11.,12.,18.),.63)
warp = noise(1.,4,.72,scaled(19.,16.,9.),.42)
wa = net_u*40.8+(medium-.5)*1.47+(crumple-.5)*.91
wb = net_v*57.4+(warp-.5)*1.28+(small-.5)*.79
d1 = periodic(wa+wb)
d2 = periodic(wa-wb)
cord1 = 1.-ramp(d1,.024,.103)
cord2 = 1.-ramp(d2,.026,.108)
cord = mx(cord1,cord2)
knot = (1.-ramp(d1,.026,.132))*(1.-ramp(d2,.029,.139))
net_color = mix(ramp(large*.61+medium*.39,.305,.686),
                (.003,.004,.002),(.020,.025,.013))
net_color = mix(cord*.59,net_color,(.042,.046,.022))
net_color = mix(knot*.38,net_color,(.064,.058,.029))
net_color = mix(ramp(medium,.533,.65)*.41,net_color,(.027,.022,.012))
finish(net_color,0.,sat(.822+small*.13),
       small*.19+fine*.17+cord*.58+knot*.31+crumple*.18,.74,.0037)

def cork_material(name,dark,light):
    idx = material(name)
    along = attribute('course')
    endwear = attribute('wear')
    body = noise(5.7,5,.72,distortion=.52)
    grain = noise(32.,4,.74,distortion=.31)
    dust = noise(102.,3,.70)
    cavities = cells(83.)
    pits = 1.-ramp(cavities,.071,.204)
    failure = ramp(body*.31+grain*.49+dust*.20,.535,.601)
    color = mix(ramp(body*.62+grain*.38,.285,.661),dark,light)
    color = mix(failure*.73,color,(.086,.053,.024))
    color = mix(pits*.67,color,(.024,.015,.006))
    ends = ramp(endwear,.52,.91)
    color = mix(ends*.33,color,(.117,.077,.036))
    bore = ramp(ab(along),.946,.991)
    color = mix(bore*.97,color,(.012,.010,.005))
    salt = ramp(dust*.46+grain*.54,.55,.66)
    color = mix(salt*.25,color,(.384,.344,.241))
    finish(color,0.,.78+dust*.17,
           grain*.32+dust*.19-pits*.76-failure*.19-bore*.34,
           .65,.0042)
    return idx

CORK = cork_material('Floats | perished vermilion cork',
                     (.098,.035,.012),(.367,.137,.037))
CORK2 = cork_material('Floats | dirty cream cork',
                      (.142,.103,.052),(.396,.321,.188))
CORK3 = cork_material('Floats | old brown exposed cork',
                      (.052,.026,.009),(.206,.114,.042))

LASH = material('Lashings | greyed three-strand hemp')
rope_run = attribute('run')
rope_side = attribute('course')
fuzz = noise(124.,3,.71)
tar = noise(6.8,5,.71,distortion=.27)
hemp = noise(1.,4,.69,scaled(31.,29.,9.),.39)
lay = periodic(rope_side*3.+rope_run*24.4+(fuzz-.5)*.071)
strand_gap = 1.-ramp(lay,.019,.126)
hemp_color = mix(ramp(tar*.59+hemp*.41,.27,.69),
                 (.049,.038,.021),(.199,.161,.098))
hemp_color = mix(strand_gap*.47,hemp_color,(.031,.024,.013))
hemp_color = mix(ramp(fuzz,.549,.663)*.32,hemp_color,(.292,.255,.173))
finish(hemp_color,0.,.814+fuzz*.125,
       hemp*.21+fuzz*.18-strand_gap*.45,.62,.0021)

# ---------------------------------------------------------------------------
# Closed-solid construction and triangle accounting
# ---------------------------------------------------------------------------

parts = []
extras = []
current = None
piece_number = 0

class Extra:
    def __init__(self,priority):
        self.priority = priority
    def __enter__(self):
        global current
        self.previous = current
        current = []
        return self
    def __exit__(self,etype,exception,traceback):
        global current
        if etype is None and current:
            extras.append((self.priority,len(extras),current))
        current = self.previous

def put(vertices,faces,mids,details,smooth,courses=None,
        hard=None,runs=None,wears=None,pieces=None,sections=None):
    global piece_number
    vv = [V(p) for p in vertices]
    ref = vv[0]
    volume = 0.
    for f in faces:
        a = vv[f[0]]-ref
        for j in range(1,len(f)-1):
            volume += a.dot((vv[f[j]]-ref).cross(vv[f[j+1]]-ref))
    if volume<0.:
        faces = [tuple(reversed(f)) for f in faces]
    cost = sum(len(f)-2 for f in faces)
    piece_number += 1
    piece = (sin(piece_number*74.313)*43.783)%1.
    item = (
        vv,faces,mids,details,smooth,
        courses if courses is not None else [0.]*len(vv),
        hard if hard is not None else [],
        runs if runs is not None else [p.y for p in vv],
        wears if wears is not None else [.19]*len(vv),
        pieces if pieces is not None else [piece]*len(vv),
        sections if sections is not None else [0.]*len(vv),
        cost
    )
    (parts if current is None else current).append(item)

def at(value,i,j):
    return value(i,j) if callable(value) else value

def loft(rows,mat,detail=1.,smooth=False,closed=False,
         caps=None,capmat=None,courses=None,sharp=(),
         runs=None,wears=None,pieces=None,sections=None,
         diagonals=None):
    count = len(rows)
    n = len(rows[0])
    vv = [p for row in rows for p in row]
    ff,mm,dd,ss,hard = [],[],[],[],[]
    for i in range(count if closed else count-1):
        nxt = (i+1)%count
        for j in range(n):
            k = (j+1)%n
            face = (i*n+j,i*n+k,nxt*n+k,nxt*n+j)
            split = diagonals(i,j) if diagonals is not None else 0
            if split==1:
                made = [(face[0],face[1],face[2]),
                        (face[0],face[2],face[3])]
            elif split==-1:
                made = [(face[0],face[1],face[3]),
                        (face[1],face[2],face[3])]
            else:
                made = [face]
            for f in made:
                ff.append(f)
                mm.append(at(mat,i,j))
                dd.append(at(detail,i,j))
                ss.append(at(smooth,i,j))
            if j in sharp:
                hard.append((i*n+j,nxt*n+j))
    if not closed:
        endfaces = caps if caps is not None else [tuple(range(n))]
        for end in (0,1):
            offset = (count-1)*n if end else 0
            for face in endfaces:
                f = tuple(offset+j for j in face)
                ff.append(f if end else tuple(reversed(f)))
                mm.append(capmat if capmat is not None
                          else at(mat,count-2 if end else 0,0))
                dd.append(at(detail,count-2 if end else 0,0))
                ss.append(False)
            for j in range(n):
                hard.append((offset+j,offset+(j+1)%n))
    def flatten(a):
        return None if a is None else [x for row in a for x in row]
    put(vv,ff,mm,dd,ss,flatten(courses),hard,
        flatten(runs),flatten(wears),flatten(pieces),flatten(sections))

def basis(axis,ref=(1.,0.,0.)):
    w = V(axis).normalized()
    reference = V(ref)
    u = reference-w*reference.dot(w)
    if u.length<.00001:
        reference = V((0.,1.,0.))
        u = reference-w*reference.dot(w)
    if u.length<.00001:
        reference = V((0.,0.,1.))
        u = reference-w*reference.dot(w)
    u.normalize()
    return u,w.cross(u).normalized(),w

def rect(w,h,cut=0.):
    x,y = w*.5,h*.5
    c = min(cut,x*.75,y*.75)
    if c<=.00001:
        return [(-x,-y),(x,-y),(x,y),(-x,y)]
    return [(-x+c,-y),(x-c,-y),(x,-y+c),(x,y-c),
            (x-c,y),(-x+c,y),(-x,y-c),(-x,-y+c)]

def beam(a,b,w,h,mat,detail=1.,cut=.0,ref=(1.,0.,0.),endcut=.0):
    a,b = V(a),V(b)
    u,v,d = basis(b-a,ref)
    profile = rect(w,h,cut)
    if endcut>.00001:
        e = min(endcut,(b-a).length*.16,w*.17,h*.17)
        levels = [(a,1.-2.*e/w,1.-2.*e/h),(a+d*e,1.,1.),
                  (b-d*e,1.,1.),(b,1.-2.*e/w,1.-2.*e/h)]
    else:
        levels = [(a,1.,1.),(b,1.,1.)]
    rows = [[p+u*(x*sx)+v*(y*sy) for x,y in profile]
            for p,sx,sy in levels]
    wears = [[.84 if cut and j%2==0 else .29
              for j in range(len(profile))] for _ in levels]
    loft(rows,mat,detail,False,wears=wears)

def box(x,y,z,w,l,h,mat,detail=1.,cut=.0,endcut=.0):
    beam((x,y,z-h*.5),(x,y,z+h*.5),w,l,mat,detail,
         cut,(1.,0.,0.),endcut)

def turned(origin,axis,profile,mat,detail=1.,n=10,
           ref=(1.,0.,0.),phase=0.,smooth=True,wears=None,sections=None):
    origin = V(origin)
    u,v,w = basis(axis,ref)
    rows = []
    for p in profile:
        t,r = p[:2]
        r2 = p[2] if len(p)>2 else r
        rows.append([origin+w*t+u*(r*cos(phase+tau*j/n))+
                     v*(r2*sin(phase+tau*j/n)) for j in range(n)])
    ww = None if wears is None else [[value]*n for value in wears]
    qq = None if sections is None else [[value]*n for value in sections]
    loft(rows,mat,detail,smooth,wears=ww,sections=qq)

def pipe(a,b,r,mat,detail=1.,n=8,r2=None,ref=(1.,0.,0.)):
    a,b = V(a),V(b)
    turned(a,b-a,[(0.,r),((b-a).length,r if r2 is None else r2)],
           mat,detail,n,ref)

def pathpipe(path,r,mat,detail=.5,n=6,closed=False,ref=(0.,0.,1.),
             underside_field=False):
    ps = [V(p) for p in path]
    rows,ww = [],[]
    previous_u = None
    for i,p in enumerate(ps):
        if closed:
            tangent = ps[(i+1)%len(ps)]-ps[(i-1)%len(ps)]
        elif i==0:
            tangent = ps[1]-p
        elif i==len(ps)-1:
            tangent = p-ps[i-1]
        else:
            tangent = ps[i+1]-ps[i-1]
        u,v,w = basis(tangent,ref)
        if previous_u is not None and previous_u.dot(u)<0.:
            u.negate()
            v.negate()
        previous_u = u
        rr = r[i] if isinstance(r,(tuple,list)) else r
        offsets = [u*cos(tau*j/n)+v*sin(tau*j/n) for j in range(n)]
        rows.append([p+rr*q for q in offsets])
        ww.append([.5-.5*q.z for q in offsets])
    loft(rows,mat,detail,True,closed,wears=ww if underside_field else None)

def bolt(center,direction,radius=.025,length=.023,mat=STEEL,detail=1.):
    p = V(center)
    d = V(direction).normalized()
    pipe(p-d*.012,p+d*length,radius,mat,detail,6)

def clamp(x,a,b):
    return max(a,min(b,x))

def lerp(a,b,f):
    return a+(b-a)*f

def cost_now():
    return sum(part[-1] for part in parts)

# ---------------------------------------------------------------------------
# Original round-bilged lines plan
# ---------------------------------------------------------------------------

stations = [
    (-9.715,.072,1.648,4.670,5.455,1.000,1.355),
    (-9.485,.343,1.586,4.606,5.365,.963,1.205),
    (-9.125,.734,1.518,4.525,5.252,.892,.991),
    (-8.650,1.159,1.461,4.431,5.125,.782,.747),
    (-8.080,1.586,1.413,4.341,5.001,.659,.507),
    (-7.380,1.970,1.378,4.257,4.884,.525,.297),
    (-6.550,2.307,1.352,4.177,4.765,.383,.135),
    (-5.550,2.578,1.330,4.108,4.655,.246,.042),
    (-4.400,2.756,1.318,4.054,4.557,.129,.000),
    (-3.000,2.856,1.311,4.012,4.478,.052,.000),
    (-1.500,2.898,1.310,3.991,4.433,.009,.000),
    ( .000,2.906,1.338,3.980,4.410,.000,.000),
    (1.400,2.903,1.439,3.974,4.392,.000,.000),
    (2.600,2.891,1.662,3.971,4.380,.020,.000),
    (3.650,2.874,2.008,3.973,4.375,.054,.000),
    (4.450,2.855,2.376,3.981,4.380,.072,.000),
    (5.150,2.836,2.749,3.993,4.391,.053,.000),
    (5.650,2.818,3.003,4.005,4.404,.025,.000),
    (6.150,2.792,3.206,4.022,4.425,.000,.000),
    (6.600,2.754,3.327,4.040,4.448,.000,.000),
    (7.000,2.691,3.409,4.059,4.475,.000,.000),
    (7.400,2.592,3.468,4.081,4.504,.000,.000),
    (7.750,2.443,3.503,4.103,4.536,.000,.000),
    (8.080,2.214,3.537,4.125,4.568,.000,.000),
    (8.360,1.936,3.561,4.146,4.597,.000,.000),
    (8.595,1.602,3.582,4.163,4.621,.000,.000),
    (8.772,1.230,3.597,4.175,4.639,.000,.000),
    (8.890,.844,3.609,4.183,4.651,.000,.000),
    (8.958,.445,3.615,4.188,4.657,.000,.000),
    (8.981,.069,3.618,4.190,4.660,.000,.000)
]

full = [(0.,0.),(.260,.032),(.460,.085),(.625,.151),
        (.760,.236),(.862,.335),(.936,.444),(.979,.557),
        (.998,.671),(1.,.787),(.992,.897),(.978,1.)]
finebody = [(0.,0.),(.090,.051),(.167,.127),(.246,.218),
            (.333,.319),(.427,.427),(.521,.535),(.615,.638),
            (.709,.735),(.804,.827),(.902,.916),(1.,1.)]
counter = [(0.,0.),(.253,.015),(.465,.047),(.642,.109),
           (.781,.198),(.877,.304),(.940,.420),(.977,.544),
           (.997,.666),(1.,.786),(.991,.898),(.975,1.)]

def station(y):
    if y<=stations[0][0]:
        return stations[0]
    if y>=stations[-1][0]:
        return stations[-1]
    for a,b in zip(stations,stations[1:]):
        if a[0]<=y<=b[0]:
            f = (y-a[0])/(b[0]-a[0])
            return tuple(lerp(x,z,f) for x,z in zip(a,b))
    return stations[-1]

def half_section(st):
    y,b,k,d,t,f,rake = st
    aft = clamp((y-3.5)/2.6,0.,1.)
    result = []
    for j in range(len(full)):
        x = lerp(full[j][0],counter[j][0],aft)
        z = lerp(full[j][1],counter[j][1],aft)
        x = lerp(x,finebody[j][0],f)
        z = lerp(z,finebody[j][1],f)
        result.append(V((x*b,y+rake*(1.-z),k+(d-k)*z)))
    return result

def hull_at(y,j,side=1.):
    section = half_section(station(y))
    j = clamp(j,0.,len(section)-1.000001)
    k = int(j)
    p = section[k].lerp(section[k+1],j-k)
    p.x *= side
    return p

def underside(x,y):
    points = half_section(station(y))
    x = abs(x)
    for p,q in zip(points,points[1:]):
        if p.x<=x<=q.x and q.x-p.x>.000001:
            return lerp(p.z,q.z,(x-p.x)/(q.x-p.x))
    return points[-1].z

def deck_z(y):
    return station(y)[3]

def rail_x(y):
    return half_section(station(y))[-1].x

def gunwale(st):
    y,b,k,d,t,f,rake = st
    p = half_section(st)[-1]
    x = max(.05,p.x+f*.037-(1.-f)*.039)
    return x,y-.175*f*f,t

def hull_normal(y,j,side):
    t = hull_at(y,j+.08,side)-hull_at(y,j-.08,side)
    longitudinal = hull_at(y+.045,j,side)-hull_at(y-.045,j,side)
    normal = longitudinal.cross(t).normalized()
    if normal.x*side<0.:
        normal.negate()
    return normal

hullrows,course_rows,run_rows,wear_rows,section_rows = [],[],[],[],[]
station_runs = []
distance = 0.
last = None
for st in stations:
    section = half_section(st)
    if last is not None:
        distance += (section[-1]-last).length
    station_runs.append(distance)
    last = section[-1]
    distances = [0.]*len(section)
    for j in range(len(section)-2,-1,-1):
        distances[j] = distances[j+1]-(section[j+1]-section[j]).length
    hullrows.append(section+[V((-p.x,p.y,p.z)) for p in reversed(section[1:])])
    course_rows.append(distances+list(reversed(distances[1:])))
    runs = [distance+(p.y-st[0]) for p in section]
    run_rows.append(runs+list(reversed(runs[1:])))
    wear_list = [.86,.76,.58,.48,.49,.36,.22,.13,.14,.21,.33,.62]
    wear_rows.append(wear_list+list(reversed(wear_list[1:])))
    values = [float(j) for j in range(len(section))]
    section_rows.append(values+list(reversed(values[1:])))

nh = len(hullrows[0])
half_n = len(full)-1
endfaces = [(0,1,nh-1)]
for j in range(1,half_n):
    endfaces.append((j,j+1,nh-j-1,nh-j))

def hull_diagonal(i,j):
    if 7<=i<=15:
        if j==4:
            return 1
        if j==nh-5:
            return -1
    return 0

loft(hullrows,lambda i,j: DECK if j==half_n else HULL,
     lambda i,j: .43 if j==half_n else 1.,
     lambda i,j: j!=half_n,caps=endfaces,
     capmat=HULL,courses=course_rows,sharp=(half_n,half_n+1),
     runs=run_rows,wears=wear_rows,sections=section_rows,
     diagonals=hull_diagonal)

for side_sign in (-1.,1.):
    wall,cap,guard,wall_courses = [],[],[],[]
    wall_runs,wall_wear = [],[]
    for st,run_value in zip(stations,station_runs):
        y,b,k,d,t,f,rake = st
        p = half_section(st)[-1]
        x,ty,top = gunwale(st)
        thickness = min(.109,p.x*.68,x*.68)
        wall.append([(side_sign*(p.x-.013),y,d-.047),
                     (side_sign*x,ty,top-.044),
                     (side_sign*(x-thickness),ty,top-.044),
                     (side_sign*(p.x-thickness-.009),y,d-.038)])
        wall_courses.append([-.047,t-d-.044,t-d-.044,-.038])
        wall_runs.append([run_value]*4)
        wall_wear.append([.73,.67,.47,.54])
        width = min(.199,1.53*x)
        cx = x-thickness*.49
        cap_profile = [(-width*.5,-.039),(width*.5,-.039),
                       (width*.5,.015),(width*.36,.047),
                       (-width*.36,.047),(-width*.5,.015)]
        cap.append([(side_sign*(cx+u),ty,top-.012+z)
                    for u,z in cap_profile])
        prof = [(-.054,-.104),(.058,-.111),(.090,-.065),
                (.099,-.022),(.139,-.003),(.153,.020),
                (.132,.051),(.086,.071),(-.045,.089)]
        guard.append([(side_sign*(p.x+u),y,d+.052+z) for u,z in prof])
    loft(wall,lambda i,j: HULL if j==0 else BLUE,
         lambda i,j: 1. if j==0 else .48,True,
         courses=wall_courses,sharp=(0,1,2,3),
         runs=wall_runs,wears=wall_wear,
         sections=[[11.,12.,12.,11.] for _ in wall])
    loft(cap,CAP,.94,True,sharp=(0,1,2,5),
         wears=[[.62,.83,.95,.9,.6,.64] for _ in cap])
    loft(guard,lambda i,j: IRON if 3<=j<=6 else BLUE,
         1.,True,sharp=(0,1,2,3,7,8),
         wears=[[.32,.69,.85,.88,.94,.98,.94,.78,.39] for _ in guard])

st = stations[-1]
x,ty,top = gunwale(st)
beam((0.,st[0],st[3]-.028),(0.,ty,top-.035),.173,.123,BLUE,1.,.018)
box(0.,ty,top-.012,.184,.137,.094,CAP,.94,.022)
beam((-.176,8.967,4.254),(.176,8.967,4.254),
     .122,.135,BLUE,.96,.021,(0.,1.,0.))

# ---------------------------------------------------------------------------
# Keel, forefoot and rounded stem
# ---------------------------------------------------------------------------

keel_sections = [
    (-8.445,1.425,1.789,.112),(-8.219,1.237,1.677,.149),
    (-7.910,1.119,1.594,.167),(-7.575,1.080,1.523,.181),
    (-6.550,1.080,1.475,.188),(-4.250,1.080,1.441,.190),
    (-1.000,1.080,1.428,.190),(1.450,1.080,1.544,.193),
    (2.850,1.080,1.883,.196),(3.850,1.080,2.261,.199),
    (4.640,1.080,2.653,.193),(5.310,1.080,2.964,.174),
    (5.492,1.108,3.028,.158)
]
keelrows = []
for y,lo,hi,w in keel_sections:
    keelrows.append([(-w+.029,y,lo),(w-.029,y,lo),
                     (w,y,lo+.032),(w*.91,y,hi-.102),
                     (w*.72,y,hi),(-w*.72,y,hi),
                     (-w*.91,y,hi-.102),(-w,y,lo+.032)])
loft(keelrows,RED,1.,True,sharp=(0,1,2,3,4,5,6,7),
     wears=[[.97,.96,.91,.53,.31,.39,.57,.9] for _ in keelrows])

stem_levels = [
    (1.128,-7.998,-7.568,.171),
    (1.236,-8.269,-7.813,.162),
    (1.410,-8.455,-8.028,.154),
    (1.648,-8.584,-8.166,.143)
]
first_section = half_section(stations[0])
for p in first_section[1:]:
    fraction = (p.z-1.648)/(4.670-1.648)
    stem_levels.append((p.z,p.y-.201+.056*fraction,
                        p.y+.166,.138-.038*fraction))
stem_levels.extend([
    (4.917,-9.914,-9.585,.096),
    (5.194,-9.964,-9.655,.090),
    (5.447,-9.977,-9.725,.086)
])
stem_rows,iron_rows = [],[]
for z,front,back,w in stem_levels:
    stem_rows.append([(-w*.61,front,z),(w*.61,front,z),
                      (w,front+.055,z),(w,back-.038,z),
                      (w*.72,back,z),(-w*.72,back,z),
                      (-w,back-.038,z),(-w,front+.055,z)])
    iron_rows.append([(-.045,front+.013,z),(.045,front+.013,z),
                      (.052,front-.006,z),(.035,front-.029,z),
                      (-.035,front-.029,z),(-.052,front-.006,z)])
loft(stem_rows,lambda i,j: RED if stem_levels[i][0]<3.08 else BLUE,
     1.,True,sharp=(0,1,2,3,4,5,6,7),
     wears=[[.93,.96,.88,.58,.33,.33,.63,.89] for _ in stem_rows])
loft(iron_rows,IRON,1.,True,sharp=(0,1,2,5))
box(0.,-9.843,5.448,.193,.316,.096,CAP,.96,.044)
beam((0.,-7.63,1.099),(0.,5.43,1.099),.331,.038,IRON,.91,.008)

# ---------------------------------------------------------------------------
# Bedded bilge keels projected onto the hull triangles
# ---------------------------------------------------------------------------

def projected_bilge(i,f,q,s):
    def corner(row,j):
        p = hullrows[row][j].copy()
        p.x *= s
        return p
    a = corner(i,4)
    b = corner(i,5)
    c = corner(i+1,5)
    d = corner(i+1,4)
    if f<=q:
        p = a*(1.-q)+b*(q-f)+c*f
    else:
        p = a*(1.-f)+c*q+d*(f-q)
    tangent = ((b-a)*(1.-f)+(c-d)*f).normalized()
    longitudinal = ((d-a)*(1.-q)+(c-b)*q).normalized()
    normal = longitudinal.cross(tangent).normalized()
    if normal.x*s<0.:
        normal.negate()
    return p,tangent,normal

def bilge_interval(y):
    for i in range(7,16):
        ya,yb = stations[i][0],stations[i+1][0]
        if ya<=y<=yb:
            return i,(y-ya)/(yb-ya)
    return 15,1.

def bilge_frame(y,s):
    i,f = bilge_interval(y)
    p,t,n = projected_bilge(i,f,.56,s)
    reach = .158*clamp(min((y+4.56)/.88,(4.86-y)/.91),.17,1.)
    return p,t,n,reach

contact_q = .728
lower_q = .405
start_y,end_y = -4.435,4.72
bilge_samples = []
for i in range(7,16):
    ya,yb = stations[i][0],stations[i+1][0]
    fa = max(0.,(start_y-ya)/(yb-ya))
    fb = min(1.,(end_y-ya)/(yb-ya))
    if fb<=fa:
        continue
    samples = [fa,fb]
    for crossing in (lower_q,contact_q):
        if fa+1.e-7<crossing<fb-1.e-7:
            samples.append(crossing)
    for f in sorted(samples):
        yy = lerp(ya,yb,f)
        if bilge_samples and abs(yy-bilge_samples[-1][2])<1.e-6:
            continue
        bilge_samples.append((i,f,yy))

for s in (-1.,1.):
    rows = []
    for i,f,y in bilge_samples:
        p,t,n = projected_bilge(i,f,.56,s)
        lower,tl,nl = projected_bilge(i,f,lower_q,s)
        upper,tu,nu = projected_bilge(i,f,contact_q,s)
        reach = .158*clamp(min((y+4.56)/.88,(4.86-y)/.91),.17,1.)
        outer = p+n*reach
        rows.append([
            lower-nl*.019-tl*.006,
            lower+nl*.007+tl*.007,
            outer-n*.021-t*.047,
            outer+n*.004-t*.034,
            outer+n*.016,
            outer+n*.004+t*.034,
            outer-n*.021+t*.047,
            upper+nu*.008-tu*.012,
            upper,
            upper-nu*.025-tu*.004
        ])
    def shoe_material(i,j):
        if j in (2,3,4,5):
            return BILGEIRON
        if j in (0,7):
            return BEDDING
        return RED
    loft(rows,shoe_material,1.,True,sharp=(0,1,2,6,7,8,9),
         capmat=RED,
         wears=[[.43,.55,.78,.87,.94,.89,.78,.59,.45,.39] for _ in rows])
    for y in (-3.79,-2.16,-.49,1.18,2.83,4.09):
        p,t,n,reach = bilge_frame(y,s)
        center = p+n*(reach*.57)+t*.053
        bolt(center,t,.021,.013,RUDIRON)

# ---------------------------------------------------------------------------
# Sprung planks and loose caulking
# ---------------------------------------------------------------------------

def course_point(y,number,s):
    section = half_section(station(y))
    remaining = abs(number)/5.78
    for j in range(len(section)-1,0,-1):
        a,b = section[j],section[j-1]
        length = (b-a).length
        if remaining<=length:
            f = remaining/length
            p = a.lerp(b,f)
            p.x *= s
            return p,hull_normal(y,j-f,s)
        remaining -= length
    return hull_at(y,1.,s),hull_normal(y,1.,s)

def run_at(y):
    for i in range(len(stations)-1):
        a,b = stations[i][0],stations[i+1][0]
        if a<=y<=b:
            return lerp(station_runs[i],station_runs[i+1],(y-a)/(b-a))
    return station_runs[-1]

def sprung_plank(s,ys,number):
    rows,cc,rr,ww = [],[],[],[]
    for i,y in enumerate(ys):
        a,na = course_point(y,number,s)
        b,nb = course_point(y,number+1,s)
        lift = (.001,.0025,.006,.010)[i]
        low = b+nb*lift
        high = a+na*lift
        rows.append([a-na*.022,b-nb*.022,low,high])
        cc.append([-number/5.78,-(number+1)/5.78,
                   -(number+1)/5.78,-number/5.78])
        rr.append([run_at(y)]*4)
        ww.append([.38,.49,.73,.61])
    loft(rows,lambda i,j: HULL if j==2 else OAKUM,
         1.,False,capmat=OAKUM,courses=cc,runs=rr,wears=ww,
         sections=[[8.]*4 for _ in rows])
    y = ys[-1]
    a,na = course_point(y,number,s)
    b,nb = course_point(y,number+1,s)
    p = b+nb*.006
    along = 1. if ys[-1]>ys[0] else -1.
    pathpipe([p-nb*.016,
              p+nb*.012+V((0.,along*.018,-.013)),
              p+nb*.027+V((0.,along*.037,-.066)),
              p+nb*.043+V((0.,along*.022,-.129)),
              p+nb*.051+V((0.,along*.041,-.151))],
             [.008,.0075,.007,.006,.0053],COTTON,1.,4,False,(0.,1.,0.))
    with Extra(1):
        q = a.lerp(b,.76)+na*.004
        pathpipe([q-na*.012,q+na*.013+V((0.,-.013,-.014)),
                  q+na*.025+V((0.,-.034,-.054)),
                  q+na*.036+V((0.,-.016,-.099))],
                 [.0065,.006,.0055,.005],OAKUM,1.,4,False,(0.,1.,0.))

sprung_plank(-1.,(-3.00,-2.79,-2.57,-2.34),7)
sprung_plank(1.,(1.40,1.17,.89,.62),5)

# ---------------------------------------------------------------------------
# Port grid cooler and through-hull fittings
# ---------------------------------------------------------------------------

cool_y = [-1.76,-.85,.20,1.41,2.72]
for k in range(5):
    points = []
    for y in cool_y:
        p = hull_at(y,5.55+k*.267,-1.)
        p += V((-.083,0.,-.023))
        points.append(p)
    pathpipe(points,.0245,COOLER,1.,6,False,(1.,0.,0.),True)

for y in (cool_y[0],cool_y[-1]):
    a = hull_at(y,5.35,-1.)+V((-.081,0.,-.023))
    b = hull_at(y,6.84,-1.)+V((-.081,0.,-.023))
    pathpipe([a,b],.056,COOLER,1.,8,False,(0.,1.,0.),True)
    p = hull_at(y,6.12,-1.)
    pathpipe([p+V((.059,0.,.012)),p+V((-.105,0.,-.025))],
             .071,COOLER,1.,8,False,(0.,1.,0.),True)

for y in (-.63,1.38):
    a = hull_at(y,5.41,-1.)+V((-.108,0.,-.023))
    b = hull_at(y,6.76,-1.)+V((-.108,0.,-.023))
    beam(a,b,.045,.028,IRON,.98,.0,(0.,1.,0.))
    for p in (a,b):
        with Extra(2):
            pipe(p+V((.127,0.,.031)),p+V((-.008,0.,-.003)),
                 .023,RUDIRON,1.,6)

def through_hull(s,y,j,r):
    p = hull_at(y,j,s)
    normal = hull_normal(y,j,s)
    u,v,w = basis(normal,(0.,1.,0.))
    rows = []
    for distance,radius in [(-.052,r*.86),(.005,r),(.023,r),
                            (.032,r*.78),(.032,r*.57),(.013,r*.53)]:
        rows.append([p+w*distance+
                     radius*(u*cos(tau*i/8)+v*sin(tau*i/8))
                     for i in range(8)])
    loft(rows,lambda i,k: BEARING if i<4 else DARK,
         1.,True,capmat=DARK)

for args in [(-1.,-5.32,7.73,.087),(-1.,3.36,7.67,.073),
             (1.,-3.70,7.11,.109),(1.,-2.95,7.46,.067),
             (1.,2.08,6.51,.083),(1.,5.08,7.81,.064)]:
    through_hull(*args)

# ---------------------------------------------------------------------------
# Stern bearing, four-bladed propeller and rudder
# ---------------------------------------------------------------------------

shaft_z = 2.137
turned((0.,5.354,shaft_z),(0.,1.,0.),
       [(-.042,.181),(.039,.204),(.139,.204),(.161,.167),
        (.241,.158),(.259,.136),(.329,.136),(.345,.117)],
       lambda i,j: IRON if i<3 else BEARING,1.,12)
pipe((0.,5.625,shaft_z),(0.,6.299,shaft_z),.084,STEEL,1.,12)

blade_profile = [
    (.126,.071,.071,.008,.000),
    (.182,.107,.065,.011,.024),
    (.256,.151,.057,.015,.060),
    (.369,.199,.049,.019,.099),
    (.503,.232,.040,.016,.142),
    (.643,.239,.032,.008,.181),
    (.758,.217,.025,-.008,.217),
    (.837,.166,.019,-.019,.242),
    (.883,.098,.014,-.026,.263),
    (.902,.028,.009,-.029,.276)
]

for blade in range(4):
    rows,edge_values,hollow_values = [],[],[]
    for radius,chord,thickness,rake,sweep in blade_profile:
        angle = .435+blade*pi*.5+sweep
        radial = V((cos(angle),0.,sin(angle)))
        tangent = V((-sin(angle),0.,cos(angle)))
        pitch = math.atan(.225/(radius+.026))
        chord_dir = tangent*cos(pitch)+V((0.,sin(pitch),0.))
        foil_normal = V((0.,cos(pitch),0.))-tangent*sin(pitch)
        center = V((0.,6.103+rake,shaft_z))+radial*radius
        row,edges,hollows = [],[],[]
        for j in range(10):
            a = tau*j/10.
            s = cos(a)
            camber = .032*(1.-s*s)*(.98-radius*.55)
            row.append(center+chord_dir*(chord*s)+
                       foil_normal*(thickness*sin(a)*(1.-.26*s)+camber))
            leading = max(0.,s)**5
            trailing = max(0.,-s)**7*.53
            tip = clamp((radius-.829)/.073,0.,1.)*.82
            edges.append(max(leading,trailing,tip))
            pocket = max(0.,-sin(a))*(1.-s*s)
            pocket *= clamp((.53-radius)/.28,0.,1.)
            hollows.append(pocket)
        rows.append(row)
        edge_values.append(edges)
        hollow_values.append(hollows)
    loft(rows,BRONZE,1.,True,wears=edge_values,sections=hollow_values)

turned((0.,6.103,shaft_z),(0.,1.,0.),
       [(-.327,.088),(-.312,.112),(-.279,.146),
        (-.228,.172),(-.153,.190),(-.068,.201),
        (.023,.204),(.101,.195),(.167,.176),
        (.219,.150),(.251,.122),(.271,.093)],
       BRONZE,1.,14,
       wears=[.26,.17,.09,.08,.11,.18,.19,.12,.08,.12,.16,.25],
       sections=[.77,.96,.81,.63,.54,.36,.31,.42,.63,.83,.96,.8])
turned((0.,6.358,shaft_z),(0.,1.,0.),
       [(0.,.098),(.030,.113),(.110,.109),(.134,.080)],
       BEARING,1.,8,smooth=False)
pipe((0.,6.478,shaft_z),(0.,6.506,shaft_z),.063,BRONZE,1.,9)

shoe_rows = []
for y,z,w,h in [(5.10,1.147,.206,.135),(5.46,1.147,.206,.135),
                (5.69,1.154,.157,.125),(6.49,1.161,.132,.121),
                (6.84,1.175,.153,.151),(7.04,1.192,.118,.130)]:
    shoe_rows.append([(x,y,z+v) for x,v in rect(w*2.,h,.025)])
loft(shoe_rows,RUDIRON,1.,True,sharp=(0,2,4,6))
beam((0.,6.782,1.207),(0.,6.782,3.483),.151,.191,RUDIRON,1.,.028)
turned((0.,6.908,1.185),(0.,0.,1.),
       [(0.,.127),(.055,.141),(.126,.138),(.155,.107)],
       BEARING,1.,10)

rudder_rows = []
rudder_levels = [
    (1.308,6.912,7.925,.086),
    (1.355,6.887,8.100,.101),
    (1.502,6.881,8.214,.112),
    (1.796,6.881,8.226,.114),
    (1.863,6.881,8.190,.114),
    (1.942,6.881,8.232,.115),
    (2.489,6.881,8.255,.115),
    (2.563,6.881,8.226,.114),
    (2.632,6.881,8.260,.114),
    (2.959,6.884,8.272,.112),
    (3.168,6.896,8.137,.098),
    (3.241,6.915,7.975,.086)
]
rudder_profile = [
    (0.,0.),(.68,.033),(.98,.128),(1.,.283),
    (.82,.577),(.42,.882),(.0,1.),
    (-.42,.882),(-.82,.577),(-1.,.283),
    (-.98,.128),(-.68,.033)
]
for z,lead,trail,w in rudder_levels:
    rudder_rows.append([(u*w,lerp(lead,trail,v),z)
                        for u,v in rudder_profile])
loft(rudder_rows,RUDDER,1.,True,sharp=(6,),
     wears=[[.93,.68,.46,.25,.35,.72,.98,.69,.39,.23,.44,.71]
            for _ in rudder_rows])
pipe((0.,6.920,1.244),(0.,6.920,3.525),.072,BEARING,1.,10)

for z in (1.560,2.244,2.961):
    turned((0.,6.908,z),(0.,0.,1.),
           [(-.106,.095),(-.082,.126),(.078,.126),(.105,.096)],
           RUDIRON,1.,9)
    for s in (-1.,1.):
        path = [(s*.087,6.785,z),(s*.117,7.048,z),
                (s*.127,7.278,z),(s*.102,7.662,z),
                (s*.063,7.939,z)]
        rows = [[(x+u,y,zz+v) for u,v in rect(.026,.094)]
                for x,y,zz in path]
        loft(rows,RUDIRON,1.,False)
        for y,x in ((7.155,.135),(7.565,.118)):
            bolt((s*x,y,z),(s,0.,0.),.021,.017,RUDIRON)

def anode(s,cy,cz,cx,length,height):
    outline = [
        (-.50,-.31),(-.45,-.49),(-.16,-.46),(.12,-.49),
        (.45,-.47),(.50,-.31),(.50,.33),(.45,.48),
        (.14,.46),(-.19,.49),(-.45,.47),(-.50,.32)
    ]
    rows = []
    for level,scale in [(-.031,1.),(.011,.98),(.030,.90)]:
        row = []
        for j,(dy,dz) in enumerate(outline):
            erosion = rng.uniform(-.004,.002) if level>0. else 0.
            scale_z = scale*(1.+rng.uniform(-.041,.041))
            row.append((s*(cx+level+erosion),
                        cy+dy*length*scale,cz+dz*height*scale_z))
        rows.append(row)
    loft(rows,ZINC,1.,False,sharp=(0,5,6,11))
    for dy in (-length*.363,length*.363):
        bolt((s*(cx+.026),cy+dy,cz),(s,0.,0.),.015,.014,STEEL)

for s in (-1.,1.):
    anode(s,5.023,1.829,.188,.457,.108)
    anode(s,7.523,1.938,.111,.447,.092)
    for y in (5.266,5.426,6.558,6.862):
        with Extra(2):
            bolt((s*(.194 if y<5.5 else .133),y,1.161),
                 (s,0.,0.),.027,.023,RUDIRON)

# ---------------------------------------------------------------------------
# Groundways, cribbing and shaped shores
# ---------------------------------------------------------------------------

for s in (-1.,1.):
    beam((s*1.65,-11.,.720),(s*1.65,11.,.720),
         .260,.170,OAK,.87,.019,(1.,0.,0.),.012)

for i,y in enumerate((-7.29,-5.02,-2.64,-.27,2.04,4.25,5.145)):
    length = 3.90+rng.uniform(-.074,.093)
    skew = rng.uniform(-.043,.043)
    width = rng.uniform(.342,.408)
    beam((-length*.5,y-skew,.8735),(length*.5,y+skew,.8735),
         width,.137,BLOCK,.92,.017,(0.,1.,0.))
    box(rng.uniform(-.023,.023),y,1.011,
        rng.uniform(.673,.769),rng.uniform(.455,.527),.138,
        OAK,.98,.028)
    for s in (-1.,1.):
        with Extra(4):
            bolt((s*1.655,y+s*skew,.941),(0.,0.,1.),.031,.021,IRON,.83)

def wedge(cx,cy,w,l,low,top0,top1,mat,skew=0.):
    row0 = [(cx-w/2-skew,cy-l/2,low),
            (cx+w/2-skew,cy-l/2,low),
            (cx+w/2+skew,cy+l/2,low),
            (cx-w/2+skew,cy+l/2,low)]
    row1 = [(cx-w/2-skew,cy-l/2,top0),
            (cx+w/2-skew,cy-l/2,top0),
            (cx+w/2+skew,cy+l/2,top1),
            (cx-w/2+skew,cy+l/2,top1)]
    loft([row0,row1],mat,.95,False)

def split_post(footx,yy,bottom,topx,topy,w,l,twist,plane,mat):
    c = .019
    rows = []
    for fraction,gap,depth,drift in [
        (0.,.0015,.003,-.018),(.53,.003,.012,-.009),
        (.78,.009,.037,.008),(1.,.019,.064,.018)
    ]:
        centerx = lerp(footx,topx,fraction)
        centery = lerp(yy,topy,fraction)
        profile = [
            (-w*.5+c,-l*.5),(w*.5-c,-l*.5),
            (w*.5,-l*.5+c),(w*.5,drift-gap),
            (w*.5-depth,drift+.006),(w*.5,drift+gap),
            (w*.5,l*.5-c),(w*.5-c,l*.5),
            (-w*.5+c,l*.5),(-w*.5,l*.5-c),(-w*.5,-l*.5+c)
        ]
        row = []
        for u,v in profile:
            angle = twist*fraction
            x = centerx+u*cos(angle)-v*sin(angle)
            y = centery+u*sin(angle)+v*cos(angle)
            z0 = bottom+.132*v
            z1 = plane(x,y)-.102
            row.append((x,y,lerp(z0,z1,fraction)))
        rows.append(row)
    loft(rows,lambda i,j: OAKUM if j in (3,4) else mat,
         1.,False,capmat=mat)

for s in (-1.,1.):
    for i,basey in enumerate((-5.,-1.,3.,7.)):
        yy = basey+rng.uniform(-.039,.039)
        footx = s*(1.65+rng.uniform(-.026,.026))
        topx = s*([1.827,1.873,1.859,1.734][i]+rng.uniform(-.058,.058))
        topy = yy+rng.uniform(-.108,.108)
        topz = underside(topx,topy)
        foot = .942 if i==0 else .805
        if i!=0:
            box(footx,yy,foot+.037,rng.uniform(.302,.354),
                rng.uniform(.507,.584),.074,BLOCK,.92,.019)
            foot += .074
        drive = rng.uniform(-.051,.051)
        wedge(footx,yy+drive,.326,rng.uniform(.548,.637),
              foot-.004,foot+.043,foot+.119,WEDGE,
              rng.uniform(-.015,.015))
        bottom = foot+.057
        sx = (underside(topx+.056,topy)-underside(topx-.056,topy))/.112
        sy = (underside(topx,topy+.060)-underside(topx,topy-.060))/.120
        def plane(x,y):
            return topz+sx*(x-topx)+sy*(y-topy)
        w = rng.uniform(.224,.273)
        l = rng.uniform(.279,.348)
        corners = rect(w,l,rng.uniform(.014,.025))
        twist = rng.uniform(-.058,.058)
        shore_mat = PROPWOOD
        if (s<0. and i==1) or (s>0. and i==2):
            shore_mat = CEDAR
        elif (s<0. and i==3) or (s>0. and i==0):
            shore_mat = SILVERWOOD
        if s>0. and i==3:
            split_post(footx,yy,bottom,topx,topy,w,l,twist,plane,shore_mat)
        else:
            lower = [(footx+u,yy+v,bottom+.132*v) for u,v in corners]
            upper = []
            for u,v in corners:
                x = topx+u*cos(twist)-v*sin(twist)
                y = topy+u*sin(twist)+v*cos(twist)
                upper.append((x,y,plane(x,y)-.102))
            loft([lower,upper],shore_mat,.98,False)
        pad = rect(rng.uniform(.39,.431),rng.uniform(.461,.529),.029)
        lowrow,hirow = [],[]
        for u,v in pad:
            x,y = topx+u,topy+v
            z = plane(x,y)
            lowrow.append((x,y,z-.128))
            hirow.append((x,y,max(z+.036,underside(x,y)+.018)))
        loft([lowrow,hirow],BLOCK,.99,False)
        wedge_rows = []
        drive = rng.uniform(-.031,.031)
        for u,dz in [(-.237,.076),(.246,.014)]:
            x = topx+s*u+drive
            wedge_rows.append([(x,topy+v,plane(x,topy+v)-.118-k)
                               for v,k in [(-.193,0.),(.193,0.),
                                           (.193,dz),(-.193,dz)]])
        loft(wedge_rows,WEDGE,1.,False)
        if i>=2:
            high = V((topx,topy,topz-.25))
            low = V((s*1.65,yy+(.69 if i==3 else -.54),.817))
            beam(low,high,.108,.101,shore_mat,.91,.012,(1.,0.,0.))
        if i==3:
            high = V((topx,topy,topz-.44))
            low = V((s*1.65,yy-.88,.823))
            beam(low,high,.092,.090,OAK,.91,.010,(1.,0.,0.))
        with Extra(3):
            bolt((s*(abs(footx)+w*.49),yy,bottom+.122),
                 (s,0.,0.),.025,.019,IRON,.95)

# ---------------------------------------------------------------------------
# Rounded wheelhouse, roof and glazing
# ---------------------------------------------------------------------------

house_outline = [
    (-1.309,-5.571),(-.454,-5.654),(.454,-5.654),(1.309,-5.571),
    (1.790,-5.404),(2.107,-5.087),(2.230,-4.655),
    (2.230,-3.687),(2.230,-2.689),(2.230,-1.708),
    (2.230,-.651),(2.144,-.442),(1.923,-.350),
    (.663,-.350),(-.663,-.350),(-1.923,-.350),
    (-2.144,-.442),(-2.230,-.651),(-2.230,-1.708),
    (-2.230,-2.689),(-2.230,-3.687),(-2.230,-4.655),
    (-2.107,-5.087),(-1.790,-5.404)
]
shell_indices = [0,1,2,3,4,5,6,10,11,12,15,16,17,21,22,23]
shell_outline = [house_outline[i] for i in shell_indices]

def house_ring(z,dx=0.,dy=0.):
    return [(x*(1.+dx/2.23),-3.+(y+3.)*(1.+dy/2.654),z)
            for x,y in shell_outline]

house_levels = [
    (3.899,-.015,-.015),(4.022,.036,.036),
    (4.153,.036,.036),(4.178,.0,.0),(5.521,.0,.0),
    (5.548,.061,.061),(5.582,.081,.081),(5.681,.081,.081),
    (5.705,.013,.013),(6.557,.034,.035),(6.593,.088,.085),
    (6.665,.105,.103),(6.697,.064,.060),(6.813,.094,.108)
]
house_rows = [house_ring(*level) for level in house_levels]
house_mats = [BLUE,BLUE,BLUE,IVORY,CAP,CAP,CAP,CAP,IVORY,
              CAP,CAP,IVORY,IVORY]
house_wear = []
for i,row in enumerate(house_rows):
    amount = [.52,.81,.77,.48,.52,.95,.93,.86,.62,
              .45,.78,.7,.43,.51][i]
    house_wear.append([amount if j not in (1,2) else amount*.61
                       for j in range(len(row))])
loft(house_rows,lambda i,j: house_mats[i],.46,False,wears=house_wear)

roof_rows = [house_ring(*level) for level in [
    (6.770,.228,.220),(6.819,.265,.256),
    (7.026,.265,.256),(7.081,.217,.205),(7.105,.182,.171)]]
loft(roof_rows,lambda i,j: ROOF if i==3 else IVORY,
     .28,False,capmat=ROOF,
     wears=[[.61]*len(shell_outline),[.8]*len(shell_outline),
            [.89]*len(shell_outline),[.68]*len(shell_outline),
            [.51]*len(shell_outline)])

def wall_basis(i):
    a = V((*house_outline[i],0.))
    b = V((*house_outline[(i+1)%len(house_outline)],0.))
    tangent = (b-a).normalized()
    normal = V((tangent.y,-tangent.x,0.))
    return a,b,tangent,normal

def panel(center,tangent,normal,w,h,depth,mat,detail=.5,cut=.0):
    center,t,n = V(center),V(tangent),V(normal)
    up = V((0.,0.,1.))
    rows = []
    for offset in (-depth*.5,depth*.5):
        rows.append([center+t*x+up*z+n*offset for x,z in rect(w,h,cut)])
    loft(rows,mat,detail,False)

def framed_light(i,boarded=False):
    a,b,t,n = wall_basis(i)
    w = (b-a).length-.093
    if w<.205:
        return
    center = (a+b)*.5+V((0.,0.,6.125))
    h = .809
    rows = []
    for offset,shrink in [(-.008,0.),(.096,0.),(.104,.053),(.060,.072)]:
        rows.append([center+t*x+V((0.,0.,z))+n*offset
                     for x,z in rect(w-2.*shrink,h-2.*shrink)])
    vv = [p for row in rows for p in row]
    ff,mm,dd,ss = [],[],[],[]
    for k in range(3):
        for j in range(4):
            l = (j+1)%4
            ff.append((k*4+j,k*4+l,(k+1)*4+l,(k+1)*4+j))
            mm.append(IVORY if k!=2 else BLUE)
            dd.append(.48)
            ss.append(False)
    ff.extend([(3,2,1,0),(12,13,14,15)])
    mm.extend([IVORY,CRACKED if i==1 else GLASS])
    dd.extend([.19,.55 if i==1 else .46])
    ss.extend([False,False])
    wears = [.42,.42,.29,.29,.96,.96,.7,.71,
             .94,.94,.68,.68,.78,.78,.52,.52]
    put(vv,ff,mm,dd,ss,wears=wears)
    if boarded:
        for q in range(3):
            z = (q-1)*.247+rng.uniform(-.014,.014)
            p = center+n*(.122+.004*q)+V((0.,0.,z))
            skew = rng.uniform(-.031,.031)
            a1 = p-t*(w*.544)-V((0.,0.,skew))
            b1 = p+t*(w*.544)+V((0.,0.,skew))
            beam(a1,b1,.050,.219,BOARD,.58,.007,n)
            for sign in (-1.,1.):
                with Extra(5):
                    bolt(p+t*(w*.413*sign)+n*.024+V((0.,0.,skew*sign)),
                         n,.014,.011,IRON,.55)

for i in range(len(house_outline)):
    a,b,t,n = wall_basis(i)
    if (b-a).length>.366:
        framed_light(i,i in (7,20))

for s in (-1.,1.):
    for y in (-4.645,-1.709,-.659):
        beam((s*2.242,y,4.125),(s*2.242,y,5.568),.063,.090,CAP,.48)
    for y in (-3.685,-2.687):
        beam((s*2.242,y,4.125),(s*2.242,y,4.493),.063,.090,CAP,.48)
        beam((s*2.242,y,5.271),(s*2.242,y,5.568),.063,.090,CAP,.48)
    beam((s*2.245,-4.701,4.268),(s*2.245,-1.652,4.268),
         .065,.091,CAP,.48)

for i in (0,2):
    a,b,t,n = wall_basis(i)
    center = (a+b)*.5+V((0.,0.,4.921))
    u,v,w = basis(n,(0.,0.,1.))
    rows = []
    for offset,r in [(-.015,.212),(.039,.224),(.074,.209),
                     (.075,.159),(.044,.147)]:
        rows.append([center+w*offset+r*(u*cos(tau*j/10)+v*sin(tau*j/10))
                     for j in range(10)])
    loft(rows,lambda k,j: BEARING if k<3 else BLUE,
         .55,True,capmat=GLASS)

for s,y in ((1.,-1.178),(-1.,-1.236)):
    t = V((0.,1.,0.))
    n = V((s,0.,0.))
    c = V((s*2.232,y,4.829))
    panel(c+n*.021,t,n,.882,1.478,.074,BLUE,.56,.035)
    panel(c+n*.069,t,n,.775,1.387,.055,IVORY,.56,.028)
    panel(c+n*.102+V((0.,0.,.193)),t,n,.586,.678,.028,IVORY,.52)
    panel(c+n*.105+V((0.,0.,-.418)),t,n,.586,.361,.029,IVORY,.52)
    for z in (4.366,5.241):
        p = V((s*2.344,y-.338,z))
        pipe(p-V((0.,0.,.078)),p+V((0.,0.,.078)),.023,IRON,.52,6)
        panel(p+t*.069,t,n,.162,.047,.026,STEEL,.52)
    p = V((s*2.36,y+.251,4.82))
    pipe(p-n*.053,p+n*.026,.024,BEARING,.53,6)
    beam(p+n*.024,p+n*.024-t*.127,.035,.031,BEARING,.52,0.,n)
    beam((s*2.24,y-.488,4.105),(s*2.24,y+.488,4.105),
         .286,.075,BLOCK,.55,.012)
    with Extra(3):
        pathpipe([(s*2.267,y-.458,4.41),(s*2.372,y-.458,4.46),
                  (s*2.372,y-.458,5.26),(s*2.267,y-.458,5.31)],
                 .019,RAIL,.53,5,False,(0.,1.,0.))

turned((-1.267,-1.533,7.035),(0.,0.,1.),
       [(0.,.271),(.080,.274),(.123,.219),(.214,.176),
        (.920,.162),(.958,.195),(1.013,.195),(1.036,.164)],
       lambda i,j: IRON if i<3 or i>4 else BLACK,.26,9)
pipe((-1.267,-1.533,8.065),(-1.267,-1.533,8.079),.146,DARK,.23,9)

for x in (-1.824,1.824):
    with Extra(5):
        beam((x,-4.843,7.102),(x,-.836,7.102),.052,.043,STEEL,.23)
with Extra(4):
    turned((1.246,-1.457,7.068),(0.,0.,1.),
           [(0.,.183),(.068,.181),(.105,.121),(.255,.114),
            (.265,.193),(.304,.211),(.359,.132),(.376,.055)],
           IVORY,.26,8)
    pipe((1.246,-1.457,7.308),(1.246,-1.457,7.345),
         .148,DARK,.23,8)

# ---------------------------------------------------------------------------
# Deck fittings, windlass and side rails
# ---------------------------------------------------------------------------

def hatch(x,y,w,l):
    z = deck_z(y)
    box(x,y,z+.109,w,l,.284,BLUE,.43,.066)
    box(x,y,z+.271,w+.098,l+.093,.112,DECK,.45,.055)
    for dx in (-w*.302,w*.302):
        beam((x+dx,y-l*.518,z+.335),(x+dx,y+l*.518,z+.335),
             .062,.022,IRON,.46)
    with Extra(5):
        for dx in (-w*.302,w*.302):
            for dy in (-l*.407,l*.407):
                bolt((x+dx,y+dy,z+.345),(0.,0.,1.),.018,.012,STEEL,.42)

hatch(0.,-6.941,1.457,1.289)
hatch(.067,.658,1.596,1.262)

wy = -8.012
wz = deck_z(wy)
box(0.,wy,wz+.071,.913,.487,.163,IRON,.48,.048)
for s in (-1.,1.):
    beam((s*.229,wy,wz+.101),(s*.229,wy,wz+.385),
         .119,.27,BLUE,.45,.022)
    turned((s*.214,wy,wz+.368),(s,0.,0.),
           [(0.,.138),(.072,.166),(.108,.166),(.149,.119),
            (.255,.116),(.29,.168),(.327,.166)],
           IRON,.49,7,(0.,1.,0.))
pipe((-.255,wy,wz+.368),(.255,wy,wz+.368),.087,STEEL,.44,7)
with Extra(5):
    turned((-.178,wy,wz+.368),(1.,0.,0.),
           [(0.,.153),(.043,.174),(.075,.125),(.224,.125),
            (.256,.174),(.298,.153)],
           BEARING,.44,8,(0.,1.,0.))

rail_ys = [-2.05,-1.94,-.45,1.04,2.53,4.02,5.51,7.00,7.19]

def stanchion_x(y):
    return min(2.859,rail_x(y)-.017)

for s in (-1.,1.):
    rail = [(s*stanchion_x(y),y,4.953+.020*max(y-4.,0.))
            for y in rail_ys]
    pathpipe(rail,.041,RAIL,.48,6,False,(0.,0.,1.))
    for y in rail_ys[1:-1]:
        x = s*stanchion_x(y)
        z = deck_z(y)-.024
        top = 4.953+.020*max(y-4.,0.)
        pipe((x,y,z),(x,y,top+.008),.029,RAIL,.48,5)
        with Extra(5):
            turned((x,y,z+.006),(0.,0.,1.),
                   [(0.,.070),(.058,.067),(.097,.042)],IRON,.46,6)
    pathpipe([(s*stanchion_x(y),y,4.648+.019*max(y-4.,0.))
              for y in rail_ys],.014,WIRE,.43,5)
    for y in (rail_ys[0],rail_ys[-1]):
        x = s*stanchion_x(y)
        pipe((x,y,deck_z(y)-.013),(x,y,4.960+.020*max(y-4.,0.)),
             .030,RAIL,.46,5)

# ---------------------------------------------------------------------------
# Seine turntable and guard rail
# ---------------------------------------------------------------------------

turned((0.,4.,3.925),(0.,0.,1.),
       [(0.,1.642),(.082,1.742),(.124,1.952),(.195,2.072),
        (.263,2.072),(.306,1.984)],
       lambda i,j: IRON if i in (2,3) else BLUE,.4,20)

guard_arc = []
for j in range(23):
    a = -.92+4.98*j/22.
    guard_arc.append((2.322*cos(a),4.+2.322*sin(a),5.120))
pathpipe(guard_arc,.034,RAIL,.42,5)
for j in (0,3,6,9,12,15,18,21,22):
    a = -.92+4.98*j/22.
    x,y = 2.322*cos(a),4.+2.322*sin(a)
    pipe((x,y,deck_z(y)-.016),(x,y,5.131),.027,RAIL,.42,5)

# ---------------------------------------------------------------------------
# Mast, crosstree, boom, blocks and wire stays
# ---------------------------------------------------------------------------

turned((0.,-1.,3.930),(0.,0.,1.),
       [(0.,.151),(.194,.154),(2.994,.141),(3.238,.139),
        (3.421,.128),(6.917,.111),(8.789,.098),
        (9.451,.086),(9.540,.074),(9.580,.053)],
       BLACK,.2,9)
for z,r,h in [(7.148,.206,.101),(7.602,.155,.139),
              (11.361,.142,.151),(12.015,.123,.103),
              (12.794,.116,.096)]:
    pipe((0.,-1.,z-h*.5),(0.,-1.,z+h*.5),r,IRON,.24,7)

beam((-2.,-1.,11.36),(2.,-1.,11.36),.205,.179,
     BLACK,.2,.031,(0.,1.,0.))
for s in (-1.,1.):
    beam((s*.07,-1.,10.765),(s*.855,-1.,11.319),
         .067,.078,IRON,.2,0.,(0.,1.,0.))
    pipe((s*1.938,-1.,11.254),(s*1.938,-1.,11.464),
         .046,STEEL,.2,6)

def stay(a,b):
    a,b = V(a),V(b)
    d = (b-a).normalized()
    pipe(a,b,.017,WIRE,.27,5)
    turned(a,d,[(.012,.038),(.089,.042),(.128,.029),
                (.302,.029),(.344,.040),(.393,.024)],
           STEEL,.49,5)
    with Extra(5):
        pipe(a+d*.128,a+d*.297,.035,BEARING,.49,6)

for s in (-1.,1.):
    foot = V((s*2.856,1.034,4.093))
    stay(foot,(s*.044,-1.,12.808))
    beam((s*2.847,1.034,3.837),(s*2.859,1.034,4.441),
         .041,.151,IRON,.91,.009,(1.,0.,0.))
    foot2 = V((s*2.419,8.002,3.983))
    stay(foot2,(s*.036,-1.,12.019))
    beam((s*2.092,7.968,4.146),(s*2.430,8.002,3.977),
         .104,.112,IRON,.89,.012,(0.,1.,0.))
    beam((s*2.415,8.002,3.961),(s*2.196,8.002,4.412),
         .064,.137,IRON,.89,.011,(1.,0.,0.))
    for y,z,x in ((1.034,4.014,2.875),(1.034,4.318,2.875),
                  (8.002,4.136,2.337)):
        with Extra(3):
            bolt((s*x,y,z),(s,0.,0.),.023,.017,STEEL,.94)
    pipe((s*1.936,-1.,11.426),(s*.038,-1.,13.285),
         .0125,WIRE,.19,5)

boom_a = V((0.,-.936,7.637))
boom_b = V((0.,5.666,8.514))
boom_dir = (boom_b-boom_a).normalized()
boom_length = (boom_b-boom_a).length
turned(boom_a,boom_dir,
       [(0.,.119),(.177,.143),(.318,.126),
        (boom_length-.37,.091),(boom_length-.161,.101),
        (boom_length-.038,.092),(boom_length,.073)],
       BLACK,.26,8)
pipe((-.194,-.919,7.635),(.194,-.919,7.635),.065,STEEL,.32,7)
pipe((0.,-1.,12.775),boom_b,.020,WIRE,.23,5)
pipe((.064,-1.,11.983),boom_a.lerp(boom_b,.69),.014,WIRE,.23,5)

def tackle_block(center,scale=1.,detail=.29):
    c = V(center)
    s = scale
    pipe(c-V((.063*s,0.,0.)),c+V((.063*s,0.,0.)),
         .111*s,BEARING,detail,8)
    for side_sign in (-1.,1.):
        x = c.x+side_sign*.069*s
        beam((x,c.y,c.z-.116*s),(x,c.y,c.z+.116*s),
             .032*s,.188*s,IRON,detail)
        bolt((c.x+side_sign*.084*s,c.y,c.z),(side_sign,0.,0.),
             .030*s,.017*s,STEEL,detail)
    pipe(c+V((0.,0.,.078*s)),c+V((0.,0.,.185*s)),
         .032*s,STEEL,detail,5)

upper_block = V((0.,5.575,8.306))
lower_block = V((0.,5.553,6.343))
tackle_block(upper_block,1.05)
tackle_block(lower_block,.94,.37)
pipe((0.,5.577,8.390),(0.,5.586,8.535),.032,IRON,.29,6)
for sign in (-1.,1.):
    pipe(upper_block+V((0.,sign*.081,0.)),
         lower_block+V((0.,sign*.077,0.)),.015,ROPE,.31,5)

# Rusted forged hook hangs free above the covered seine.
pipe((0.,5.553,6.274),(0.,5.553,6.185),.033,RUDIRON,.44,6)
pathpipe([(0.,5.553,6.216),
          (0.,5.553,6.137),
          (.013,5.553,6.074),
          (.048,5.553,6.039),
          (.097,5.553,6.035),
          (.137,5.553,6.065),
          (.151,5.553,6.114),
          (.138,5.553,6.156)],
         [.025,.025,.026,.027,.025,.022,.017,.009],
         RUDIRON,.47,6,False,(0.,1.,0.))

# ---------------------------------------------------------------------------
# Hawse fittings and secondary fastenings
# ---------------------------------------------------------------------------

for s in (-1.,1.):
    for y in (-7.55,-6.49,-5.41,-4.37,-3.31,-2.28,-1.19,
              -.10,1.01,2.15,3.28,4.41,5.55,6.61,7.52,8.19):
        st = station(y)
        p = half_section(st)[-1]
        x,ty,h = gunwale(st)
        with Extra(5):
            beam((s*(p.x-.154),y,st[3]-.013),
                 (s*(x-.130),ty,h-.044),.084,.099,CAP,.44)
    for y in (-6.733,-3.143,.416,3.628,6.49,7.832):
        with Extra(3):
            bolt((s*(rail_x(y)+.152),y,deck_z(y)+.071),
                 (s,0.,0.),.024,.015,IRON)

    for y in (-6.787,5.404,7.146):
        st = station(y)
        x,ty,zt = gunwale(st)
        d = st[3]
        p = half_section(st)[-1]
        c = V((s*lerp(p.x-.013,x,.543),
               lerp(y,ty,.543),d+(zt-d)*.543))
        n = V((s,0.,0.))
        if y<0.:
            panel(c+n*.012,(0.,1.,0.),n,.338,.139,.056,IRON,.95,.042)
            panel(c+n*.044,(0.,1.,0.),n,.242,.067,.014,DARK,.96,.026)
        else:
            with Extra(2):
                panel(c+n*.012,(0.,1.,0.),n,.338,.139,.056,IRON,.95,.042)
                panel(c+n*.044,(0.,1.,0.),n,.242,.067,.014,DARK,.96,.026)

for idx in (1,3,5,7,9,11,13,15,17):
    if idx<len(stem_levels):
        z,front,back,w = stem_levels[idx]
        with Extra(2):
            bolt((0.,front-.026,z),(0.,-1.,0.),.023,.018,IRON)

for s in (-1.,1.):
    for y in (-7.73,7.445):
        with Extra(4):
            x = s*(rail_x(y)-.342)
            z = deck_z(y)
            box(x,y,z+.046,.269,.471,.104,IRON,.48,.034)
            for dy in (-.124,.124):
                turned((x,y+dy,z+.079),(0.,0.,1.),
                       [(0.,.069),(.153,.066),(.194,.087),(.229,.079)],
                       IRON,.49,7)
    for y in (-7.21,-5.92,-4.14,-2.63,-.51,1.36,3.26,4.66):
        with Extra(5):
            bolt((s*.186,y,1.238),(s,0.,0.),.024,.017,IRON)
    for y in (4.372,4.708,5.105,5.328):
        with Extra(3):
            z = 1.497+(y-4.372)*.45
            bolt((s*.182,y,z),(s,0.,0.),.026,.016,RUDIRON)

for i in (0,1,2):
    with Extra(5):
        a,b,t,n = wall_basis(i)
        p = (a+b)*.5+n*.109+V((0.,0.,6.436))
        q = p-t*.117-V((0.,0.,.443))
        pipe(p,q,.011,IRON,.34,5)
        beam(q-t*.196,q+t*.196,.019,.025,BLACK,.34,.0,n)

# ---------------------------------------------------------------------------
# Low, stiff canvas over the laid-up seine
#
# A single closed solid incorporates the compressed web, a returned hem,
# the pale folded corner and the entire top of the cover.
# Radial edges at the lashing tracks are shared by the cloth and the rope
# sampling procedure. The four pressure grooves are actual mesh features.
# ---------------------------------------------------------------------------

cover_rng = random.Random(61379)
platform_z = 4.231

def ease(t):
    t = clamp(t,0.,1.)
    return t*t*(3.-2.*t)

def polar_point(a,r,z):
    return V((r*cos(a),4.+r*sin(a),z))

def angular_delta(a,b):
    return (a-b+pi)%tau-pi

def angular_distance(a,b):
    return abs(angular_delta(a,b))

def bell(a,center,width):
    t = angular_distance(a,center)/width
    return math.exp(-t*t)

def gaussian(x,y,cx,cy,rx,ry):
    return math.exp(-((x-cx)/rx)**2-((y-cy)/ry)**2)

def corner_lift(a):
    d = angular_distance(a,corner_angle)
    return 1.-ease((d-.255)/.39)

def cover_radius(a):
    r = (1.891+.082*sin(3.*a+.49)+.083*cos(5.*a-.81)
         +.043*sin(7.*a+.17)+.036*cos(11.*a-.34))
    r -= .113*bell(a,2.83,.39)
    r -= .101*bell(a,-.31,.41)
    r += .058*bell(a,1.39,.52)
    return clamp(r,1.687,2.027)

# The irregular vertical gathers have different widths and lean.
drape_folds = [
    (-.538,.120,.078,-.132),
    (-.233,.145,.096,.116),
    (.128,.122,.064,-.055),
    (.402,.153,.103,.094),
    (.936,.118,.090,-.112),
    (1.213,.127,.067,.083),
    (1.917,.146,.089,-.089),
    (2.198,.128,.113,.073),
    (2.692,.119,.084,-.137),
    (3.013,.148,.072,.071),
    (3.349,.122,.109,-.058),
    (3.604,.107,.066,.101),
    (4.115,.164,.096,-.117),
    (4.511,.134,.074,.129),
    (4.864,.128,.107,-.074),
    (5.199,.144,.086,.078)
]

def skirt_fold(a,t):
    value = 0.
    dark = 0.
    peak = 0.
    for center,width,depth,lean in drape_folds:
        drift = lean*(1.-t)+.026*sin(3.17*t+center)
        d = angular_delta(a,center+drift)
        w = width*(1.-.32*t)
        bulge = math.exp(-(d/w)**2)
        groove = math.exp(-((d-w*.83)/(w*.41))**2)
        value += depth*(bulge-.87*groove)*(1.-.41*t)
        dark = max(dark,groove)
        peak = max(peak,bulge)
    return clamp(value,-.099,.119),dark,peak

def hem_z(a):
    fold,groove,peak = skirt_fold(a,0.)
    gap = (.132+.032*sin(3.*a+1.15)+.028*cos(5.*a-.71)
           +.024*sin(8.*a+.31)+.017*cos(13.*a-.61)
           -.33*fold+.017*groove)
    gap = clamp(gap,.053,.196)
    lift = corner_lift(a)
    return platform_z+gap+lift*(.495+.060*cos(
        angular_delta(a,corner_angle)*6.4))

def rain_saddle(x,y):
    return gaussian(x,y,.015,.104+.118*x,.754,.264)

def nearest_track(a):
    return min(angular_distance(a,b) for b in anchor_angles)

# Nonuniform sampling puts supporting vertices on both sides of the ropes.
# Independent sectors allow unequal skirt pleats and an offset front hump.
sector_fractions = [
    (0.,.029,.132,.266,.374,.514,.643,.756,.883,.968),
    (0.,.026,.109,.231,.362,.475,.562,.697,.851,.974),
    (0.,.031,.135,.245,.363,.498,.624,.773,.889,.972),
    (0.,.026,.116,.251,.388,.522,.664,.791,.898,.971)
]
cover_angles = []
anchor_columns = []
column_sector = []
column_fraction = []
for s in range(4):
    start = anchor_angles[s]
    end = anchor_angles[(s+1)%4]
    if s==3:
        end += tau
    anchor_columns.append(len(cover_angles))
    for k,f in enumerate(sector_fractions[s]):
        a = lerp(start,end,f)
        if k not in (0,1,9):
            a += cover_rng.uniform(-.013,.013)
        cover_angles.append(a)
        column_sector.append(s)
        column_fraction.append(f)

N = len(cover_angles)
column_wander = [cover_rng.uniform(-.038,.038) for j in range(N)]
column_sag = [cover_rng.uniform(-.031,.027) for j in range(N)]
column_weight = [cover_rng.uniform(.77,1.23) for j in range(N)]
for j in anchor_columns:
    for dj in (-1,0,1):
        column_wander[(j+dj)%N] = 0.
    column_sag[j] = 0.

# A broad, relatively flat bearing surface follows the weight of the web.
# The two humps and saddle are asymmetric in plan and height.
def underlying_heap(x,y,q,a):
    forward = gaussian(x,y,-.303,-.823,.933,.612)
    shoulder = gaussian(x,y,.791,-.696,.529,.636)
    aft = gaussian(x,y,.327,.931,.935,.579)
    left_aft = gaussian(x,y,-.941,.742,.482,.624)
    left = gaussian(x,y,-1.194,-.317,.494,.497)
    hollow = rain_saddle(x,y)

    z = (5.160+.315*forward+.151*shoulder+
         .184*aft+.119*left_aft+.079*left-.123*hollow)
    z += .052*gaussian(x,y,-.537,-1.045,.319,.306)
    z += .043*gaussian(x,y,.266,-.962,.272,.391)
    z += .048*gaussian(x,y,1.214,.254,.332,.296)
    z -= .058*gaussian(x,y,-.772,.312,.391,.287)
    z -= .047*gaussian(x,y,.653,.013,.349,.314)
    z += .021*sin(4.51*x+1.78*y+.32)
    z += .016*cos(5.14*y-2.31*x-.43)
    z += .013*sin(7.76*x-4.59*y+.94)
    z -= .127*ease((q-.715)/.285)
    z += .023*sin(5.*a+.81)*q*q
    return z

def track_shape(j,q):
    a = cover_angles[j]
    f = column_fraction[j]
    r = q*cover_radius(a)
    distance = nearest_track(a)*r
    groove = math.exp(-(distance/.032)**2)
    flanks = math.exp(-((distance-.078)/.048)**2)
    weight = ease(q/.17)
    # The centre is also compressed where the two hemp lines cross.
    depth = .031+.004*sin(3.73*r+1.4*a)
    depression = -depth*(groove*weight+1.-weight)
    bulge = .023*flanks*weight
    bay = sin(pi*f)**2
    slack = -.062*bay*(.29+.71*sin(pi*q)**2)*weight
    return depression+bulge+slack,groove,flanks,bay

def ridge_fan(a,r):
    # Wider tension folds are resolved in the shape of the cloth.
    # Their smaller branches continue in the procedural normal.
    height = 0.
    trough = 0.
    crest = 0.
    for k,aa in enumerate(anchor_angles):
        along = r*cos(a-aa)
        if along<.61:
            continue
        across = r*sin(a-aa)
        for p,spread in enumerate((-.61,-.285,.29,.63)):
            length = (.69,.52,.76,.58)[p]
            start = 1.83-.055*((k+p)%3)
            d = start-along
            if d<-.05 or d>length:
                continue
            f = clamp(d/length,0.,1.)
            strength = (1.-ease((f-.65)/.35))*ease((f+.08)/.20)
            line = d*spread+.027*sin(f*pi*(1.+.16*k))
            width = .040+.013*f
            z = across-line
            crease = math.exp(-(z/width)**2)*strength
            ridge = math.exp(-((z-.061)/.059)**2)*strength
            height += -.029*crease+.020*ridge
            trough = max(trough,crease)
            crest = max(crest,ridge)
    return clamp(height,-.043,.031),trough,crest

def shoulder_record(j):
    a = cover_angles[j]
    lift = corner_lift(a)
    fold,groove,peak = skirt_fold(a,1.)
    pr = nearest_track(a)
    tension = math.exp(-(pr/.052)**2)
    r = cover_radius(a)-.105+fold*.64-.040*tension-.175*lift
    r += .024*sin(7.*a+1.28)
    r = clamp(r,1.438,2.012)
    x,y = r*cos(a),r*sin(a)
    shape,compressed,ridges,bay = track_shape(j,1.)
    z = underlying_heap(x,y,1.,a)+shape
    z += .027*peak-.032*groove+.018*sin(8.*a+.7)
    z += lift*.053
    if j in anchor_columns:
        z = max(z,5.088+.021*sin(2.51*a))
    z = max(z,hem_z(a)+.108)
    light = clamp(.52+.23*peak-.39*groove-.32*compressed+
                  .24*ridges-.15*bay,.045,.96)
    return polar_point(a,r,z),light,.16*groove

shoulders = [shoulder_record(j) for j in range(N)]

def side_record(j,t):
    a = cover_angles[j]
    a1 = a+column_wander[j]*sin(pi*t)
    lift = corner_lift(a)
    fold,groove,peak = skirt_fold(a1,t)
    radial = V((cos(a1),sin(a1),0.))
    outer = cover_radius(a1)
    shoulder = shoulders[j][0]
    top_r = math.hypot(shoulder.x,shoulder.y-4.)
    bottom_r = outer+.006+fold-.320*lift
    r = lerp(bottom_r,top_r,t)
    r += .054*sin(pi*t)*column_weight[j]
    r += fold*.55*sin(pi*t)
    r += .019*sin(4.*a1+4.32*t)*sin(pi*t)
    r -= .046*math.exp(-(nearest_track(a1)/.071)**2)*sin(pi*t)
    r = min(2.127,r)
    z = lerp(hem_z(a),shoulder.z,t)
    z += column_sag[j]*sin(pi*t)
    z -= .045*groove*sin(pi*t)
    z += .025*peak*sin(pi*t)
    z += .018*sin(5.*a1+3.56*t)*sin(pi*t)
    z = max(z,hem_z(a)+.074*t)
    light = clamp(.36+.26*t+.2*peak-.39*groove-
                  .18*math.exp(-(nearest_track(a1)/.064)**2),
                  .038,.925)
    return polar_point(a1,r,z),light,.12*groove

def crown_record(j,q):
    a = cover_angles[j]
    a1 = a+column_wander[j]*q*(1.-q)*2.03
    edge = shoulders[j][0]
    edge_r = math.hypot(edge.x,edge.y-4.)
    r = edge_r*q
    x,y = r*cos(a1),r*sin(a1)
    shape,compressed,ridges,bay = track_shape(j,q)
    h,groove,peak = ridge_fan(a1,r)
    z = underlying_heap(x,y,q,a1)+shape+h
    z += column_sag[j]*q*(1.-q)*1.87
    z += .016*sin(a1*11.+q*5.7)*q*q
    if q>.82:
        weight = ease((q-.82)/.18)
        limit = edge.z+(.183+.055*sin(3.*a1+.31))*(1.-q)/.18
        z = lerp(z,limit,weight*.66)
    z = min(z,5.558)
    rain = rain_saddle(x,y)
    light = clamp(.819+.104*cos(a1*3.+q*1.83)
                  -.16*q*q-.49*rain-.41*compressed+
                  .26*ridges-.13*bay-.27*groove+.28*peak,
                  .036,.996)
    return V((x,4.+y,z)),light,clamp(rain+.18*groove,0.,1.)

cover_rows = []
cover_course = []
cover_run = []
cover_piece = []
cover_wear = []
cover_rain = []
cover_kinds = []

def append_cover_row(kind,records):
    row,cc,rr,pp,ww,qq = [],[],[],[],[],[]
    for j,(point,hd,light,rain) in enumerate(records):
        p = V(point)
        a = cover_angles[j]
        x,y = p.x,p.y-4.
        fall = max(0.,5.115-p.z)
        uu = x+.061*y+.022*sin(2.31*y+.84*x)
        vv = y-.061*x+.018*cos(2.16*x-.72*y)
        uu += fall*cos(a)*.71
        vv += fall*sin(a)*.71
        if kind in ('base','web'):
            uu += .092*sin(11.*a+7.1*p.z)
            vv += p.z*.79+.068*cos(7.*a-5.4*p.z)
        row.append(p)
        cc.append(hd)
        rr.append(uu)
        pp.append(vv)
        ww.append(light)
        qq.append(rain)
    cover_rows.append(row)
    cover_course.append(cc)
    cover_run.append(rr)
    cover_piece.append(pp)
    cover_wear.append(ww)
    cover_rain.append(qq)
    cover_kinds.append(kind)

# The compacted web bears on the table.
records = []
for j,a in enumerate(cover_angles):
    radius = min(1.893,cover_radius(a)*.951)
    records.append((polar_point(a,radius,platform_z-.014),-.15,.06,0.))
append_cover_row('base',records)

# Uneven net backing in the exposed corner.
records = []
for j,a in enumerate(cover_angles):
    lift = corner_lift(a)
    p,light,crease = side_record(j,0.)
    radius = math.hypot(p.x,p.y-4.)
    r = radius-.109+lift*.334+.029*sin(9.*a+.47)
    z = platform_z+.025+lift*(.134+.047*sin(a*8.7+.09))
    records.append((polar_point(a,r,z),-.092,.095,0.))
append_cover_row('web',records)

records = []
for j,a in enumerate(cover_angles):
    lift = corner_lift(a)
    p,light,crease = side_record(j,0.)
    radius = math.hypot(p.x,p.y-4.)
    r = radius-.119+lift*.207+.032*sin(12.*a-.27)
    z = hem_z(a)-.019-lift*(.117+.038*cos(9.*a))
    z = max(z,platform_z+.034+lift*.258)
    records.append((polar_point(a,r,z),-.053,.108,0.))
append_cover_row('web',records)

# The lifted corner doubles back around a broad pale return.
# The three contour rows form the physical thickness of the turned hem.
for kind,radial_offset,vertical_offset,hd,shade in [
    ('underside',-.065,.025,.035,.193),
    ('return',-.024,-.005,.004,.298),
    ('hem',.006,.011,.012,.494)
]:
    records = []
    for j,a in enumerate(cover_angles):
        p,light,crease = side_record(j,0.)
        radial = V((cos(a),sin(a),0.))
        lift = corner_lift(a)
        p += radial*radial_offset
        p.z += vertical_offset
        if kind=='underside':
            p -= radial*lift*.119
            p.z += lift*.048
        elif kind=='return':
            p += radial*lift*.066
            p.z += lift*.004
        elif kind=='hem':
            p += radial*lift*.081
            p.z += lift*.035
        records.append((p,hd,shade*(1.-.36*crease),0.))
    append_cover_row(kind,records)

# Skirt pleats stay vertical near the bottom and pull towards the ties.
for t in (.265,.659):
    records = []
    for j,a in enumerate(cover_angles):
        p,light,crease = side_record(j,t)
        lift = corner_lift(a)
        p.z = max(p.z,hem_z(a)+.068+lift*.017)
        hd = max(.065,p.z-hem_z(a)+.012)
        records.append((p,hd,light,crease))
    append_cover_row('skirt',records)

records = []
for j,a in enumerate(cover_angles):
    p,light,crease = shoulders[j]
    records.append((p,max(.116,p.z-hem_z(a)+.014),light,crease))
append_cover_row('shoulder',records)
shoulder_index = len(cover_rows)-1

# Narrower rings near the shoulders describe the abrupt break over the heap.
crown_q = (.923,.783,.608,.425,.242,.087)
for q in crown_q:
    records = []
    for j,a in enumerate(cover_angles):
        p,light,rain = crown_record(j,q)
        hd = cover_course[shoulder_index][j]+(1.-q)*cover_radius(a)*1.078
        records.append((p,hd,light,rain))
    append_cover_row('crown',records)

center_z = underlying_heap(0.,0.,0.,0.)-.031
center_point = V((0.,4.,center_z))
center_rain = rain_saddle(0.,0.)

# Every crown track has a 20 to 40 mm depression relative to its shoulders.
# The two supporting columns rise immediately alongside the lashing.
for k in range(shoulder_index,len(cover_rows)):
    for number,j in enumerate(anchor_columns):
        p = cover_rows[k][j]
        radius = math.hypot(p.x,p.y-4.)
        q = min(1.,radius/1.82)
        left = cover_rows[k][(j-1)%N]
        right = cover_rows[k][(j+1)%N]
        mean = (left.z+right.z)*.5
        depth = (.029+.004*sin(4.36*radius+number*1.91))
        depth *= .72+.28*ease(radius/.24)
        # Limit excessive differences across the folded shoulders.
        p.z = lerp(p.z,mean-depth,.83)
        p.z = min(p.z,mean-.020)
        p.z = max(p.z,mean-.0395)
        for dj in (-1,1):
            edge = cover_rows[k][(j+dj)%N]
            if radius>.19:
                edge.z = max(edge.z,p.z+.019)
        cover_wear[k][j] = min(cover_wear[k][j],.257)
        for dj in (-1,1):
            col = (j+dj)%N
            cover_wear[k][col] = max(cover_wear[k][col],.72)

# Smooth the longitudinal rope tracks so the hemp follows the compressed
# cloth continuously without bridging across isolated troughs.
for number,j in enumerate(anchor_columns):
    for iteration in range(2):
        heights = [cover_rows[k][j].z
                   for k in range(shoulder_index,len(cover_rows))]
        heights.append(center_point.z)
        for h in range(1,len(heights)-1):
            k = shoulder_index+h
            target = heights[h]*.72+(heights[h-1]+heights[h+1])*.14
            shift = clamp(target-heights[h],-.014,.014)
            cover_rows[k][j].z += shift
            for dj in (-1,1):
                cover_rows[k][(j+dj)%N].z += shift*.89

# Preserve the low silhouette while setting the finished peak.
peak_z = max(p.z for row in cover_rows[shoulder_index:] for p in row)
peak_adjustment = 5.548-peak_z
for k in range(shoulder_index,len(cover_rows)):
    for p in cover_rows[k]:
        p.z += peak_adjustment*ease((p.z-5.045)/.37)
center_point.z += peak_adjustment*ease((center_point.z-5.045)/.37)

def build_canvas():
    vv = [p for row in cover_rows for p in row]
    cc = [v for row in cover_course for v in row]
    rr = [v for row in cover_run for v in row]
    pp = [v for row in cover_piece for v in row]
    ww = [v for row in cover_wear for v in row]
    qq = [v for row in cover_rain for v in row]
    ff,mm,dd,ss,hard = [],[],[],[],[]

    for k in range(len(cover_rows)-1):
        for j in range(N):
            nxt = (j+1)%N
            a,b = k*N+j,k*N+nxt
            c,d = (k+1)*N+nxt,(k+1)*N+j
            # Fix the diagonal of the most warped shoulder quads.
            if k>=shoulder_index-1:
                ac = (vv[a]-vv[c]).length_squared
                bd = (vv[b]-vv[d]).length_squared
                if ac<=bd:
                    made = [(a,b,c),(a,c,d)]
                else:
                    made = [(a,b,d),(b,c,d)]
            else:
                made = [(a,b,c,d)]

            for face in made:
                ff.append(face)
                if k<3:
                    mm.append(NET)
                    dd.append(.39 if k else .20)
                elif k==3:
                    mm.append(LINING)
                    dd.append(.47)
                elif k==4 and (
                    corner_lift(cover_angles[j])+
                    corner_lift(cover_angles[nxt])>.83):
                    mm.append(LINING)
                    dd.append(.51)
                else:
                    mm.append(CANVAS)
                    dd.append(.52 if k>=5 else .43)
                ss.append(True)

            if k==2:
                hard.append((d,c))

    ff.append(tuple(reversed(range(N))))
    mm.append(NET)
    dd.append(.15)
    ss.append(False)
    for j in range(N):
        hard.append((j,(j+1)%N))

    center_index = len(vv)
    vv.append(center_point)
    cc.append(2.79)
    rr.append(0.)
    pp.append(.018)
    ww.append(.32)
    qq.append(center_rain)
    offset = (len(cover_rows)-1)*N
    for j in range(N):
        ff.append((offset+j,offset+(j+1)%N,center_index))
        mm.append(CANVAS)
        dd.append(.52)
        ss.append(True)

    put(vv,ff,mm,dd,ss,cc,hard,rr,ww,pp,qq)

cover_cost_before = cost_now()
build_canvas()
cover_triangle_count = cost_now()-cover_cost_before

# ---------------------------------------------------------------------------
# Bunched cork line and exposed dark web
# ---------------------------------------------------------------------------

def angular_sample(row,a):
    a0 = cover_angles[0]
    angle = (a-a0)%tau+a0
    for j in range(N):
        j2 = (j+1)%N
        upper = cover_angles[j2] if j2 else cover_angles[0]+tau
        if cover_angles[j]<=angle<=upper:
            f = (angle-cover_angles[j])/(upper-cover_angles[j])
            return row[j].lerp(row[j2],f)
    return row[0].copy()

def cork_float(center,axis,length,radius,mat,phase):
    center = V(center)
    u,v,w = basis(axis,(0.,0.,1.))
    n = 10
    vv = [center-w*(length*.5)]
    courses = [-1.]
    wears = [1.]
    latitudes = (-.714,0.,.714)
    for t in latitudes:
        r = radius*math.sqrt(1.-t*t)
        for j in range(n):
            a = phase+tau*j/n
            uneven = 1.+.027*sin(3.*a+phase*7.3+t*1.69)
            vv.append(center+w*(length*.5*t)+
                      u*(r*cos(a)*uneven)+
                      v*(r*.917*sin(a)*uneven))
            courses.append(t)
            wears.append(abs(t))
    last = len(vv)
    vv.append(center+w*(length*.5))
    courses.append(1.)
    wears.append(1.)
    ff = []
    for j in range(n):
        nxt = (j+1)%n
        ff.append((0,1+nxt,1+j))
    for k in range(len(latitudes)-1):
        start = 1+k*n
        for j in range(n):
            nxt = (j+1)%n
            ff.append((start+j,start+nxt,start+n+nxt,start+n+j))
    start = 1+(len(latitudes)-1)*n
    for j in range(n):
        ff.append((start+j,start+(j+1)%n,last))
    put(vv,ff,[mat]*len(ff),[.52]*len(ff),[True]*len(ff),
        courses=courses,wears=wears)

# The line doubles back on itself through nine unevenly buried corks.
# Each entry gives angular position, height on the web, exposure,
# tilt, length, diameter and the age of the surviving finish.
cork_records = [
    (-.304,.195,.014,-.24,.244,.182,CORK3),
    (-.177,.264,.041,.19,.259,.205,CORK2),
    (-.053,.116,.064,-.32,.245,.184,CORK),
    (.071,.179,.042,.31,.256,.192,CORK2),
    (.201,.246,.012,-.11,.247,.189,CORK3),
    (.294,.453,-.009,.48,.224,.175,CORK),
    (.157,.673,.017,-.41,.251,.194,CORK2),
    (.025,.759,.033,.27,.244,.198,CORK),
    (-.112,.632,.012,-.16,.252,.188,CORK2)
]

cork_centers = []
cork_axes = []
cork_rng = random.Random(9842)

for i,(offset,level,exposure,tilt,length,diameter,mat) in enumerate(cork_records):
    a = corner_angle+offset
    p1 = angular_sample(cover_rows[1],a)
    p2 = angular_sample(cover_rows[2],a)
    radial = V((cos(a),sin(a),0.))
    tangent = V((-sin(a),cos(a),0.))
    p = p1.lerp(p2,level)
    p += radial*(exposure+.022)
    p.z = max(platform_z+diameter*.39,p.z)
    if i in (1,4,7):
        p.z += .026
    if i in (2,5):
        p.z -= .019
    sense = 1. if i<5 else -1.
    direction = tangent*sense+V((0.,0.,tilt))
    direction += radial*cork_rng.uniform(-.32,.34)
    direction.normalize()
    cork_centers.append(p)
    cork_axes.append(direction)
    cork_float(p,direction,length,diameter*.5,mat,
               cork_rng.uniform(0.,.58))

# The cork line is continuous and buried at both ends.
cork_start = angular_sample(cover_rows[1],corner_angle-.369)
cork_end = angular_sample(cover_rows[2],corner_angle-.192)
cork_start -= V((cos(corner_angle-.369),sin(corner_angle-.369),0.))*.077
cork_end -= V((cos(corner_angle-.192),sin(corner_angle-.192),0.))*.091
cork_line = [cork_start]+cork_centers+[cork_end]
pathpipe(cork_line,.012,ROPE,.47,5,False,(0.,0.,1.))

# ---------------------------------------------------------------------------
# Twenty millimetre hemp lashings
# ---------------------------------------------------------------------------

def rope_section(path,radius=.010,n=6,detail=.49,mat=None):
    ps = []
    for point in path:
        p = V(point)
        if not ps or (p-ps[-1]).length>.0001:
            ps.append(p)
    if len(ps)<2:
        return
    rows,rr,cc = [],[],[]
    distance = 0.
    previous_u = None
    for i,p in enumerate(ps):
        if i:
            distance += (p-ps[i-1]).length
        if i==0:
            tangent = (ps[1]-p).normalized()
        elif i==len(ps)-1:
            tangent = (p-ps[i-1]).normalized()
        else:
            before = (p-ps[i-1]).normalized()
            after = (ps[i+1]-p).normalized()
            tangent = before+after
            if tangent.length<.00001:
                tangent = after
            tangent.normalize()
        if previous_u is None:
            u,v,w = basis(tangent,(0.,0.,1.))
        else:
            u = previous_u-tangent*previous_u.dot(tangent)
            if u.length<.00001:
                u,v,w = basis(tangent,(0.,0.,1.))
            else:
                u.normalize()
                v = tangent.cross(u).normalized()
        previous_u = u.copy()
        row = []
        for j in range(n):
            a = tau*j/n
            row.append(p+radius*(u*cos(a)+v*sin(a)))
        rows.append(row)
        rr.append([distance]*n)
        cc.append([j/n for j in range(n)])
    loft(rows,LASH if mat is None else mat,detail,True,courses=cc,runs=rr)

def rope_half(anchor_number,upper=False):
    j = anchor_columns[anchor_number]
    a = anchor_angles[anchor_number]
    radial = V((cos(a),sin(a),0.))
    up = V((0.,0.,1.))
    rail = V(guard_arc[anchor_indices[anchor_number]])

    # Every point is taken directly from the corresponding grooved edge.
    # The lower arc of the circular section embeds slightly in the canvas.
    contact = [center_point+up*(.0281 if upper else .0081)]
    for k in range(len(cover_rows)-1,shoulder_index-1,-1):
        p = cover_rows[k][j].copy()
        radius = math.hypot(p.x,p.y-4.)
        lift = .0199*math.exp(-(radius/.061)**2) if upper else 0.
        p.z += .0081+lift
        contact.append(p)

    # A short free span over open air leads directly to the rail.
    # No tangent shortcut is taken over the cloth.
    path = contact
    tangent = V((-sin(a),cos(a),0.))
    tangent *= 1. if anchor_number in (0,3) else -1.
    wrap = [
        (0.,.043,0.),
        (.035,.026,.003),
        (.043,-.012,.008),
        (.012,-.043,.013),
        (-.030,-.032,.018),
        (-.043,.010,.022),
        (-.018,.041,.028),
        (-.063,.042,.039),
        (-.095,.016,.018)
    ]
    for dr,dz,dt in wrap:
        path.append(rail+radial*dr+up*dz+tangent*dt)
    return path

for first,second,upper in ((0,2,False),(1,3,True)):
    half_a = rope_half(first,upper)
    half_b = rope_half(second,upper)
    path = list(reversed(half_a))+half_b[1:]
    rope_section(path,.010,6)

for k in range(4):
    a = anchor_angles[k]
    rail = V(guard_arc[anchor_indices[k]])
    radial = V((cos(a),sin(a),0.))
    tangent = V((-sin(a),cos(a),0.))
    tangent *= 1. if k in (0,3) else -1.
    up = V((0.,0.,1.))
    with Extra(1):
        rope_section([
            rail-radial*.095+up*.016+tangent*.018,
            rail-radial*.080+up*.002-tangent*.008,
            rail-radial*.059-up*.027-tangent*.015,
            rail-radial*.052-up*.106-tangent*.007,
            rail-radial*.046-up*(.154+.021*k)+tangent*.01
        ],.010,5)

# ---------------------------------------------------------------------------
# The hoist fall is belayed on the aft rail, clear of the turned corner.
# Its first span leaves the underside of the sheave, beside the hook.
# It then descends outside the entire footprint of the canvas.
# ---------------------------------------------------------------------------

hoist_j = 11
hoist_a = -.92+4.98*hoist_j/22.
hoist_rail = V(guard_arc[hoist_j])
outboard = V((cos(hoist_a),sin(hoist_a),0.))
along_rail = V((-sin(hoist_a),cos(hoist_a),0.))
up = V((0.,0.,1.))

hoist_path = [
    lower_block+V((-.049,.056,-.051)),
    V((-.054,5.730,6.211)),
    V((-.048,5.956,5.996)),
    V((-.039,6.144,5.687)),
    V((-.021,6.265,5.371)),
    hoist_rail-outboard*.017+up*.045,
    hoist_rail+outboard*.031+up*.033+along_rail*.004,
    hoist_rail+outboard*.046-up*.009+along_rail*.010,
    hoist_rail+outboard*.015-up*.043+along_rail*.016,
    hoist_rail-outboard*.032-up*.033+along_rail*.022,
    hoist_rail-outboard*.044+up*.012+along_rail*.029,
    hoist_rail-outboard*.018+up*.043+along_rail*.036,
    hoist_rail+outboard*.024+up*.039+along_rail*.044,
    hoist_rail+outboard*.053+up*.002+along_rail*.051,
    hoist_rail+outboard*.068-up*.094+along_rail*.052,
    hoist_rail+outboard*.063-up*.197+along_rail*.045
]
rope_section(hoist_path,.012,5,.47)

# Secondary fastenings retain their original distribution.
for s in (-1.,1.):
    for k in range(19):
        y = -7.81+k*.837+rng.uniform(-.106,.106)
        if y>7.849:
            continue
        with Extra(6):
            bolt((s*(rail_x(y)+.150),y,deck_z(y)+.068),
                 (s,0.,0.),.018,.013,IRON)

# ---------------------------------------------------------------------------
# Assemble the single stationary object and its baking attributes
# ---------------------------------------------------------------------------

used = cost_now()
if used>LIMIT:
    raise RuntimeError('Base geometry exceeds triangle limit: %d' % used)

for priority,order,group in sorted(extras,key=lambda entry:(entry[0],entry[1])):
    cost = sum(part[-1] for part in group)
    if used+cost<=LIMIT:
        parts.extend(group)
        used += cost

vertices = []
faces = []
face_materials = []
face_details = []
face_smooth = []
course_values = []
run_values = []
wear_values = []
piece_values = []
section_values = []
sharp_edges = set()

for vv,ff,mm,dd,ss,cc,hard,rr,ww,pp,qq,cost in parts:
    offset = len(vertices)
    vertices.extend(tuple(p) for p in vv)
    faces.extend(tuple(offset+j for j in f) for f in ff)
    face_materials.extend(mm)
    face_details.extend(dd)
    face_smooth.extend(ss)
    course_values.extend(cc)
    run_values.extend(rr)
    wear_values.extend(ww)
    piece_values.extend(pp)
    section_values.extend(qq)
    for a,b in hard:
        sharp_edges.add(tuple(sorted((a+offset,b+offset))))

mesh = bpy.data.meshes.new('LaidUpSeiner')
mesh.from_pydata(vertices,[],faces)
mesh.update(calc_edges=True)

for m in materials:
    mesh.materials.append(m)

mesh.polygons.foreach_set('material_index',face_materials)
mesh.polygons.foreach_set('use_smooth',face_smooth)

for name,domain,values in [
    ('detail','FACE',face_details),
    ('course','POINT',course_values),
    ('run','POINT',run_values),
    ('wear','POINT',wear_values),
    ('piece','POINT',piece_values),
    ('section','POINT',section_values)
]:
    attr = mesh.attributes.new(name=name,type='FLOAT',domain=domain)
    attr.data.foreach_set('value',values)

for edge in mesh.edges:
    if tuple(sorted(edge.vertices)) in sharp_edges:
        edge.use_edge_sharp = True

mesh.update()
mesh.calc_loop_triangles()
if len(mesh.loop_triangles)>LIMIT:
    raise RuntimeError('Unexpected triangulation budget overflow')

obj = bpy.data.objects.new('LaidUpSeiner',mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.,0.,0.)
obj.rotation_euler = (0.,0.,0.)
obj.scale = (1.,1.,1.)
obj['triangle_count'] = len(mesh.loop_triangles)
obj['cover_triangle_count'] = cover_triangle_count
obj['texture_resolution'] = 4096
obj['boat_length_m'] = 19.0
obj['ground_datum_m'] = .635
obj['bow_direction'] = '-Y'

# From where she is looked at: low corner, high corner, how closely
EYES = [((-9.1, -12.2, 1.3), (-3.5, 12.2, 3.4), 1), ((-3.1, -17.2, 1.3), (3.1, -11.6, 3.4), 1), ((3.5, -12.2, 1.3), (9.1, 12.2, 3.4), 1), ((-3.1, 11.6, 1.3), (3.1, 17.2, 3.4), 1), ((-6.1, -14.2, 14), (6.1, 14.2, 18), 0.5)]
