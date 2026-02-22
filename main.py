importio
importjson
importlogging
importmath
importtime
importuuid
fromconcurrent.futuresimportThreadPoolExecutor
fromdatetimeimportdate
fromfunctoolsimportlru_cache
frompathlibimportPath

logger=logging.getLogger("terrainrisk")
logger.setLevel(logging.INFO)
ifnotlogger.handlers:
    _h=logging.StreamHandler()
_h.setFormatter(logging.Formatter("%(levelname)s [%(name)s] %(message)s"))
_h.terminator="\n"
logger.addHandler(_h)

def_timed_log(t0:float,msg:str,*args,**kwargs)->None:
    
elapsed_ms=(time.perf_counter()-t0)*1000
logger.info("[+%.0fms] "+msg,elapsed_ms,*args,**kwargs)
forhinlogger.handlers:
        h.flush()

importee
importhttpx
importnumpyasnp
fromfastapiimportFastAPI,HTTPException,Query
fromfastapi.middleware.corsimportCORSMiddleware
fromfastapi.staticfilesimportStaticFiles
fromreportlab.lib.pagesizesimportletter
fromreportlab.lib.stylesimportgetSampleStyleSheet,ParagraphStyle
fromreportlab.lib.unitsimportinch
fromreportlab.platypusimportImageasRLImage,Paragraph,SimpleDocTemplate,Spacer

frompydanticimportBaseModel

GOOGLE_MAPS_STATIC_KEY="AIzaSyDGxiI1nIPZIUZju4VbWbLkaYcBE2O0IRQ"

COUNTY_RISK_PATH=Path(__file__).resolve().parent/"data"/"county_risk_scores.json"
COUNTY_PROJECTION_PATH=Path(__file__).resolve().parent/"data"/"county_projection.json"
COUNTY_PROJECTION_FALLBACK=Path(__file__).resolve().parent.parent.parent.parent/"insurance_pure_premium"/"output"/"county_projection.json"
_county_risk:dict|None=None
_county_projection:dict|None=None

EE_AUTH_MSG=(
"Earth Engine not authenticated. Run: "
"earthengine --project internbit authenticate "
"(from Scripts folder or add it to PATH)."
)

_ee_ready=False

definit_ee()->None:
    
try:
        ee.Initialize(project="internbit")
exceptExceptionase:
        raiseRuntimeError(EE_AUTH_MSG)frome

defensure_ee()->None:
    
global_ee_ready
if_ee_ready:
        return
init_ee()
_ee_ready=True

app=FastAPI(title="TerrainRisk API")

@app.on_event("startup")
defstartup()->None:
    
global_ee_ready
try:
        init_ee()
_ee_ready=True
exceptException:
        pass

app.add_middleware(
CORSMiddleware,
allow_origins=["http://localhost:5173"],
allow_credentials=True,
allow_methods=["*"],
allow_headers=["*"],
)

STATIC_DIR=Path(__file__).resolve().parent/"static"
REPORTS_DIR=STATIC_DIR/"reports"
REPORTS_DIR.mkdir(parents=True,exist_ok=True)
app.mount("/static",StaticFiles(directory=str(STATIC_DIR)),name="static")

importthreading
fromearthquakeimportrouterasearthquake_router
fromearthquakeimport_warm_earthquake_cache,compute_eq_point

app.include_router(earthquake_router)

def_load_county_risk()->dict:
    
global_county_risk,_county_projection
if_county_riskisnotNone:
        return_county_risk
forpathin[
COUNTY_RISK_PATH,
Path(__file__).resolve().parent.parent.parent.parent/"insurance_pure_premium"/"output"/"county_risk_scores.json",
]:
        ifpath.exists()andpath.stat().st_size>0:
            try:
                _county_risk=json.loads(path.read_text(encoding="utf-8"))
break
exceptException:
                pass
if_county_riskisNone:
        _county_risk={}
forproj_pathin(COUNTY_PROJECTION_PATH,COUNTY_PROJECTION_FALLBACK):
        ifproj_path.exists()andproj_path.stat().st_size>0:
            try:
                _county_projection=json.loads(proj_path.read_text(encoding="utf-8"))
break
exceptException:
                pass
return_county_risk

def_lat_lon_to_county_fips(lat:float,lon:float)->str|None:
    
