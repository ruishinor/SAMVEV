"""Official, opt-in Eurostat 2021 population-grid intake.

Separate from the legacy mixed terrain/grid source. No public runtime data is
changed by acquisition or processing; the publication builder must explicitly
select this input. Coordinates are ETRS89-LAEA 1 km lower-left metres.
"""
from __future__ import annotations
import csv
import hashlib
import io
import re
import zipfile
from collections import Counter
from pathlib import Path
import numpy as np
from ..core import fetch
from ..core.paths import INTERIM
from ..core.source import File, Source, SourceInfo

ARCHIVE = "Eurostat_Census-GRID_2021_V3.zip"
URL = "https://gisco-services.ec.europa.eu/census/2021/" + ARCHIVE
ARCHIVE_SHA = "18a467e3d96b71dd89f0440cc184751bded45721cdff8ba778ece79d7a4f5843"
README_SHA = "39bccc3508928f3099fcb453ec6c9998425c565987c9fbaa46a394541a375669"
BBOX = (3500000,3250000,5700000,5600000)
COUNTRIES = ("NO","SE","DK")
SOURCE_ID = "census_population_2021"

def file_digest(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""): h.update(b)
    return h.hexdigest()

def parse_rows(stream, bbox=BBOX):
    """Parse exact V3 T field; retain unavailable codes, and separate nonspatial rows."""
    head=stream.readline()
    dialect=csv.Sniffer().sniff(head,delimiters=",;\t")
    fields=next(csv.reader([head],dialect))
    if any(fields.count(k)!=1 for k in ("GRD_ID","T","CNTR_ID")):
        raise ValueError("unexpected census CSV schema")
    x,y,values,tags=[],[],[],[]
    seen=set(); counts=Counter(); countries=Counter(); unallocated={}
    for row in csv.DictReader(stream,fieldnames=fields,dialect=dialect):
        counts["source_rows"]+=1
        ident=row["GRD_ID"].strip()
        if re.fullmatch(r"[A-Z]{2}_unallocated",ident):
            if ident in unallocated:raise ValueError("duplicate unallocated row")
            unallocated[ident]=row["T"].strip();continue
        m=re.fullmatch(r"(?:[A-Z]{2}_)?CRS3035RES1000mN(-?\d+)E(-?\d+)",ident,re.I)
        if m: yy,xx=map(int,m.groups())
        else:
            m=re.fullmatch(r"1kmN(-?\d+)E(-?\d+)",ident,re.I)
            if not m:
                counts["unknown_id"]+=1;continue
            yy,xx=(int(v)*1000 for v in m.groups())
        if xx%1000 or yy%1000:raise ValueError("unaligned census cell")
        if not (bbox[0]<=xx<bbox[2] and bbox[1]<=yy<bbox[3]):continue
        key=(xx,yy)
        if key in seen:raise ValueError("duplicate census cell")
        seen.add(key)
        v=int(row["T"])
        if v<0 and v not in (-8888,-9999):raise ValueError("unknown population code")
        cc=tuple(sorted(set(re.findall(r"[A-Z]{2}",row["CNTR_ID"]))))
        # Keep all reporting countries, not only Nordic tags. A shared cell cannot be split using T.
        tag=",".join(cc)
        if len(tag)>128:raise ValueError("invalid reporting countries")
        x.append(xx);y.append(yy);values.append(v);tags.append(tag)
        counts["window_rows"]+=1
        counts["positive" if v>0 else "zero" if v==0 else "confidential" if v==-8888 else "unavailable"]+=1
        countries.update(cc)
    if counts["unknown_id"]>max(100,counts["source_rows"]//1000):raise ValueError("unrecognized census IDs")
    arrays={"X":np.array(x,dtype=np.int32),"Y":np.array(y,dtype=np.int32),"population_raw":np.array(values,dtype=np.int64),"reporting_countries":np.array(tags)}
    return arrays,{"counts":dict(counts),"reporting_country_rows":dict(countries),"unallocated_totals":unallocated}

class CensusPopulation2021(Source):
    info=SourceInfo(id=SOURCE_ID,title="Eurostat Census 2021 population grid V3",publisher="European Commission – Eurostat/GISCO",
                    homepage="https://gisco-services.ec.europa.eu/census/2021/",license="CC BY 4.0",
                    description="Official 2021 total-population cells (T), clipped to the Nordic source window. Source values, confidential/unavailable codes and nonspatial totals remain distinct. Opt-in migration input, not proof of runtime adoption.",
                    used_for=["candidate population distribution and accessibility weighting"])
    def files(self):
        return [File(ARCHIVE,URL)]
    def fetch(self,force=False):
        # Large archive: do not queue it for a base64 browser relay.
        fetch.download(self.id,URL,ARCHIVE,force=force,relay=False)
        return []
    def process(self):
        archive=self.path(ARCHIVE)
        if archive.stat().st_size!=566125577 or file_digest(archive)!=ARCHIVE_SHA:raise ValueError("official census archive does not match pinned V3")
        with zipfile.ZipFile(archive) as z:
            readme=[n for n in z.namelist() if Path(n).name.lower()=="read.me"]
            csvnames=[n for n in z.namelist() if Path(n).name=="ESTAT_Census_2021_V3.csv"]
            if len(readme)!=1 or len(csvnames)!=1:raise ValueError("unexpected census archive members")
            if z.getinfo(readme[0]).file_size>131072 or hashlib.sha256(z.read(readme[0])).hexdigest()!=README_SHA:raise ValueError("publisher metadata mismatch")
            if z.getinfo(csvnames[0]).file_size>2*1024**3:raise ValueError("census CSV exceeds bounded budget")
            with z.open(csvnames[0]) as raw,io.TextIOWrapper(raw,encoding="utf-8-sig",newline="") as stream:
                arrays, receipt=parse_rows(stream)
        if receipt["counts"].get("window_rows")!=1677381 or not all(receipt["reporting_country_rows"].get(cc,0)>0 for cc in COUNTRIES):raise ValueError("pinned census window or country coverage mismatch")
        INTERIM.mkdir(parents=True,exist_ok=True)
        dest=INTERIM/(self.id+".npz")
        temp=INTERIM/(self.id+".pending.npz")
        np.savez_compressed(temp,**arrays)
        temp.replace(dest)
        return receipt|{"archive_sha256":ARCHIVE_SHA,"publisher_readme_sha256":README_SHA,"source":self.id,"bbox_3035":list(BBOX),"file":dest.name,"processed_sha256":file_digest(dest),"weight_year":2021,"status":"processed candidate, not published"}
