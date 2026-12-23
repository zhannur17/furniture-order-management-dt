"""Loopback-only local preview: original API + SQLite + trained ML inspector."""
import os
import sys
import json
import sqlite3
import uuid
from pathlib import Path
from datetime import datetime
from contextlib import asynccontextmanager
from typing import Annotated, Literal

ROOT = Path(__file__).resolve().parent
os.environ.setdefault('DATABASE_URL', 'sqlite:///' + (ROOT/'local-orders.sqlite3').as_posix())
sys.path.insert(0, str(ROOT/'backend'))
sys.path.insert(0, str(ROOT/'ml'))
import joblib
from fastapi import FastAPI, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict
from app.main import app as order_api
from app.factory_resources import load_resources, capacities as resource_capacities, is_documented
from app.reference_profile import is_reference_profile
from forecast import predict

@asynccontextmanager
async def lifespan(app):
    with sqlite3.connect(ROOT/'local-ml.sqlite3') as db:
        db.execute('CREATE TABLE IF NOT EXISTS forecasts (id TEXT PRIMARY KEY, created_at TEXT, request TEXT, result TEXT)')
    async with order_api.router.lifespan_context(order_api):
        yield

app = FastAPI(title='Sylva Twin · Local ML preview', lifespan=lifespan, docs_url=None, redoc_url=None)

@app.middleware('http')
async def no_stale_local_preview(request,call_next):
    response=await call_next(request)
    response.headers['Cache-Control']='no-store'
    return response

class MLItem(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: str = Field(min_length=1, max_length=60)
    source_item: str = Field(min_length=1,max_length=60)
    units: int = Field(ge=1,le=20,strict=True)
    quantity_source_units: float = Field(gt=0,allow_inf_nan=False)
    finish: Literal['painted'] = 'painted'

class MLRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    as_of: datetime
    scenario: Literal['before','after'] = 'before'
    order_repetitions: int = Field(default=1,ge=1,le=5000,strict=True)
    coating_min_drying_hours: dict[str,Annotated[float,Field(gt=0,le=720,allow_inf_nan=False)]]
    station_capacities: dict[str,Annotated[int,Field(ge=1,le=4000,strict=True)]] = {}
    items: list[MLItem] = Field(min_length=1,max_length=10)

@app.get('/ml/api/info')
def info():
    model=joblib.load(ROOT/'ml/models/order_leadtime_rf.joblib')
    config=load_resources();machines,workers=resource_capacities(config) if is_documented(config) else ({},{})
    return {'metrics':json.loads((ROOT/'ml/models/metrics.json').read_text(encoding='utf8')),
            'supported_items':model['supported_items'],'quantity_source_range':model['quantity_source_range'],
            'resource_configuration':config,'default_station_capacities':{s:(count if s=='drying' else min(count,workers[s])) for s,count in machines.items()},
            'storage':'local SQLite','mode':'Local experimental preview; not a validated delivery promise'}

@app.post('/ml/api/predict')
def forecast(payload: MLRequest):
    if sum(i.units for i in payload.items)*payload.order_repetitions>5000:
        raise HTTPException(422,'The local preview supports at most 5000 physical items across all orders.')
    try:
        request=payload.model_dump(mode='json')
        config=load_resources()
        if not is_documented(config):
            raise HTTPException(409,'A calendar forecast is unavailable without documented workshop capacity. The duration model is loaded; machine and drying-place counts are not invented.')
        if is_reference_profile(config):
            raise HTTPException(409,'Use the main application for the batch-tunnel profile. This archived inspector uses a different experimental scheduler; fitted models and evaluation metrics remain available for inspection.')
        machines,workers=resource_capacities(config)
        defaults={s:(count if s=='drying' else min(count,workers[s])) for s,count in machines.items()}
        request['station_capacities']={**defaults,**request['station_capacities']}
        result=predict(request)
    except (ValueError,KeyError,TypeError,OverflowError) as exc:
        raise HTTPException(422,str(exc)) from exc
    record={'id':'ML-'+uuid.uuid4().hex[:8].upper(),'created_at':datetime.now().astimezone().isoformat(),'request':request,'result':result}
    with sqlite3.connect(ROOT/'local-ml.sqlite3') as db:
        db.execute('INSERT INTO forecasts VALUES (?,?,?,?)',(record['id'],record['created_at'],json.dumps(request),json.dumps(result)))
    return record

@app.get('/ml/api/orders')
def forecasts():
    with sqlite3.connect(ROOT/'local-ml.sqlite3') as db:
        rows=db.execute("SELECT id,created_at,json_extract(result,'$.forecast_completion') FROM forecasts ORDER BY created_at DESC LIMIT 50").fetchall()
    return [{'id':r[0],'created_at':r[1],'forecast_completion':r[2]} for r in rows]

@app.get('/ml/api/orders/{record_id}')
def forecast_record(record_id: str):
    with sqlite3.connect(ROOT/'local-ml.sqlite3') as db:
        row=db.execute('SELECT id,created_at,request,result FROM forecasts WHERE id=?',(record_id,)).fetchone()
    if not row: raise HTTPException(404,'Forecast record not found')
    return {'id':row[0],'created_at':row[1],'request':json.loads(row[2]),'result':json.loads(row[3])}

@app.get('/docs',include_in_schema=False)
def docs_redirect():
    return RedirectResponse('/api/docs')

app.mount('/api',order_api)
app.mount('/ml',StaticFiles(directory=ROOT/'ml-ui',html=True),name='ml-ui')
if (ROOT/'defense'/'index.html').is_file():
    app.mount('/defense', StaticFiles(directory=ROOT/'defense',html=True), name='study-results')
app.mount('/',StaticFiles(directory=ROOT/'frontend',html=True),name='frontend')

if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8010)
