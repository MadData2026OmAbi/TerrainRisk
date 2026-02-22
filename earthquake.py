importjson
importmath
importthreading
fromdatetimeimportdatetime,timezone,timedelta
frompathlibimportPath
fromtypingimportAny

importhttpx
fromhttpximportHTTPStatusError
importnumpyasnp
fromfastapiimportAPIRouter,Query
frompyprojimportGeod
fromshapely.geometryimportPoint,shape
fromshapely.opsimportnearest_points

router=APIRouter(prefix="/api",tags=["earthquake"])

_faults_fc:dict[str,Any]|None=None
_events_cache:dict[tuple,Any]={}

_point_grid_cache:dict[tuple[int,int],dict[str,float]]={}
_point_grid_ready=False

USGS_FAULTS_ARCGIS=(
"https://earthquake.usgs.gov/arcgis/rest/services/haz/Qfaults/MapServer/21/query"
)
USGS_COMCAT_URL="https://earthquake.usgs.gov/fdsnws/event/1/query"

FAULTS_CACHE_DIR=Path(__file__).resolve().parent/"data"
FAULTS_CACHE_FILE=FAULTS_CACHE_DIR/"faults_cache.json"
LOCAL_FAULTS_FILE=FAULTS_CACHE_DIR/"faults.geojson"
FAULTS_CACHE_MAX_AGE_DAYS=30

CRS_ALBERS="EPSG:5070"
CRS_WGS84="EPSG:4326"
geod=Geod(ellps="WGS84")

_faults_lock=threading.Lock()

def_clip01(x:float)->float:
    returnmax(0.0,min(1.0,x))

def_fetch_faults()->dict[str,Any]:
    global_faults_fc
if_faults_fcisnotNone:
        return_faults_fc

with_faults_lock:
        if_faults_fcisnotNone:
            return_faults_fc

ifLOCAL_FAULTS_FILE.exists():
            try:
                withopen(LOCAL_FAULTS_FILE,encoding="utf-8")asf:
                    local_fc=json.load(f)
iflocal_fc.get("type")=="FeatureCollection"andisinstance(local_fc.get("features"),list):
                    _faults_fc=local_fc
return_faults_fc
exceptException:
                pass

ifFAULTS_CACHE_FILE.exists():
            try:
                mtime=FAULTS_CACHE_FILE.stat().st_mtime
age_days=(datetime.now(timezone.utc).timestamp()-mtime)/86400
ifage_days<=FAULTS_CACHE_MAX_AGE_DAYS:
                    withopen(FAULTS_CACHE_FILE,encoding="utf-8")asf:
                        _faults_fc=json.load(f)
if_faults_fc.get("type")=="FeatureCollection"and"features"in_faults_fc:
                        return_faults_fc
exceptException:
                pass

all_features:list[dict[str,Any]]=[]
try:
            withhttpx.Client(timeout=90)asclient:
                offset=0
limit=2000
whileTrue:
                    url=(
f"{USGS_FAULTS_ARCGIS}?where=1%3D1&outFields=*&outSR=4326"
f"&f=geojson&returnGeometry=true"
f"&resultRecordCount={limit}&resultOffset={offset}"
)
r=client.get(url)
r.raise_for_status()
raw=r.json()
features=raw.get("features",[])
forfinfeatures:
                        geom=f.get("geometry")
ifnotgeomornotisinstance(geom.get("coordinates"),list):
                            continue
ifgeom.get("type")in("LineString","MultiLineString"):
                            all_features.append(f)
ifnotfeaturesornotraw.get("properties",{}).get("exceededTransferLimit"):
                        break
offset+=limit
_faults_fc={"type":"FeatureCollection","features":all_features}
try:
                FAULTS_CACHE_DIR.mkdir(parents=True,exist_ok=True)
withopen(FAULTS_CACHE_FILE,"w",encoding="utf-8")asf:
                    json.dump(_faults_fc,f)
exceptException:
                pass
exceptException:
            _faults_fc={"type":"FeatureCollection","features":[]}
return_faults_fc

@router.get("/faults")
defget_faults()->dict[str,Any]:
    
return_fetch_faults()

def_clamp_bbox(min_lon:float,min_lat:float,max_lon:float,max_lat:float)->tuple[float,float,float,float]:
    
min_lon=max(-180.0,min_lon)
max_lon=min(180.0,max_lon)
min_lat=max(-90.0,min_lat)
max_lat=min(90.0,max_lat)
ifmin_lon>=max_lonormin_lat>=max_lat:
        return(-180.0,-90.0,180.0,90.0)
return(min_lon,min_lat,max_lon,max_lat)

def_fetch_events(start:str,end:str,min_mag:float,bbox:tuple[float,float,float,float])->dict[str,Any]:
    
min_lon,min_lat,max_lon,max_lat=_clamp_bbox(*bbox)
key=(start,end,min_mag,(min_lon,min_lat,max_lon,max_lat))
ifkeyin_events_cache:
        return_events_cache[key]
