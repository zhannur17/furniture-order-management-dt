"""Resource inputs require explicit counts and a traceable inventory reference.

The supplied research tables do not establish this factory's station capacities.
Unknown data stays unknown; no production defaults or capacity multiplication.
"""
from copy import deepcopy
from datetime import datetime,timezone
import json,os
from pathlib import Path
from threading import RLock
from pydantic import BaseModel,ConfigDict,Field,model_validator
from .reference_profile import reference_profile,is_reference_profile,PROFILE_ID

ACTIVE_STATIONS=('cutting','assembly','puttying','sanding','painting','packing')
_LOCK=RLock()

class StationResources(BaseModel):
    model_config=ConfigDict(extra='forbid')
    machines:int=Field(ge=1,le=20,strict=True)
    workers:int=Field(ge=1,le=20,strict=True)

class FactoryResourcesInput(BaseModel):
    model_config=ConfigDict(extra='ignore')
    stations:dict[str,StationResources]
    drying_racks:int=Field(ge=1,le=20,strict=True)
    units_per_rack:int=Field(ge=1,le=200,strict=True)
    confirmed_by_manager:bool=Field(default=False,strict=True)
    evidence_note:str=Field(min_length=8,max_length=2000)
    revision:int|None=Field(default=None,ge=0,strict=True)

    @model_validator(mode='after')
    def station_set(self):
        if set(self.stations)!=set(ACTIVE_STATIONS):raise ValueError('Supply capacity for all six active workstations.')
        if not self.evidence_note.strip() or len(self.evidence_note.strip())<8:raise ValueError('A source is required: inventory/measurement, workshop and date.')
        return self

class ResourceRevisionConflict(Exception):pass
class CapacityDataMissing(ValueError):pass

def resource_path():
    value=os.getenv('SYLVA_FACTORY_RESOURCES_FILE')
    return Path(value) if value else Path(__file__).resolve().parents[2]/'factory-resources.json'

def is_documented(value):
    if is_reference_profile(value):return True
    try:
        parsed=FactoryResourcesInput.model_validate(value)
        return parsed.confirmed_by_manager and len(parsed.evidence_note.strip())>=8
    except (ValueError,TypeError):return False

def missing_fields(value):
    if not is_documented(value):
        return ['Machines and workers for each production workstation',
                'Number of drying zones and capacity for the selected furniture',
                'Source of these counts: workshop, inventory/measurement and date']
    return []

def default_resources():
    return {'revision':0,'stations':{s:{'machines':None,'workers':None} for s in ACTIVE_STATIONS},
            'drying_racks':None,'units_per_rack':None,'drying_capacity':None,'evidence_note':'',
            'confirmed_by_manager':False,'requires_validation':True,'status':'missing_verified_capacity',
            'source':'not_available_in_supplied_datasets','missing_data':missing_fields({}),
            'accuracy_verified':False,'capacity_unit':'Simultaneously accommodated items of a specified size',
            'shift':'Eight hours per shift is a user constraint; the workshop calendar requires confirmation'}

def describe_resources(value,*,revision=0,source=None):
    result=deepcopy(value);documented=is_documented(result)
    result.update(revision=revision,requires_validation=not documented,accuracy_verified=False,
                  status='documented_inputs' if documented else 'missing_verified_capacity',
                  source=source or ('manager_documented_inventory' if documented else 'unverified_inputs'),missing_data=missing_fields(result))
    a,b=result.get('drying_racks'),result.get('units_per_rack')
    result['drying_capacity']=a*b if documented else None
    result['capacity_unit']='Simultaneously accommodated items of a specified size; counts are supplied from the stated source and are not physically verified by the application.'
    return result

def normalize_resources(value):
    if isinstance(value,dict) and value.get("profile_id")==PROFILE_ID:
        result=reference_profile();result["revision"]=value.get("revision",0);return result
    if not is_documented(value):
        unknown=default_resources();unknown['revision']=value.get('revision',0) if isinstance(value,dict) else 0
        return unknown
    parsed=FactoryResourcesInput.model_validate(value)
    return describe_resources(parsed.model_dump(exclude={'revision'}),revision=parsed.revision or 0,source=value.get('source'))

def load_resources():
    with _LOCK:
        path=resource_path()
        if not path.exists():return default_resources()
        saved=json.loads(path.read_text(encoding='utf8'))
        result=normalize_resources(saved)
        if not is_documented(saved) and saved.get('profile_id')!=PROFILE_ID:result['unverified_legacy_configuration_discarded']=True
        if saved.get('updated_at'):result['updated_at']=saved['updated_at']
        return result

def save_resources(payload):
    parsed=FactoryResourcesInput.model_validate(payload)
    if not parsed.confirmed_by_manager:raise ValueError('Confirm that the counts come from the stated inventory/measurement.')
    with _LOCK:
        old=load_resources()
        if parsed.revision is not None and parsed.revision!=old['revision']:raise ResourceRevisionConflict('Settings have changed. Reload them first.')
        result=describe_resources(parsed.model_dump(exclude={'revision'}),revision=old['revision']+1)
        result['updated_at']=datetime.now(timezone.utc).isoformat()
        path=resource_path();path.parent.mkdir(parents=True,exist_ok=True)
        temp=path.with_suffix(path.suffix+'.tmp');temp.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');os.replace(temp,path)
        return result

def capacities(config):
    if not is_documented(config):raise CapacityDataMissing("The source data do not establish this workshop's capacity. Machine and drying-place counts cannot be assumed.")
    machines={s:(v['workers'] if v.get('kind')=='manual_worker_pool' else v['machines']) for s,v in config['stations'].items()};workers={s:v['workers'] for s,v in config['stations'].items()}
    if is_reference_profile(config):workers['drying']=config['drying_workers']
    machines['drying']=config['drying_racks']*config['units_per_rack']
    return machines,workers


def activate_reference():
    """Select the fixed, immutable published scenario without a manager attestation."""
    with _LOCK:
        old=load_resources()
        marker={'profile_id':PROFILE_ID,'revision':old.get('revision',0)+1,
                'updated_at':datetime.now(timezone.utc).isoformat(),
                'activation_basis':'Explicit research configuration; not manager-confirmed inventory'}
        path=resource_path();path.parent.mkdir(parents=True,exist_ok=True)
        temp=path.with_suffix(path.suffix+'.tmp')
        temp.write_text(json.dumps(marker,ensure_ascii=False,indent=2),encoding='utf8');os.replace(temp,path)
        return load_resources()
