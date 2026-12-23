"""Traceable research configuration, distinct from an observed factory inventory.

Published measurements/equipment facts are kept separate from configuration
choices. A profile never pretends the manager confirmed a physical workshop.
"""
from copy import deepcopy
from functools import lru_cache
import hashlib
import json
from pathlib import Path

PROFILE_ID='wooden-chair-reference-v1'
DATA=Path(__file__).resolve().parents[2]/'data/reference'

# The *_ru field names are retained for API compatibility; their values are English.

@lru_cache(maxsize=1)
def _canonical():
    evidence=json.loads((DATA/'zenodo-capacity-evidence.json').read_text(encoding='utf8'))
    equipment=evidence['equipment']
    crew={'cutting':2,'assembly':2,'puttying':2,'sanding':2,'painting':2,'packing':1}
    groups={stage:[{'id':d['id'],'name':d['source_label'],
                   'duration_factor':d['relative_duration_factor_derived'],
                   'source_mean_minutes':d['mean_minutes'],'source_cell':d['source_row']}
                  for d in equipment[stage]['devices']] for stage in ('cutting','assembly','painting')}
    profile={
      'profile_id':PROFILE_ID,'basis_kind':'published_reference_composite',
      'label_ru':'Wooden-chair research workshop',
      'status':'reference_profile','source':'composite_published_reference',
      'not_actual_factory':True,'confirmed_by_manager':False,'requires_validation':False,
      'accuracy_verified':False,'evidence_note':"Composite reference: Zenodo 18778397; PIDS/FPRDI p.50; UNIDO ID/108/Rev.2 p.213. These are separate sources, not one factory's inventory.",
      'stations':{stage:{'machines':len(groups[stage]) if stage in groups else None,
                         'workers':count,'kind':'heterogeneous_machines' if stage in groups else 'manual_worker_pool'}
                  for stage,count in crew.items()},
      'machine_groups':groups,
      'drying_racks':1,'units_per_rack':50,'drying_capacity':50,
      'drying_mode':'batch_tunnel','drying_cycle_minutes':25,'drying_workers':1,
      'packing_min_hours':24,'coating_family':'cellulose_lacquer',
      'post_cure_temperature_c':20,'holding_capacity':None,
      'capacity_unit':'50 dining chairs in a shared tunnel load; these are not 50 independent dryers',
      'shift':'Mon-Fri 09:00-17:00 Asia/Almaty is the selected eight-hour calendar; coating hold continues 24/7',
      'queue_scope':'Separate reference-workshop queue: only confirmed orders with this profile_id',
      'materials_basis':'The estimate starts when materials are available; stock and supply lead times were not measured for this profile',
      'sources':[
        {'title':'Zenodo: machines, worker positions and measurements','url':'https://zenodo.org/records/18778397','license':'CC BY 4.0','locator':'Simulation_Input_Data A3:A5; Figure_Data row27; embedded Figure4'},
        {'title':'PIDS/FPRDI: drying tunnel','url':'https://pidswebs.pids.gov.ph/CDN/PUBLICATIONS/pidsrp0207.pdf','license':'All rights reserved; only factual parameters and attribution included','locator':'Printed p.50 / PDF p.67'},
        {'title':'UNIDO: package-dry hold','url':'https://downloads.unido.org/ot/48/20/4820340/15001-20000_17525.pdf','license':'Quotation/reprint with acknowledgment permitted','locator':'Printed p.213 / PDF p.211'}],
      'assumptions_ru':[
        'One tunnel is the selected research configuration; the number installed at the Zenodo factory is unknown.',
        'Fifty chairs is the lower end of the published 50-55 range; the 25-minute cycle is a mean, not a guarantee.',
        "The eight-hour Mon-Fri calendar follows the user's constraint; holidays and leave are not added without a workshop calendar. The source's conflicting eight-/ten-hour shifts remain unresolved.",
        'Stage worker positions are treated as separate pools; individual employee assignments are not published.',
        'Different machines remain separate resources. An available machine is selected in profile order; relative speeds normalise source means and do not represent measured dispatching.',
        'An external holding area at 20°C is required after the tunnel. Its capacity is unmeasured: the estimate is conditional on the reported space requirement, not an assumed number of racks.',
        'Materials are assumed ready at the start. Actual supply, setups, breakdowns and additional tunnel-loading times were not measured and are not assigned arbitrary durations.'],
      'limitations_ru':[
        'Combining sources does not create observations of one factory or new training labels.',
        'The profile covers wooden chairs with the selected cellulose-lacquer technology; capacity for wardrobes, kitchens and sofas is not established.',
        'Chair dimensions and tunnel temperature are not published by FPRDI; capacity for a specific design requires verification.',
        "UNIDO's 24-hour value is a package-dry guide at 20°C for the stated lacquer family, not a universal chemical-curing time for all paints.",
        'RF was fitted to published measurements from another factory; construction factors and transferred durations remain experimental. Final-date accuracy is not established.'],
      'missing_data':[]}
    profile['profile_digest']=hashlib.sha256(json.dumps(profile,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    return profile

def reference_profile():
    return deepcopy(_canonical())

def is_reference_profile(value):
    if not isinstance(value,dict) or value.get('profile_id')!=PROFILE_ID:return False
    expected=_canonical()
    return all(value.get(key)==expected[key] for key in expected)

def profile_scope_issues(items):
    return ['The 50-chair tunnel profile applies only to unfinished wooden chairs or chairs with cellulose lacquer; this furniture/finish requires a separately documented technology.'] if any(
        i.get('product_type')!='chair' or i.get('material')!='solid_wood' or i.get('finish') not in ('painted','raw') for i in items) else []
