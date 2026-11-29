"""Verify the exact W06 catalogue record before public field publication."""
import json
import re
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.request import Request,urlopen
from xml.etree import ElementTree as ET
import hashlib

ID="urn:dmp:ds:marker-2026"
ROOT="https://datakatalog.miljoeportal.dk/api"
OUT=Path("data/prepared/w06/herning/licence-verification.json")
CC0=re.compile(r"(^|[^a-z0-9])cc0([^a-z0-9]|$)|creativecommons\.org/publicdomain/zero/1\.0",re.I)
def is_cc0(x): return bool(CC0.search(json.dumps(x,ensure_ascii=False)))
def licence_values(obj):
    if not isinstance(obj,dict): return []
    return [v for k,v in obj.items() if k.lower().split(":")[-1] in ("license","licence","licenses","licences") or k.lower().endswith("/license")]
def exact(obj):
    return isinstance(obj,dict) and (obj.get("id")==ID or obj.get("@id")==ID or ID in str(obj.get("@id","")))
def json_result(doc):
    if not isinstance(doc,dict): return None
    data=doc.get("data",[])
    data=[data] if isinstance(data,dict) else data
    included=doc.get("included",[])
    for item in data:
        if not exact(item): continue
        for val in licence_values(item.get("attributes",{})):
            if is_cc0(val): return val
        for rel in licence_values(item.get("relationships",{})):
            refs=rel.get("data",[]) if isinstance(rel,dict) else []
            refs=[refs] if isinstance(refs,dict) else refs
            for ref in refs:
                if not isinstance(ref,dict): continue
                if is_cc0(ref.get("id","")): return ref
                for inc in included:
                    if inc.get("id")==ref.get("id") and inc.get("type")==ref.get("type") and is_cc0(inc.get("attributes",{})):
                        return {"id":ref.get("id"),"attributes":inc.get("attributes",{})}
    for node in [doc]+doc.get("@graph",[]):
        if exact(node):
            for value in licence_values(node):
                if is_cc0(value): return value
            # A DCAT distribution must identify the WFS, not the national ZIP.
            for k,val in node.items():
                if k.lower().split(":")[-1]!="distribution": continue
                for dist in (val if isinstance(val,list) else [val]):
                    if isinstance(dist,dict) and ("wfs" in json.dumps(dist).lower() or "geodata.fvm.dk" in json.dumps(dist).lower()):
                        for value in licence_values(dist):
                            if is_cc0(value): return value
    return None
def xml_result(raw):
    root=ET.fromstring(raw)
    for ds in root.iter():
        if ds.tag.rsplit("}",1)[-1]!="Dataset": continue
        identifiers=[v for k,v in ds.attrib.items() if k.rsplit("}",1)[-1] in ("about","ID")]
        identifiers.extend(x.text or "" for x in ds if x.tag.rsplit("}",1)[-1]=="identifier")
        if not any(v==ID or ID in v for v in identifiers): continue
        for child in ds:
            kind=child.tag.rsplit("}",1)[-1]
            if kind=="license" and is_cc0(ET.tostring(child,encoding="unicode")): return ET.tostring(child,encoding="unicode")
            if kind=="distribution":
                val=ET.tostring(child,encoding="unicode")
                if "wfs" in val.lower() or "geodata.fvm.dk" in val.lower():
                    for lic in child.iter():
                        if lic.tag.rsplit("}",1)[-1]=="license" and is_cc0(ET.tostring(lic,encoding="unicode")): return ET.tostring(lic,encoding="unicode")
    return None
def main():
    attempts=[]
    record={"datasetId":ID,"verified":False,"attempts":attempts}
    urls=[
      (ROOT+"/datasets?"+urlencode({"filter":f"equals(id,\x27{ID}\x27)","include":"license,wfsSource","locale":"dk","orgname":"NordicCiv","appname":"W06","appurlname":"https://github.com/ruishinor/nordicciv"}),"application/vnd.api+json"),
      (ROOT+"/datasets?"+urlencode({"filter":f"equals(id,\x27{ID}\x27)","include":"license","locale":"dk","orgname":"NordicCiv","appname":"W06","appurlname":"https://github.com/ruishinor/nordicciv"}),"application/vnd.api+json"),
      (ROOT+"/dcat/datasets/"+quote(ID,safe=""),"application/ld+json, application/rdf+xml"),
    ]
    for url,accept in urls:
        result={"url":url}
        attempts.append(result)
        try:
            with urlopen(Request(url,headers={"Accept":accept,"User-Agent":"NordicCiv-W06/1.0"}),timeout=30) as r:
                raw=r.read(4*1024*1024+1)
                if len(raw)>4*1024*1024: raise ValueError("Catalogue response too large")
                result.update(status=r.status,sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw),contentType=r.headers.get("Content-Type"))
            try:
                evidence=json_result(json.loads(raw))
            except (ValueError,TypeError):
                evidence=xml_result(raw)
            if evidence is not None:
                record.update(verified=True,licence="CC0 1.0",evidence=evidence,sourceUrl=url)
                break
            result["finding"]="Exact dataset CC0 relationship not confirmed"
        except Exception as e:
            result["error"]=f"{type(e).__name__}: {str(e)[:250]}"
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps(record,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(record,ensure_ascii=False))
    if not record["verified"]: raise SystemExit(1)
if __name__=="__main__": main()
