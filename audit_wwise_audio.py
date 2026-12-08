import pathlib,json,struct,collections,subprocess,tempfile
root=pathlib.Path("data/decoded-ui-audio-recipes")
out=pathlib.Path("data/audio-audit");out.mkdir(parents=True,exist_ok=True)
manifest=json.loads(pathlib.Path("data/browser-audio/manifest.json").read_text())
failed={int(x["id"]):x for x in manifest["audio"] if x.get("error") and x.get("bundle")=="global_persistent_1"}
good={int(x["id"]):x for x in manifest["audio"] if x.get("path")}
def chunks(data):
    pos=0
    while pos+8<=len(data):
        tag,n=struct.unpack_from("<4sI",data,pos);pos+=8
        yield tag,data[pos:min(pos+n,len(data))],n
        if pos+n>len(data):break
        pos+=n
def u32(b,p):return struct.unpack_from("<I",b,p)[0]
banks={};objects={};media={};issues=[]
for bundle in ["global_data_1","global_gameplay_1","global_menu_1","global_persistent_1","init_1"]:
    base=root/bundle
    for row in json.loads((base/"manifest.json").read_text()):
        if not row.get("payload","").endswith(".bnk"):continue
        data=(base/row["payload"]).read_bytes()
        ch={k:v for k,v,n in chunks(data)}
        banks[bundle]={"version":u32(ch[b"BKHD"],0),"chunks":{k.decode(errors="replace"):len(v) for k,v in ch.items()}}
        idx=ch.get(b"DIDX",b"");payload=ch.get(b"DATA",b"")
        for p in range(0,len(idx)-11,12):
            mid,off,n=struct.unpack_from("<III",idx,p);raw=payload[off:off+n]
            if bundle=="global_persistent_1" and mid in failed:media[mid]=raw
        h=ch.get(b"HIRC",b"")
        if len(h)<4:continue
        count=u32(h,0);pos=4
        for i in range(count):
            if pos+5>len(h):break
            typ,n=struct.unpack_from("<BI",h,pos);pos+=5
            body=h[pos:pos+n];pos+=n
            if len(body)<4:continue
            oid=u32(body,0)
            objects.setdefault(oid,[]).append((bundle,typ,body[4:]))
        banks[bundle]["hirc_declared"]=count
        banks[bundle]["hirc_parsed_end"]=pos
# Candidate references: exact little-endian IDs, with offsets, not claimed semantic links.
ids=set(objects)|set(good)|set(failed)
refs=collections.defaultdict(list)
edges=[]
for oid,records in objects.items():
    for bundle,typ,body in records:
        hits=collections.defaultdict(list)
        for p in range(len(body)-3):
            val=u32(body,p)
            if val in ids and val!=oid:hits[val].append(p)
        for val,offsets in hits.items():
            refs[val].append({"object":oid,"type":typ,"bank":bundle,"offsets":offsets[:32]})
        edges.append({"id":oid,"type":typ,"bank":bundle,"size":len(body),"candidate_objects":[v for v in hits if v in objects],"candidate_media":[v for v in hits if v in good or v in failed]})
rows=[]
for mid,raw in media.items():
    row={"id":mid,"size":len(raw),"magic":raw[:12].hex(),"references":refs.get(mid,[])}
    if raw[:4] in (b"RIFF",b"RIFX") and len(raw)>=12:
        endian="<" if raw[:4]==b"RIFF" else ">"
        declared=struct.unpack_from(endian+"I",raw,4)[0]+8
        row["declared_riff_size"]=declared
        row["truncated"]=declared>len(raw)
        row["chunks"]=[]
        pos=12
        while pos+8<=len(raw):
            tag,n=struct.unpack_from(endian+"4sI",raw,pos);pos+=8
            row["chunks"].append({"tag":tag.decode(errors="replace"),"declared":n,"available":min(n,len(raw)-pos)})
            if tag==b"fmt " and n>=16 and len(raw)>=pos+16:
                codec,channels,rate,avg,align,bits=struct.unpack_from(endian+"HHIIHH",raw,pos)
                row.update(codec=codec,channels=channels,sample_rate=rate,bits=bits)
            if pos+n>len(raw):break
            pos+=n+(n%2)
        row["classification"]="truncated RIFF / likely prefetch" if row["truncated"] else "complete RIFF / decoder rejected"
    else:row["classification"]="non-RIFF or short header"
    rows.append(row)
summary={"banks":banks,"failed_examined":len(rows),"classifications":dict(collections.Counter(r["classification"] for r in rows)),"codecs":dict(collections.Counter(str(r.get("codec")) for r in rows)),"failed_with_candidate_refs":sum(bool(r["references"]) for r in rows),"hirc_types":dict(collections.Counter(str(e["type"]) for e in edges))}
(out/"summary.json").write_text(json.dumps(summary,indent=2))
(out/"failed-media.json").write_text(json.dumps(rows,indent=2))
(out/"hirc-candidate-graph.json").write_text(json.dumps(edges,indent=2))
(out/"long-audio-references.json").write_text(json.dumps([{"id":mid,"path":x["path"],"duration":x["format"]["duration"],"references":refs.get(mid,[])} for mid,x in good.items() if float(x["format"]["duration"])>3],indent=2))
print(json.dumps(summary,indent=2))