params={
"format":"geojson",
"starttime":start,
"endtime":end,
"minmagnitude":min_mag,
"minlongitude":min_lon,
"maxlongitude":max_lon,
"minlatitude":min_lat,
"maxlatitude":max_lat,
}
try:
        withhttpx.Client(timeout=30)asclient:
            r=client.get(USGS_COMCAT_URL,params=params)
r.raise_for_status()
fc=r.json()
exceptHTTPStatusError:
        fc={"type":"FeatureCollection","features":[]}
_events_cache[key]=fc
returnfc

@router.get("/eq/events")
defget_eq_events(
start:str=Query(...,description="YYYY-MM-DD"),
end:str=Query(...,description="YYYY-MM-DD"),
minMag:float=Query(4.0,alias="minMag"),
bbox:str=Query(...,description="minLon,minLat,maxLon,maxLat"),
)->dict[str,Any]:
    
parts=[float(x.strip())forxinbbox.split(",")]
iflen(parts)!=4:
        raiseValueError("bbox must be minLon,minLat,maxLon,maxLat")
min_lon,min_lat,max_lon,max_lat=parts
return_fetch_events(start,end,minMag,(min_lon,min_lat,max_lon,max_lat))

def_distance_km(lon1:float,lat1:float,lon2:float,lat2:float)->float:
    
_,_,d_m=geod.inv(lon1,lat1,lon2,lat2)
returnabs(d_m)/1000.0

def_point_to_line_km(plon:float,plat:float,line)->float:
    
pt=Point(plon,plat)
nearest=nearest_points(pt,line)[1]
return_distance_km(plon,plat,nearest.x,nearest.y)

def_min_distance_to_faults_km(lon:float,lat:float,fault_geoms:list)->float:
    
ifnotfault_geoms:
        return1e9
returnmin(_point_to_line_km(lon,lat,g)forginfault_geoms)

def_events_near_point(
lon:float,lat:float,r_km:float,events_features:list,min_mag:float,alpha:float=0.8
)->float:
    
total=0.0
forfinevents_features:
        coords=f.get("geometry",{}).get("coordinates")
ifnotcoordsorlen(coords)<2:
            continue
elon,elat=coords[0],coords[1]
d_km=_distance_km(lon,lat,elon,elat)
ifd_km>r_km:
            continue
mag=f.get("properties",{}).get("mag")
ifmagisNoneormag<min_mag:
            continue
total+=10**(alpha*mag)
returntotal

def_compute_grid(
min_lon:float,
min_lat:float,
max_lon:float,
max_lat:float,
cell:float,
lambda_km:float=50,
r_km:float=100,
min_mag:float=4.0,
years:int=30,
alpha:float=0.8,
)->list[dict[str,Any]]:
    
now_utc=datetime.now(timezone.utc)
end_d=now_utc-timedelta(days=1)
start_d=end_d-timedelta(days=years*365)
start_str=start_d.strftime("%Y-%m-%d")
end_str=end_d.strftime("%Y-%m-%d")

fc=_fetch_faults()
fault_geoms=[]
forfeatinfc.get("features",[]):
        geom=feat.get("geometry")
ifnotgeom:
            continue
try:
            shp=shape(geom)
ifshp.is_empty:
                continue
ifgeom["type"]=="MultiLineString":
                forpartinshp.geoms:
                    fault_geoms.append(part)
else:
                fault_geoms.append(shp)
exceptException:
            continue

centroids=[]
lon_vals=np.arange(min_lon+cell/2,max_lon,cell)
lat_vals=np.arange(min_lat+cell/2,max_lat,cell)
forlatinlat_vals:
        forloninlon_vals:
            centroids.append((float(lon),float(lat)))

events_fc=_fetch_events(start_str,end_str,min_mag,(min_lon,min_lat,max_lon,max_lat))
events_features=events_fc.get("features",[])

d_fault_list=[]
S_fault_list=[]
I_list=[]
lambda_safe=max(lambda_km,1e-6)
forlon,latincentroids:
        d_km=_min_distance_to_faults_km(lon,lat,fault_geoms)iffault_geomselse1e9
d_fault_list.append(d_km)
S_fault_list.append(math.exp(-d_km/lambda_safe))
I=_events_near_point(lon,lat,r_km,events_features,min_mag,alpha)
I_list.append(I/max(years,1))

log_vals=np.log1p(I_list)
p5=float(np.percentile(log_vals,5))
p95=float(np.percentile(log_vals,95))
span=max(p95-p5,1e-9)
S_seis_list=[]
forvinlog_vals:
        clipped=max(p5,min(p95,v))
S_seis_list.append((clipped-p5)/span)

features=[]
fori,(lon,lat)inenumerate(centroids):
        d_fault_km=d_fault_list[i]
S_fault=max(0,min(1,S_fault_list[i]))
S_seis=max(0,min(1,S_seis_list[i]))

ifd_fault_km<=10:
            w_fault=0.9
elifd_fault_km>=120:
            w_fault=0.5
else:
            w_fault=0.9-((d_fault_km-10)/110.0)*0.4

