import json,re,pathlib,collections,struct
root=pathlib.Path(".")
out=root/"data/audio-event-names";out.mkdir(parents=True,exist_ok=True)
def fnv(s):
    h=2166136261
    for b in s.lower().encode("utf-8"):h=((h*16777619)^b)&0xffffffff
    return h
events=collections.defaultdict(list)
for p in (root/"data/audio-structures/playlists").glob("*.txtp"):
    t=p.read_text(errors="replace")
    for m in re.finditer(r"^#   CAkEvent\[\d+\] (\d+)",t,re.M):
        events[int(m[1])].append({"playlist":p.name,"media":list(dict.fromkeys(re.findall(r"(?<!\d)(\d+)\.wem\b",t)))})
hits=collections.defaultdict(dict)
def check(s,source,kind):
    if not isinstance(s,str) or not 2<=len(s)<=200:return
    if not re.fullmatch(r"[A-Za-z0-9_ .:/\\-]+",s):return
    h=fnv(s)
    if h in events:
        item=hits[h].setdefault(s.lower(),{"name":s,"sources":[],"kind":kind})
        if source not in item["sources"] and len(item["sources"])<12:item["sources"].append(source)
def walk(obj,source):
    if isinstance(obj,dict):
        for k,v in obj.items():
            check(k,source,"json key")
            if isinstance(v,str):check(v,source,"json value")
            elif isinstance(v,(dict,list)):walk(v,source)
    elif isinstance(obj,list):
        for v in obj:
            if isinstance(v,str):check(v,source,"json list")
            elif isinstance(v,(dict,list)):walk(v,source)
scanned=0
for p in root.rglob("*.json"):
    if any(x in p.parts for x in [".git","audio-audit","audio-structures","browser-audio","audio-event-names"]):continue
    try:walk(json.loads(p.read_text()),str(p));scanned+=1
    except Exception:pass
# Raw Unity bundles can contain compressed serialized assets. UnityPy exposes decompressed serialized file bytes.
import UnityPy
rawscanned=[]
for p in root.iterdir():
    if not p.is_file() or not re.search(r"_\d+(?:_syndrome)?$",p.name):continue
    try:
        env=UnityPy.load(str(p))
        n=0
        for obj in env.objects:
            try:
                raw=obj.get_raw_data()
                for m in re.finditer(rb"[A-Za-z][A-Za-z0-9_./:-]{2,159}",raw):
                    check(m[0].decode("ascii"),p.name+":"+str(obj.path_id),"serialized asset string")
                if obj.type.name in ("AnimationClip","MonoBehaviour","TextAsset"):
                    try:walk(obj.read_typetree(),p.name+":"+str(obj.path_id))
                    except Exception:pass
                n+=1
            except Exception:pass
        rawscanned.append({"bundle":p.name,"objects":n})
    except Exception as e:rawscanned.append({"bundle":p.name,"error":str(e)})
result=[{"event_id":h,"names":list(names.values()),"playlists":events[h]} for h,names in sorted(hits.items())]
(out/"matches.json").write_text(json.dumps(result,indent=2))
(out/"summary.json").write_text(json.dumps({"event_ids":len(events),"matched":len(result),"json_files":scanned,"bundles":rawscanned},indent=2))
print("Matched",len(result),"of",len(events),"event IDs")