try:
        r=httpx.get(
"https://geocoding.geo.census.gov/geocoder/geographies/coordinates",
params={"x":lon,"y":lat,"benchmark":"Public_AR_Current","vintage":"Current_Current","layers":"8","format":"json"},
timeout=5.0,
)
r.raise_for_status()
data=r.json()
geos=data.get("result",{}).get("geographies",{})

forlayer_name,featuresingeos.items():
            iffeaturesandisinstance(features,list):
                first=features[0]
state=first.get("STATE")
county=first.get("COUNTY")
ifstateisnotNoneandcountyisnotNone:
                    returnstr(state).zfill(2)+str(county).zfill(3)
exceptException:
        pass
returnNone

def_county_scores_for_fips(fips:str)->dict|None:
    
_load_county_risk()
fips=str(fips).zfill(5)
rec=(_county_riskor{}).get(fips)
ifrecisNone:
        returnNone
if_county_projectionandfipsin_county_projection:
        proj=_county_projection[fips]
w=proj.get("features",{}).get("winter")
ifwisnotNone:
            rec={**rec,"winter_risk_score":round(float(w),2)}
returnrec

@app.on_event("startup")
def_startup_earthquake_preload()->None:
    
threading.Thread(target=_warm_earthquake_cache,daemon=True).start()

@app.on_event("startup")
def_startup_county_risk_preload()->None:
    
threading.Thread(target=_load_county_risk,daemon=True).start()

@app.on_event("startup")
def_startup_alphaearth_preload()->None:
    
threading.Thread(target=_warm_alphaearth_cache,daemon=True).start()

classGeocodeRequest(BaseModel):
    address:str

classGeocodeResponse(BaseModel):
    lat:float
lon:float
formatted:str

classScoreRequest(BaseModel):
    lat:float
lon:float
formatted:str|None=None

classFactorItem(BaseModel):
    label:str
impact:str

def_tier_from_overall(overall:float)->str:
    ifoverall>=66:
        return"High"
ifoverall>=33:
        return"Medium"
return"Low"

def_top_drivers(hazards:dict,*,min_score:int=25,k:int=3,exclude:tuple=("sustainability","fire","flood"))->list[tuple[str,int]]:
    
items=[
(name.replace("_"," ").title(),int(val))
forname,valin(hazardsor{}).items()
ifisinstance(val,(int,float))andname.lower()notinexcludeandnot(name.lower()=="winter"and(valisNoneorval==0))
]
items.sort(key=lambdax:-x[1])
items=[(n,v)forn,vinitemsifv>=min_score][:k]
returnitems

def_mitigation_for(hazard_name:str)->list[str]:
    h=hazard_name.lower()
if"earthquake"inh:
        return[
"Anchor water heater; secure tall furniture; brace chimneys. Consider seismic retrofit and earthquake endorsement.",
]
if"flood"inhor"nfhl"inhor"storm flood"inh:
        return["Improve drainage/sump pump; elevate utilities; backflow valves; review flood coverage.",]
if"fire"inhor"wildfire"inh:
        return["Create defensible space; clean gutters; screen vents; fire-resistant roofing.",]
if"wind"inhor"hail"inh:
        return["Impact-resistant shingles/windows; roof tie-downs; trim trees.",]
if"tornado"inh:
        return["Identify safe room/basement; consider storm shelter; reinforce roof-to-wall connections.",]
if"winter"inh:
        return["Insulate pipes; prevent ice dams; roof load safety; verify freeze coverage.",]
return[]

def_build_risk_narrative(
hazards:dict,
overall:int,
tier:str,
eq:dict,
use_county:bool,
)->str:
    
drivers=_top_drivers(hazards,min_score=25,k=3)
parts=[]
parts.append(f"Overall risk is {overall}/100 ({tier}).")
ifdrivers:
        parts.append("Top drivers: "+", ".join(f"{n} ({v}/100)"forn,vindrivers)+".")
else:
        parts.append("No single hazard dominates; scores are broadly low to moderate.")

eq_score=hazards.get("earthquake")ifisinstance(hazards.get("earthquake"),(int,float))elseNone
ifeq_scoreisnotNoneandeq_score>=50andeq:
        sf=eq.get("S_fault")
ss=eq.get("S_seis")
ifsfisnotNoneorssisnotNone:
            sf_txt=f"S_fault={float(sf):.2f}"ifsfisnotNoneelse"S_fault=N/A"
