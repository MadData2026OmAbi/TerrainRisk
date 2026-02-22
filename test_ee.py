importee

defmain()->None:
    ee.Initialize(project="internbit")
lat,lon,year=43.0766,-89.4125,2024
pt=ee.Geometry.Point([lon,lat])
col=ee.ImageCollection("GOOGLE/SATELLITE_EMBEDDING/V1/ANNUAL")
img=col.filterDate(f"{year}-01-01",f"{year+1}-01-01").filterBounds(pt).mosaic()
sample=img.sample(region=pt,scale=10,numPixels=1).first()
props=sample.toDictionary().getInfo()
vec=[float(props[f"A{str(i).zfill(2)}"])foriinrange(64)]
print("First 5 values:",vec[:5])
print("Vector length:",len(vec))
print("Success: AlphaEarth embedding retrieved for Madison (43.0766, -89.4125), year 2024.")

if__name__=="__main__":
    main()
