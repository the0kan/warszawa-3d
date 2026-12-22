"""Rebuild project transit datasets from public GTFS and GUGiK boundaries.

Usage: uv run --with shapely --with numpy --with pyproj python scripts/zones/build.py
The local downloads freeze the data used on a run. With no cache, fetch current sources.
"""
from pathlib import Path
import csv, io, json, zipfile, subprocess, hashlib, re
from collections import Counter, defaultdict
import xml.etree.ElementTree as ET

import shapely as sh
import numpy as np
from pyproj import Transformer

BASE = Path(__file__).resolve().parent
OUT = BASE.parents[1] / "public" / "data"
OUT.mkdir(exist_ok=True,parents=True)
GTFS_URL="https://mkuran.pl/gtfs/warsaw.zip"
PRG_URL=("https://mapy.geoportal.gov.pl/wss/service/PZGIK/PRG/WFS/AdministrativeBoundaries"
         "?service=WFS&request=GetFeature&version=2.0.0&typenames=ms:A03_Granice_gmin"
         "&BBOX=449325,605159,518956,671944,urn:ogc:def:crs:EPSG::2180&srsName=urn:ogc:def:crs:EPSG::2180")
def cached(name,url):
    path=BASE/name
    if not path.exists():
        tmp=path.with_suffix(".tmp")
        subprocess.run(["curl","-fLsS","--retry","2",url,"-o",str(tmp)],check=True)
        tmp.replace(path)
    return path

def write(name,obj):
    buf=json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    (OUT/name).write_text(buf+"\n", encoding="utf-8")
    print(f"{name} {len(buf)/1000000:.2f} MB",flush=True)

def feature(kind,coords,props):
    return {'type':'Feature','geometry':{'type':kind,'coordinates':coords},'properties':props}

def collection(name,features):
    write(name+'.geojson', {"type":"FeatureCollection","features":features})

def rows(z,table):
    with z.open(table+".txt") as member:
        yield from csv.DictReader(io.TextIOWrapper(member,encoding='utf-8-sig'))

def sort_line(s):
    return (re.sub('[0-9]','',s),int(re.sub('[^0-9]','',s) or 0),s)