ss_txt=f"S_seis={float(ss):.2f}"ifssisnotNoneelse"S_seis=N/A"
parts.append(f"Earthquake is driven by fault proximity ({sf_txt}) and local seismicity ({ss_txt}).")

mitigations=[]
forname,valindrivers[:2]:
        ifval>=50:
            mitigations.extend(_mitigation_for(name))
ifmitigations:
        parts.append("Mitigation: "+" ".join(mitigations[:2]))

parts.append("Overall is the mean of all hazard scores (county perils + earthquake).")

ifuse_county:
        parts.append("Data: county perils from NOAA Storm Events and FEMA NRI (and Winter model when available); earthquake from USGS faults and historical events.")
else:
        parts.append("Data: fire and flood from AlphaEarth satellite similarity; earthquake from USGS.")
return" ".join(parts)

classExplainResponse(BaseModel):
    top_factors:list[FactorItem]
notes:str
per_hazard:dict[str,str]|None=None
narrative:str|None=None

classLayerRef(BaseModel):
    id:str
type:str="geojson"
url:str

classScoreResponse(BaseModel):
    overall:int
hazards:dict[str,int]
sustainability:int
tier:str
explain:ExplainResponse
layers:list[LayerRef]

classReportRequest(BaseModel):
    lat:float
lon:float
formatted:str|None=None
scoreResponse:dict

classReportResponse(BaseModel):
    pdf_url:str

def_clamp01(x:float)->float:
    returnmax(0.0,min(1.0,x))

@lru_cache(maxsize=2048)
def_get_alphaearth_embedding_impl(rounded_lat:float,rounded_lon:float,year:int)->list[float]|None:
    
pt=ee.Geometry.Point([rounded_lon,rounded_lat])
col=ee.ImageCollection("GOOGLE/SATELLITE_EMBEDDING/V1/ANNUAL")
img=col.filterDate(f"{year}-01-01",f"{year+1}-01-01").filterBounds(pt).mosaic()
sample=img.sample(region=pt,scale=10,numPixels=1).first()
ifsampleisNone:
        returnNone
props=sample.toDictionary().getInfo()
ifnotprops:
        returnNone
try:
        vec=[float(props[f"A{str(i).zfill(2)}"])foriinrange(64)]
except(KeyError,TypeError):
        returnNone
returnvec

defget_alphaearth_embedding(lat:float,lon:float,year:int=2024)->list[float]|None:
    
return_get_alphaearth_embedding_impl(round(lat,4),round(lon,4),year)

FIRE_HIGH=[(36.7,-119.5),(34.0,-118.2)]
FIRE_LOW=[(47.6,-122.3),(51.5,-0.1)]
FLOOD_HIGH=[(29.95,-90.07),(52.1,5.2)]
FLOOD_LOW=[(39.74,-104.99),(35.2,-111.6)]
PROTOTYPE_GROUPS:dict[str,list[tuple[float,float]]]={
"fire_high":FIRE_HIGH,
"fire_low":FIRE_LOW,
"flood_high":FLOOD_HIGH,
"flood_low":FLOOD_LOW,
}

def_cosine_similarity(a:list[float],b:list[float])->float:
    va,vb=np.array(a,dtype=float),np.array(b,dtype=float)
n=np.linalg.norm(va)*np.linalg.norm(vb)
ifn==0:
        return0.0
returnfloat(np.dot(va,vb)/n)

def_avg_similarity_to_embeddings(query:list[float],embeddings:list[list[float]])->float|None:
    
sims=[]
forembinembeddings:
        sims.append(_cosine_similarity(query,emb))
returnsum(sims)/len(sims)ifsimselseNone

@lru_cache(maxsize=8)
def_prototype_embeddings_for_year(year:int)->dict[str,list[list[float]]]:
    
out:dict[str,list[list[float]]]={}
forname,coordsinPROTOTYPE_GROUPS.items():
        group_embs:list[list[float]]=[]
forlat,lonincoords:
            emb=get_alphaearth_embedding(lat,lon,year)
ifembisNone:
                return{}
group_embs.append(emb)
out[name]=group_embs
returnout

def_warm_alphaearth_cache(year:int=2024)->None:
    
try:
        ensure_ee()
_prototype_embeddings_for_year(year)
exceptException:
        pass

