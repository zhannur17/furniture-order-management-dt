"""Catalog and explicitly configured product engineering parameters.

Limits/defaults are prototype choices, not learned factory measurements.
"""
def number(key,label,default,low,high,unit=None,visible_when=None):
    result={'key':key,'label':label,'type':'integer','default':default,'min':low,'max':high}
    if unit:result['unit']=unit
    if visible_when:result['visible_when']=visible_when
    return result

def choice(key,label,default,options):
    return {'key':key,'label':label,'type':'select','default':default,'options':[{'value':v,'label':s} for v,s in options]}

def flag(key,label,default=False):
    return {'key':key,'label':label,'type':'boolean','default':default}

_BOARDS=('laminated_chipboard','mdf','solid_wood')
_FINISHES=('raw','painted','veneer','laminated')
_HARDWARE=('soft_close_hinges','led_light')

def product(title,limits,params,labels=None,materials=_BOARDS,finishes=_FINISHES,options=()):
    return {'title':title,'dimension_limits_mm':dict(zip(('width','height','depth'),limits)),
            'dimension_labels':labels or {'width':'Width','height':'Height','depth':'Depth'},
            'parameters_schema':params,'materials':materials,'finishes':finishes,'options':options}

PRODUCTS={
 'wardrobe':product('Wardrobe',((300,3000),(300,2800),(200,1000)),[
     number('door_count','Doors',2,1,6),number('shelf_count','Shelves',4,0,24),number('drawer_count','Drawers',0,0,12),
     number('hanging_sections','Hanging sections',1,0,4),choice('door_system','Door system','hinged',[('hinged','Hinged'),('sliding','Sliding')])],options=(*_HARDWARE,'mirror_door')),
 'kitchen':product('Kitchen',((800,12000),(600,3000),(300,1000)),[
     choice('layout','Layout','straight',[('straight','Straight'),('corner','Corner'),('u_shape','U-shaped')]),
     number('base_units','Base units',4,1,16),number('wall_units','Wall units',3,0,16),number('tall_units','Tall units',0,0,6),
     number('drawer_count','Drawers',4,0,32),choice('countertop','Countertop','laminated',[('laminated','Laminated'),('solid_wood','Solid wood')]),
     number('return_length_mm','Return length',1800,600,6000,'mm',{'layout':['corner','u_shape']})],
     labels={'width':'Main run length','height':'Overall kitchen height','depth':'Base unit depth'},options=_HARDWARE),
 'kitchen_cabinet':product('Individual kitchen cabinet',((300,1200),(300,2400),(300,700)),[
     choice('mounting','Cabinet type','base',[('base','Base'),('wall','Wall'),('tall','Tall')]),number('door_count','Doors',1,0,4),number('shelf_count','Shelves',2,0,10),number('drawer_count','Drawers',0,0,8)],materials=('laminated_chipboard','mdf'),finishes=('painted','laminated'),options=_HARDWARE),
 'credenza':product('Credenza',((600,3000),(500,1000),(350,700)),[
     number('door_count','Doors',2,0,6),number('drawer_count','Drawers',2,0,12),number('shelf_count','Shelves',2,0,10)],finishes=('raw','painted','veneer'),options=_HARDWARE),
 'bookcase':product('Bookcase / shelving',((300,2000),(300,2800),(200,600)),[
     number('shelf_count','Shelves',5,1,24),number('section_count','Vertical sections',1,1,6),flag('back_panel','Back panel',True)],options=('led_light',)),
 'dining_table':product('Dining table',((800,3000),(650,1100),(500,1400)),[
     number('seats','Seats',4,2,12),choice('top_shape','Top shape','rectangular',[('rectangular','Rectangular'),('round','Round'),('oval','Oval')]),flag('extendable','Extendable design')]),
 'chair':product('Wooden chair',((350,900),(650,1300),(350,900)),[
     flag('armrests','Armrests'),choice('back_style','Backrest','slatted',[('slatted','Slatted'),('solid','Solid')])],materials=('solid_wood','mdf'),finishes=('raw','painted','veneer')),
 'desk':product('Desk',((700,2400),(650,1100),(400,1000)),[
     number('drawer_count','Drawers',2,0,8),number('pedestal_count','Pedestals',1,0,2),flag('cable_management','Cable openings')],options=('led_light',)),
 'bed':product('Wooden bed',((800,2200),(300,1800),(1600,2400)),[
     choice('bed_base','Bed base','slats',[('slats','Slats'),('solid','Solid')]),number('drawer_count','Drawers',0,0,4),flag('headboard','Headboard',True)],
     labels={'width':'Sleeping width','height':'Headboard / frame height','depth':'Sleeping length'}),
 'chest_of_drawers':product('Chest of drawers',((400,2000),(500,1500),(300,800)),[
     number('drawer_count','Drawers',4,2,12),number('column_count','Drawer columns',1,1,3),flag('soft_close','Soft-close drawers',True)],options=('led_light',)),
}

def normalize_parameters(product_type,provided):
    specs=PRODUCTS[product_type]['parameters_schema'];known={s['key'] for s in specs}
    if set(provided)-known:raise ValueError('Parameters do not apply to the selected product: '+', '.join(sorted(set(provided)-known)))
    values={s['key']:provided.get(s['key'],s['default']) for s in specs}
    for s in specs:
        value=values[s['key']]
        if s['type']=='integer' and (type(value) is not int or not s['min']<=value<=s['max']):
            raise ValueError(f"{s['label']}: enter an integer from {s['min']} to {s['max']}")
        if s['type']=='boolean' and type(value) is not bool:raise ValueError(s['label']+': a yes/no value is required')
        if s['type']=='select' and value not in [o['value'] for o in s['options']]:raise ValueError(s['label']+': invalid option')
    # Irrelevant conditional values do not enter the normalized order.
    return {s['key']:values[s['key']] for s in specs if not s.get('visible_when') or all(values.get(k) in allowed for k,allowed in s['visible_when'].items())}

def get_catalog():
    return {'products':[{'product_type':name,**spec} for name,spec in PRODUCTS.items()]}