def transit_feed(file):
    z=zipfile.ZipFile(file)
    feed=next(rows(z,"feed_info"))
    modes={'0':'tram','1':'metro','2':'rail','3':'bus'}
    routes={p['route_id']:{'id':p['route_short_name'],'mode':modes[p['route_type']],'name':p['route_long_name'],'color':'#'+p['route_color']} for p in rows(z,'routes')}
    stops={p['stop_id']:p for p in rows(z,'stops') if p['location_type']=='0'}
    days=sorted({p['date'] for p in rows(z,'calendar_dates')})
    attributions=[{'text':r['organization_name'],'url':r['attribution_url']} for r in rows(z,'attributions')]
    print("Indexing journeys", flush=True)
    by_trip={}
    shapes_by_line=defaultdict(Counter)
    for p in rows(z,'trips'):
        line=p['route_id']
        by_trip[p['trip_id']]=line
        shapes_by_line[line][p['shape_id']]+=1
    assert set(shapes_by_line)==set(routes)
    by_stop=defaultdict(set)
    with z.open("stop_times.txt") as stream:
        r=csv.reader(io.TextIOWrapper(stream,encoding='utf-8-sig'))
        header=next(r)
        a,b=header.index('trip_id'),header.index('stop_id')
        for p in r:
            by_stop[p[b]].add(by_trip[p[a]])
    assert not(set(by_stop)-set(stops))
    points=[]
    for sid,s in sorted(stops.items()):
        members=by_stop[sid]
        serving=sorted((routes[l]['id'] for l in members),key=sort_line)
        mode=next((m for m in ['metro','rail','tram','bus'] if any(routes[l]['mode']==m for l in members)),'unknown')
        props={'id':sid,'name':s['stop_name'],'zone':s['zone_id'],'mode':mode,'lines':','.join(serving),'code':s['stop_code']}
        coords=[round(float(s['stop_lon']),6),round(float(s['stop_lat']),6)]
        points.append(feature('Point',coords,props))
    collection('transit-stops',points)
    print(Counter(f['properties']['mode'] for f in points),flush=True)
    print('Reading route geometries',flush=True)
    paths=defaultdict(list)
    for row in rows(z,'shapes'):
        paths[row['shape_id']].append((int(row['shape_pt_sequence']),float(row['shape_pt_lon']),float(row['shape_pt_lat'])))
    lines=[]
    for rid,props in routes.items():
        # Include every distinct edge from every trip pattern, in decreasing
        # frequency order. Keep the primary line uninterrupted as part zero.
        seen=set()
        parts=[]
        for shape_id,count in shapes_by_line[rid].most_common():
            coords=[(round(x,6),round(y,6)) for _,x,y in sorted(paths[shape_id])]
            segment=[]
            for a,b in zip(coords,coords[1:]):
                if a==b: continue
                edge=(a,b) if a<b else (b,a)
                if edge in seen:
                    if segment: parts.append(segment)
                    segment=[]
                else:
                    if not segment: segment=[a]
                    segment.append(b)
                    seen.add(edge)
            if segment: parts.append(segment)
        assert parts,rid
        # Douglas–Peucker in an equirectangular metric at Warsaw latitude.
        # Keep endpoints. Tolerance for buses is 2.2 m, rails 1 m.
        scale=np.array([68300.,111270.])
        paths_m=sh.MultiLineString([np.array(part)*scale for part in parts])
        paths_s=paths_m.simplify(2.2 if props['mode']=='bus' else 1.0,preserve_topology=False)
        parts=[np.round(np.asarray(g.coords)/scale,6).tolist() for g in sh.get_parts(paths_s) if len(g.coords)>1]
        assert parts,rid
        lines.append(feature('MultiLineString',parts,props))
    collection('transit-routes',lines)
    zs=Counter(p['properties']['zone'] for p in points)
    summary={
        'date':feed['feed_version'][:10], 'version':feed['feed_version'], 'serviceDates':[days[0],days[-1]],
        'stops':len(points),'zones':dict(zs),'routes':len(routes),'modes':dict(Counter(p['mode'] for p in routes.values())),
        'stopBounds':list(sh.total_bounds(sh.points([p['geometry']['coordinates'] for p in points]))),
        'attributions':attributions,'source':GTFS_URL,
        'terms':'https://www.ztm.waw.pl/pliki-do-pobrania/dane-rozkladowe/',
        'license':'ZTM Warszawa, bus geometry ODbL 1.0 (© OpenStreetMap contributors)',
        'odbl':'https://opendatacommons.org/licenses/odbl/1-0/',
        'gtfsSha256':hashlib.sha256(file.read_bytes()).hexdigest(),
        'officialMap':'https://www.wtp.waw.pl/mapy-schematy/granice-stref-biletowych/'
    }
    return summary, points, lines

def municipality_data(file,points,zones):
    doc=ET.parse(file)
    memberships=[]
    for m in doc.iterfind('.//{*}A03_Granice_gmin'):
        name=m.findtext('{*}JPT_NAZWA_')
        code=m.findtext('{*}JPT_KOD_JE')
        polys=[]
        for poly in m.iterfind('.//{*}Polygon'):
            # EPSG:2180 WFS 2.0 coordinates arrive northing, easting.
            ring=[np.fromstring(x.text,sep=' ').reshape(-1,2)[:,::-1] for x in poly.iterfind('.//{*}posList')]
            polys.append(sh.Polygon(ring[0],ring[1:]))
        area=sh.union_all(polys)
        sh.prepare(area)
        inside=sh.covers(area,points)
        if np.any(inside):
            counts=Counter(zones[inside])
            memberships.append((name,code,area,counts))
    return sorted(memberships),doc.getroot().attrib.get('timeStamp','')