def_compute_scores_alphaearth(lat:float,lon:float,year:int=2024)->tuple[int,int,int,str,list[tuple[str,str]],str]|None:
    
query=get_alphaearth_embedding(lat,lon,year)
ifqueryisNone:
        returnNone
prototypes=_prototype_embeddings_for_year(year)
ifnotprototypes:
        returnNone
sim_fire_high=_avg_similarity_to_embeddings(query,prototypes["fire_high"])
sim_fire_low=_avg_similarity_to_embeddings(query,prototypes["fire_low"])
sim_flood_high=_avg_similarity_to_embeddings(query,prototypes["flood_high"])
sim_flood_low=_avg_similarity_to_embeddings(query,prototypes["flood_low"])
ifsim_fire_highisNoneorsim_fire_lowisNoneorsim_flood_highisNoneorsim_flood_lowisNone:
        returnNone
fire01=_clamp01(0.5+0.5*(sim_fire_high-sim_fire_low))
flood01=_clamp01(0.5+0.5*(sim_flood_high-sim_flood_low))
fire=round(100*fire01)
flood=round(100*flood01)
overall=round((fire+flood)/2)
sustainability=round(max(0,min(100,100-overall*0.7+8)))
ifoverall<33:
        tier="Low"
elifoverall<66:
        tier="Medium"
else:
        tier="High"

iffire01>=flood01andfire01>0.5:
        impact=f"+{round((fire01-0.5)*100)}% fire risk from prototype similarity"
top_factors=[("AlphaEarth similarity to fire-prone prototypes",impact)]
elifflood01>fire01andflood01>0.5:
        impact=f"+{round((flood01-0.5)*100)}% flood risk from prototype similarity"
top_factors=[("AlphaEarth similarity to flood-prone prototypes",impact)]
else:
        top_factors=[("AlphaEarth prototype similarity","Moderate similarity to hazard prototypes")]
notes=f"Scores are derived from AlphaEarth Foundations Satellite Embedding similarity (64D embeddings) for year {year}."
returnfire,flood,sustainability,tier,top_factors,notes

@lru_cache(maxsize=4096)
def_score_alphaearth_cached(rounded_lat:float,rounded_lon:float,year:int)->tuple[int,int,int,str,list[tuple[str,str]],str]|None:
    return_compute_scores_alphaearth(rounded_lat,rounded_lon,year)

@app.get("/v1/alphaearth/embedding")
defalphaearth_embedding(
lat:float=Query(...),
lon:float=Query(...),
year:int=Query(2024),
):
    
try:
        ensure_ee()
emb=get_alphaearth_embedding(lat,lon,year)
exceptRuntimeError:
        raiseHTTPException(status_code=500,detail=EE_AUTH_MSG)
exceptExceptionase:
        if"credentials"instr(e).lower()or"authenticate"instr(e).lower()or"not initialized"instr(e).lower():
            raiseHTTPException(status_code=500,detail=EE_AUTH_MSG)frome
raiseHTTPException(status_code=502,detail="AlphaEarth embedding unavailable for this location/year.")frome
ifembisNone:
        raiseHTTPException(status_code=502,detail="AlphaEarth embedding unavailable for this location/year.")
return{"year":year,"lat":lat,"lon":lon,"embedding":emb}

@app.get("/v1/county_risk_scores")
defget_county_risk_scores():
    
_load_county_risk()
return_county_riskor{}

@app.get("/v1/county_projection")
defget_county_projection():
    
_load_county_risk()
return_county_projectionor{}

@app.post("/v1/geocode",response_model=GeocodeResponse)
asyncdefgeocode(req:GeocodeRequest):
    asyncwithhttpx.AsyncClient()asclient:
        r=awaitclient.get(
"https://nominatim.openstreetmap.org/search",
params={"q":req.address,"format":"json","limit":1},
headers={"User-Agent":"TerrainRisk/1.0"},
timeout=10.0,
)
r.raise_for_status()
data=r.json()
ifnotdata:
        raiseValueError("No results for address")
item=data[0]
returnGeocodeResponse(
lat=float(item["lat"]),
lon=float(item["lon"]),
formatted=item.get("display_name",req.address),
)