base=(w_fault*S_fault)+((1.0-w_fault)*S_seis)

seis_boost=0.75*_clip01((S_seis-0.4)/0.6)
S_eq=base+(1.0-base)*seis_boost

ifd_fault_km>=300andS_seis<=0.15:
            S_eq=0.0

S_eq=_clip01(S_eq)
features.append({
"type":"Feature",
"geometry":{"type":"Point","coordinates":[lon,lat]},
"properties":{
"distance_fault_km":round(d_fault_km,2),
"fault_weight":round(w_fault,3),
"seis_boost":round(seis_boost,3),
"S_fault":round(S_fault,4),
"S_seis":round(S_seis,4),
"S_eq":round(S_eq,4),
},
})
returnfeatures

def_warm_earthquake_cache()->None:
    
global_point_grid_cache,_point_grid_ready
try:
        _fetch_faults()

features=_compute_grid(
min_lon=-125,min_lat=24,max_lon=-66,max_lat=50,
cell=0.5,lambda_km=50,r_km=100,min_mag=4.0,years=30,
)
forfinfeatures:
            lon,lat=f["geometry"]["coordinates"]
p=f["properties"]
key=(round(lat*2),round(lon*2))
_point_grid_cache[key]={
"S_fault":p["S_fault"],
"S_seis":p["S_seis"],
"S_eq":p["S_eq"],
}
_point_grid_ready=True
exceptException:
        pass

@router.get("/eq/grid")
defget_eq_grid(
bbox:str=Query(...,description="minLon,minLat,maxLon,maxLat"),
cell:float=Query(0.1,description="Cell size in degrees"),
lambda_km:float=Query(50,alias="lambda_km"),
r_km:float=Query(100,alias="r_km"),
minMag:float=Query(4.0,alias="minMag"),
years:int=Query(30,alias="years"),
alpha:float=Query(0.8,description="Intensity exponent for magnitude"),
)->dict[str,Any]:
    
parts=[float(x.strip())forxinbbox.split(",")]
iflen(parts)!=4:
        raiseValueError("bbox must be minLon,minLat,maxLon,maxLat")
min_lon,min_lat,max_lon,max_lat=_clamp_bbox(*parts)
features=_compute_grid(
min_lon,min_lat,max_lon,max_lat,cell,
lambda_km=lambda_km,r_km=r_km,min_mag=minMag,years=years,alpha=alpha,
)
return{
"cell":cell,
"bbox":[min_lon,min_lat,max_lon,max_lat],
"features":features,
}

defcompute_eq_point(
lat:float,
lon:float,
lambda_km:float=50,
r_km:float=100,
min_mag:float=4.0,
years:int=30,
allow_slow_fallback:bool=False,
)->dict[str,Any]:
    
if_point_grid_ready:
        key=(round(lat*2),round(lon*2))
ifkeyin_point_grid_cache:
            p=_point_grid_cache[key]
S_eq=p["S_eq"]
return{
"S_fault":p["S_fault"],
"S_seis":p["S_seis"],
"S_eq":S_eq,
"earthquake_score":min(100,max(0,round(S_eq*100))),
}
iflat<24orlat>50orlon<-125orlon>-66:
            return{
"S_fault":0.0,
"S_seis":0.0,
"S_eq":0.0,
"earthquake_score":0,
}
ifnotallow_slow_fallback:
            return{
"S_fault":0.0,
"S_seis":0.0,
"S_eq":0.0,
"earthquake_score":0,
}

delta=0.05
features=_compute_grid(
lon-delta,lat-delta,lon+delta,lat+delta,0.1,
lambda_km=lambda_km,r_km=r_km,min_mag=min_mag,years=years,
)
ifnotfeatures:
        return{
"S_fault":0.0,
"S_seis":0.0,
"S_eq":0.0,
"earthquake_score":0,
}
best=min(
features,
key=lambdaf:(f["geometry"]["coordinates"][0]-lon)**2
+(f["geometry"]["coordinates"][1]-lat)**2,
)
p=best["properties"]
S_eq=p["S_eq"]
return{
"S_fault":p["S_fault"],
"S_seis":p["S_seis"],
"S_eq":S_eq,
"earthquake_score":min(100,max(0,round(S_eq*100))),
}

defearthquake_score_for_point(lat:float,lon:float)->int:
    
returncompute_eq_point(lat,lon,allow_slow_fallback=False)["earthquake_score"]

@router.get("/eq/point")
defget_eq_point(
lat:float=Query(...,ge=-90,le=90),
lon:float=Query(...,ge=-180,le=180),
lambda_km:float=Query(50,alias="lambda_km"),
r_km:float=Query(100,alias="r_km"),
minMag:float=Query(4.0,alias="minMag"),
years:int=Query(30,alias="years"),
)->dict[str,Any]:
    
returncompute_eq_point(
lat,
lon,
lambda_km=lambda_km,
r_km=r_km,
min_mag=minMag,
years=years,
allow_slow_fallback=True,
)