def zone_geometry(file,stopfeatures):
    forward=Transformer.from_crs(4326,2180,always_xy=True).transform
    inverse=Transformer.from_crs(2180,4326,always_xy=True).transform
    coords=np.array([f['geometry']['coordinates'] for f in stopfeatures])
    xy=np.array(forward(*coords.T)).T
    stops=sh.points(xy)
    z=np.array([f['properties']['zone'] for f in stopfeatures])
    assert set(z)=={'1','2','1+2'}
    municipal,stamp=municipality_data(file,stops,z)
    # A stop labelled 1+2 belongs to both tariffs. Its own symbol retains
    # the original label. It does not choose a side in mixed municipalities.
    one=[poly for name,code,poly,c in municipal if c['1'] and not c['2']]
    mixed=[poly for name,code,poly,c in municipal if c['1'] and c['2']]
    coverage=sh.union_all([a for name,code,a,c in municipal])
    assert np.all(sh.covers(coverage,stops))
    unique,idx=np.unique(xy[z!='1+2'],axis=0,return_index=True)
    labels=z[z!='1+2'][idx]
    cells=sh.get_parts(sh.voronoi_polygons(sh.MultiPoint(unique),extend_to=coverage,ordered=True))
    nearest_one=sh.coverage_union_all(cells[labels=='1'])
    z1=sh.union_all(one+[nearest_one.intersection(sh.union_all(mixed))])
    z2=coverage.difference(z1)
    # Generalise with joint boundaries and test all exclusive stop assignments.
    shapes=[z1,z2]
    shapes=[sh.set_precision(g,0.01) for g in shapes]
    for tolerance in [12,6,3,1,0]:
        if tolerance:
            reduced=sh.coverage_simplify(shapes,tolerance)
        else:
            reduced=shapes
        features=[]
        for no,g in enumerate(reduced,1):
            geo=sh.transform(g,inverse,interleaved=False)
            geo=sh.orient_polygons(sh.set_precision(geo,1e-6))
            parts=sorted([p for p in sh.get_parts(geo) if p.geom_type=='Polygon' and p.area>1e-10],key=lambda g:-g.area)
            assert parts
            a=sh.MultiPolygon(parts)
            features.append(feature('MultiPolygon',a.__geo_interface__['coordinates'],{'zone':str(no),'approximate':True}))
        shapes_out=[sh.geometry.shape(f['geometry']) for f in features]
        missing=[np.count_nonzero(~sh.covers(a,sh.points(coords[z==str(i+1)]))) for i,a in enumerate(shapes_out)]
        missing_shared=np.count_nonzero(~sh.covers(sh.union_all(shapes_out),sh.points(coords[z=='1+2'])))
        print('Simplification (m), unmatched:',tolerance,missing,missing_shared,flush=True)
        if sum(missing)+missing_shared==0 and all(g.is_valid for g in shapes_out): break
    assert not sum(missing)+missing_shared
    assert all(g.is_valid for g in shapes_out)
    assert shapes_out[0].intersection(shapes_out[1]).area<1e-9
    collection('zones',features)
    centres=[]
    for name,code,polygon,counts in municipal:
        pt=polygon.representative_point()
        centres.append({'name':name,'teryt':code,'point':np.round(inverse(pt.x,pt.y),6).tolist(),'stops':dict(counts)})
    return {
       'zoneBounds':list(sh.total_bounds(shapes_out)), 'municipalities':centres,
       'zoneMethod':'GTFS identifies the fare zone for each stop. The displayed polygons approximate the municipalities served. In mixed municipalities the closest unambiguous stop determines the shaded area. Use WTP for official validity rules.',
       'prg':{'date':stamp[:10],'source':PRG_URL,'agency':'GUGiK · Państwowy Rejestr Granic (PRG)','url':'https://www.geoportal.gov.pl/pl/dane/panstwowy-rejestr-granic-prg/','sha256':hashlib.sha256(file.read_bytes()).hexdigest()}
    }

if __name__=="__main__":
    summary,stops,lines=transit_feed(cached('warsaw.zip',GTFS_URL))
    summary.update(zone_geometry(cached('gminy.xml',PRG_URL),stops))
    write("transit.json",summary)