COUNTY_PERIL_KEYS=[
"hail_risk_score",
"wind_risk_score",
"tornado_risk_score",
"flood_risk_score",
"wildfire_risk_score",
"nfhl_flood_risk_score",
"winter_risk_score",
]
HAZARD_LABELS={
"hail_risk_score":"hail",
"wind_risk_score":"wind",
"tornado_risk_score":"tornado",
"flood_risk_score":"storm_flood",
"wildfire_risk_score":"wildfire",
"nfhl_flood_risk_score":"nfhl_flood",
"winter_risk_score":"winter",
}

@app.post("/v1/score",response_model=ScoreResponse)
defscore(req:ScoreRequest,year:int=Query(2024,description="AlphaEarth year")):
    t0=time.perf_counter()
_timed_log(t0,"score request: lat=%.5f lon=%.5f year=%s",req.lat,req.lon,year)

eq,fips=None,None
withThreadPoolExecutor(max_workers=2)asex:
        fut_eq=ex.submit(compute_eq_point,req.lat,req.lon,allow_slow_fallback=False)
fut_fips=ex.submit(_lat_lon_to_county_fips,req.lat,req.lon)
try:
            eq=fut_eq.result()
_timed_log(t0,"compute_eq_point done: earthquake_score=%s",eq["earthquake_score"])
exceptExceptionase:
            logger.exception("compute_eq_point failed: %s",e)
raise
fips=fut_fips.result()
_timed_log(t0,"fips lookup done: fips=%s",fips)

county=_county_scores_for_fips(fips)iffipselseNone
_timed_log(t0,"county=%s","yes"ifcountyelse"no")

earthquake=eq["earthquake_score"]

ifcounty:

        hazards={}
forcolinCOUNTY_PERIL_KEYS:
            label=HAZARD_LABELS.get(col,col.replace("_risk_score",""))
val=county.get(col)
ifvalisnotNoneandisinstance(val,(int,float)):
                hazards[label]=min(100,max(0,round(float(val))))
elifcolincounty:
                hazards[label]=0
hazards["earthquake"]=earthquake

hazards["fire"]=hazards.get("wildfire",0)
flood_val=hazards.get("nfhl_flood")
storm_flood_val=hazards.get("storm_flood")
ifflood_valisnotNoneandstorm_flood_valisnotNone:
            delta=abs(flood_val-storm_flood_val)
ifdelta>20:

                larger=max(flood_val,storm_flood_val)
smaller=min(flood_val,storm_flood_val)
hazards["flood"]=round(0.85*larger+0.15*smaller)
else:
                hazards["flood"]=round((flood_val+storm_flood_val)/2)
else:
            hazards["flood"]=flood_valifflood_valisnotNoneelse(storm_flood_valor0)

vals=[vforvinhazards.values()ifisinstance(v,(int,float))]
overall=round(sum(vals)/len(vals))ifvalselse0
overall=min(100,max(0,overall))
sustainability=round(max(0,min(100,100-overall*0.7+8)))
tier="Low"ifoverall<33else"Medium"ifoverall<66else"High"

notes_parts=[f"County FIPS {fips} ({county.get('county_name','')}, {county.get('state','')}). "]
notes_parts.append("Scores from county risk map (NOAA, NRI, winter model). Earthquake from fault/seismicity.")
per_hazard={
"earthquake":(
f"Earthquake score {earthquake}/100 from fault proximity (S_fault={eq['S_fault']:.2f}) and "
f"local seismicity (S_seis={eq['S_seis']:.2f})."
),
}
forcolinCOUNTY_PERIL_KEYS:
            label=HAZARD_LABELS.get(col,col.replace("_risk_score",""))
v=hazards.get(label)
ifvisnotNone:
                per_hazard[label]=f"{label.replace('_',' ').title()} score {v}/100 from county risk map."
per_hazard["fire"]=per_hazard.get("wildfire","Fire (wildfire) from county risk map.")

nfhl=hazards.get("nfhl_flood")
storm_f=hazards.get("storm_flood")
ifnfhlisnotNoneandstorm_fisnotNone:
            delta=abs(nfhl-storm_f)
ifdelta>20:
                larger=max(nfhl,storm_f)
smaller=min(nfhl,storm_f)
per_hazard["flood"]=(
f"Flood {hazards['flood']}/100: NFHL flood {int(nfhl)}/100, Storm flood {int(storm_f)}/100. "
f"Delta > 20 → 85% weight to higher ({int(larger)}/100), 15% to lower ({int(smaller)}/100)."
)
else:
                per_hazard["flood"]=(
f"Flood {hazards['flood']}/100 is the average of NFHL flood ({int(nfhl)}/100) and Storm flood ({int(storm_f)}/100) from county risk map."
)
else:
            per_hazard["flood"]=per_hazard.get("nfhl_flood")orper_hazard.get("storm_flood")or"Flood from county risk map."

MARGINAL_THRESHOLD=20
top_factors=[]
forlabel,valinsorted(hazards.items(),key=lambdax:(-x[1]ifisinstance(x[1],(int,float))else0)):
            ifisinstance(val,(int,float))andval>=MARGINAL_THRESHOLD:
                top_factors.append((f"{label.replace('_',' ').title()}",f"{int(val)}/100"))
iflen(top_factors)>=10:
                break
ifnottop_factors:
            top_factors=[("County risk map","Scores applied from county-level data")]

narrative=_build_risk_narrative(hazards,overall,tier,eq,use_county=True)
_timed_log(t0,"score response (county): overall=%s tier=%s → done",overall,tier)
returnScoreResponse(
overall=overall,
hazards=hazards,
sustainability=sustainability,
tier=tier,
explain=ExplainResponse(
top_factors=[FactorItem(label=l,impact=i)forl,iintop_factors],
notes=" ".join(notes_parts),
per_hazard=per_hazard,
narrative=narrative,
),
layers=[],
)

_timed_log(t0,"score fallback: using AlphaEarth")
try:
        ensure_ee()
_timed_log(t0,"ensure_ee done, calling _score_alphaearth_cached")
result=_score_alphaearth_cached(round(req.lat,4),round(req.lon,4),year)
_timed_log(t0,"_score_alphaearth_cached done: result=%s","ok"ifresultelse"None")
exceptRuntimeErrorase:
        logger.exception("AlphaEarth RuntimeError: %s",e)
raiseHTTPException(status_code=500,detail=EE_AUTH_MSG)
exceptExceptionase:
        logger.exception("AlphaEarth error: %s",e)
if"credentials"instr(e).lower()or"authenticate"instr(e).lower()or"not initialized"instr(e).lower():
            raiseHTTPException(status_code=500,detail=EE_AUTH_MSG)frome
raiseHTTPException(status_code=502,detail="AlphaEarth embedding unavailable for this location/year.")frome
ifresultisNone:
        raiseHTTPException(status_code=502,detail="AlphaEarth embedding unavailable for this location/year.")
fire,flood,_sustainability,_tier,top_factors,notes=result
overall=round((fire+flood+earthquake)/3)
sustainability=round(max(0,min(100,100-overall*0.7+8)))
tier="Low"ifoverall<33else"Medium"ifoverall<66else"High"
fire_delta=fire-50
flood_delta=flood-50
fire_reason=(
f"Fire score {fire}/100 from AlphaEarth similarity (delta from neutral: {fire_delta:+d})."
)
flood_reason=(
f"Flood score {flood}/100 from AlphaEarth similarity (delta from neutral: {flood_delta:+d})."
)
eq_reason=(
f"Earthquake score {earthquake}/100 from fault proximity (S_fault={eq['S_fault']:.2f}) and "
f"local seismicity (S_seis={eq['S_seis']:.2f})."
)
fallback_hazards={"fire":fire,"flood":flood,"earthquake":earthquake}
narrative=_build_risk_narrative(fallback_hazards,overall,tier,eq,use_county=False)
_timed_log(t0,"score response (fallback): overall=%s tier=%s → done",overall,tier)
returnScoreResponse(
overall=overall,
hazards=fallback_hazards,
sustainability=sustainability,
tier=tier,
explain=ExplainResponse(
top_factors=[FactorItem(label=l,impact=i)forl,iintop_factors],
notes=notes,
per_hazard={"fire":fire_reason,"flood":flood_reason,"earthquake":eq_reason},
narrative=narrative,
),
layers=[],
)

def_circle_geojson(lat:float,lon:float,radius_km:float)->dict:

    points=[]
foriinrange(32):
        a=(i/32)*2*math.pi

dlat=(radius_km/111)*math.cos(a)
dlon=(radius_km/(111*max(0.01,math.cos(math.radians(lat)))))*math.sin(a)
points.append([lon+dlon,lat+dlat])
points.append(points[0])
return{
"type":"Feature",
"properties":{},
"geometry":{"type":"Polygon","coordinates":[points]},
}

@app.get("/v1/layers/{layer_id}")
asyncdefget_layer(
layer_id:str,
lat:float=Query(...),
lon:float=Query(...),
score:float=Query(50,alias="score"),
):
    iflayer_idnotin("fire_zone","flood_zone"):
        raiseValueError("layer_id must be fire_zone or flood_zone")

base_km=1.5
scale_km=(score/100)*12
radius_km=base_km+scale_km
feat=_circle_geojson(lat,lon,radius_km)
return{
"type":"FeatureCollection",
"features":[feat],
}

def_static_satellite_url(lat:float,lon:float,*,zoom:int=20,size:int=600,scale:int=2)->str:
    return(
"https://maps.googleapis.com/maps/api/staticmap"
f"?center={lat},{lon}&zoom={zoom}&size={size}x{size}&scale={scale}"
"&maptype=satellite"
f"&key={GOOGLE_MAPS_STATIC_KEY}"
)

asyncdef_fetch_static_map_image(lat:float,lon:float,width_inch:float=4.5,height_inch:float=4.5)->RLImage|None:
    
url=_static_satellite_url(lat,lon,zoom=20,size=600,scale=2)
try:
        asyncwithhttpx.AsyncClient(timeout=15.0)asclient:
            r=awaitclient.get(url)
r.raise_for_status()
buf=io.BytesIO(r.content)
returnRLImage(buf,width=width_inch*inch,height=height_inch*inch)
exceptException:
        returnNone

@app.post("/v1/report",response_model=ReportResponse)
asyncdefreport(req:ReportRequest):
    s=req.scoreResponse
overall=s.get("overall",0)
tier=s.get("tier","—")
hazards=s.get("hazards",{})
sustainability=s.get("sustainability",0)
explain=s.get("explain",{})
top_factors=explain.get("top_factors",[])
notes=explain.get("notes","")

filename=f"report_{uuid.uuid4().hex[:12]}.pdf"
filepath=REPORTS_DIR/filename

doc=SimpleDocTemplate(str(filepath),pagesize=letter,rightMargin=inch,leftMargin=inch,topMargin=inch,bottomMargin=inch)
styles=getSampleStyleSheet()
title_style=ParagraphStyle("Title",parent=styles["Heading1"],fontSize=16,spaceAfter=12)
body=[
Paragraph("TerrainRisk Assessment Report",title_style),
Spacer(1,0.2*inch),
Paragraph(f"<b>Overall score:</b> {overall}/100",styles["Normal"]),
Paragraph(f"<b>Tier:</b> {tier}",styles["Normal"]),
Paragraph(f"<b>Fire hazard:</b> {hazards.get('fire',0)}/100",styles["Normal"]),
Paragraph(f"<b>Flood hazard:</b> {hazards.get('flood',0)}/100",styles["Normal"]),
Paragraph(f"<b>Earthquake hazard:</b> {hazards.get('earthquake',0)}/100",styles["Normal"]),
Paragraph(f"<b>Sustainability:</b> {sustainability}/100",styles["Normal"]),
Spacer(1,0.25*inch),
Paragraph("<b>Top factors</b>",styles["Heading2"]),
]
forfintop_factors:
        label=f.get("label","")
impact=f.get("impact","")
body.append(Paragraph(f"• {label}: {impact}",styles["Normal"]))
body.append(Spacer(1,0.2*inch))
body.append(Paragraph(f"<i>{notes}</i>",styles["Normal"]))
narrative=explain.get("narrative","")
ifnarrative:
        body.append(Spacer(1,0.25*inch))
body.append(Paragraph("<b>Why this score</b>",styles["Heading2"]))
body.append(Paragraph(narrative,styles["Normal"]))

body.append(Spacer(1,0.25*inch))
body.append(Paragraph("<b>Satellite view</b>",styles["Heading2"]))
sat_img=await_fetch_static_map_image(req.lat,req.lon)
ifsat_img:
        body.append(sat_img)
body.append(Paragraph(
f"<i>Imagery ©{date.today().year} (copyright year; capture date not provided by API).</i>",
styles["Normal"],
))
else:
        body.append(Paragraph("(Satellite image unavailable for this location.)",styles["Normal"]))
doc.build(body)

pdf_url=f"/static/reports/{filename}"
returnReportResponse(pdf_url=pdf_url)
