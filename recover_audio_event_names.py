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
# Index the actual event records, including events without generated playlists.
for p in (root/"data/decoded-ui-audio-recipes/global_data_1").rglob("*.bnk"):
    b=p.read_bytes();pos=0
    while pos+8<=len(b):
        tag,n=struct.unpack_from("<4sI",b,pos);pos+=8
        if tag==b"HIRC":
            h=b[pos:pos+n];q=4
            for _ in range(struct.unpack_from("<I",h)[0]):
                typ,size=struct.unpack_from("<BI",h,q);q+=5
                if typ==4 and size>=4:events.setdefault(struct.unpack_from("<I",h,q)[0],[])
                q+=size
        pos+=n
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

# Inspect every uploaded autotagged bundle in memory, preserving original paths.
import zipfile
archive=root/"autotagged.zip"
inventory=[]
animation_events=[]
exact_strings=collections.defaultdict(set)
card_db=json.loads((root/"card-guids.json").read_text())["byGuid"]
prefabs={str(x.get("internalName","")).lower():{"guid":x.get("guid"),"name":x.get("localizedName")} for x in card_db.values() if x.get("internalName")}
def inspect_strings(raw,source,entry):
    for m in re.finditer(rb"[A-Za-z][A-Za-z0-9_./:\-]{2,199}",raw):
        name=m[0].decode("ascii")
        check(name,source,"autotagged serialized string")
        if name.lower().startswith(("play_","stop_","pause_","resume_")):
            exact_strings[name].add(source)
        if name.lower() in prefabs:
            entry["cards"].append(prefabs[name.lower()])
def scan_bundle(data,name):
    entry={"file":name,"size":len(data),"types":{},"objects":[],"cards":[],"errors":[]}
    try:
        env=UnityPy.load(data)
        for obj in env.objects:
            kind=obj.type.name
            entry["types"][kind]=entry["types"].get(kind,0)+1
            source="autotagged.zip:"+name+":"+str(obj.path_id)
            try:
                raw=obj.get_raw_data()
                if kind not in ("Texture2D","Sprite","Mesh","AudioClip","VideoClip"):
                    inspect_strings(raw,source,entry)
                if kind in ("GameObject","AnimationClip","MonoBehaviour","AnimatorController","AnimatorOverrideController","TextAsset","AssetBundle","MonoScript"):
                    try:
                        tree=obj.read_typetree()
                        name2=str(tree.get("m_Name",""))
                        row={"id":obj.path_id,"type":kind,"name":name2}
                        if kind=="AnimationClip":
                            row["events"]=tree.get("m_Events",[])
                            for e in row["events"]:
                                animation_events.append({"source":source,"clip":name2,"event":e})
                        if kind=="MonoBehaviour":
                            row["script"]=tree.get("m_Script")
                        if name2 or row.get("events"):
                            entry["objects"].append(row)
                        if name2.lower() in prefabs:entry["cards"].append(prefabs[name2.lower()])
                        walk(tree,source)
                    except Exception as exc:
                        if kind in ("AnimationClip","MonoBehaviour"):
                            entry["errors"].append({"id":obj.path_id,"type":kind,"error":str(exc)[:250]})
            except Exception as exc:
                entry["errors"].append({"id":obj.path_id,"type":kind,"error":str(exc)[:250]})
    except Exception as exc:entry["error"]=str(exc)
    entry["cards"]=list({str(x["guid"]):x for x in entry["cards"]}.values())
    inventory.append(entry)
if archive.exists():
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            if info.is_dir() or info.file_size==0:continue
            scan_bundle(z.read(info),info.filename)
(out/"autotagged-inventory.json").write_text(json.dumps(inventory,indent=2,default=str))
(out/"autotagged-animation-events.json").write_text(json.dumps(animation_events,indent=2,default=str))
(out/"autotagged-event-strings.json").write_text(json.dumps([{"name":k,"hash":fnv(k),"matches_event":fnv(k) in events,"sources":sorted(v)} for k,v in sorted(exact_strings.items())],indent=2))
(out/"autotagged-summary.json").write_text(json.dumps({"files":len(inventory),"parsed":sum("error" not in x for x in inventory),"objects":sum(sum(x["types"].values()) for x in inventory),"animation_events":len(animation_events),"event_like_strings":len(exact_strings),"card_prefab_matches":len({str(c["guid"]) for x in inventory for c in x["cards"]}),"matched_events_from_archive":sum(any(any(src.startswith("autotagged.zip:") for src in v["sources"]) for v in names.values()) for names in hits.values()),"types":dict(collections.Counter({k:sum(x["types"].get(k,0) for x in inventory) for k in {k for x in inventory for k in x["types"]}}))},indent=2))

# Candidate hashes are hypotheses, not recovered source strings.
cards=json.loads((root/"card-guids.json").read_text())["byGuid"]
heroes=json.loads((root/"heroes.json").read_text())["heroes"]
prefixes=["Play","Stop","Play_SFX","Play_UI","Play_Card","Play_Cards","Play_Ability","Play_Abilities","Play_Unit","Play_Character","Play_Plant","Play_Zombie","Play_Trick","Play_Superpower","Play_Music","Play_MUS","Play_BGM","Play_VO","Play_SFX_Card","Play_SFX_Plant","Play_SFX_Zombie","Play_SFX_Trick","Play_UI_Card","Play_Gameplay","Play_Gameplay_Card","Play_FX","Play_VFX","Play_SFX_UI","Play_UI_CardViewer","Play_CardViewer","SFX","Music","MUS","VO",""]
suffixes=["","Play","Played","Start","End","Stop","Cast","Cast_Start","Cast_End","Activate","Activation","Ability","Special","Attack","Attack01","Attack_01","Hit","Impact","Damage","Death","Die","Destroy","Destroyed","Spawn","Enter","EnterBoard","Idle","Move","Reveal","Flip","Preview","Select","Show","CardView","CardViewer","Card","SFX","Music","Theme","Intro","Loop","Outro","01","1","02","2","OnPlay","OnAttack","OnDeath","OnHit","OnSpawn","OnActivate","Appear","PopUp","PopUp_Start","PopUp_Disappear","Transition","Fire","Shoot","Charge","Explosion","Explode","Effect","Success","Target","Targeted","Buff","Heal","Transform","Summon"]
def variants(s):
    words=re.findall(r"[A-Za-z0-9]+",s.replace("'",""))
    return {"_".join(words),"".join(words),"-".join(words)," ".join(words),s} if words else set()
candidates=collections.defaultdict(list)
tested=0
for kind,records in [("card",list(cards.values())),("hero",heroes)]:
    for x in records:
        names=set()
        for field in ["localizedName","cardId","internalName","name","Name","id"]:
            if isinstance(x.get(field),str):names.update(variants(x[field]))
        for name in names:
            for pre in prefixes:
                for suf in suffixes:
                    v="_".join(z for z in [pre,name,suf] if z)
                    tested+=1;h=fnv(v)
                    if h in events:
                        row={"candidate":v,"kind":kind,"card_or_hero":x.get("localizedName",x.get("name")),"guid":x.get("guid"),"playlists":events[h]}
                        if row not in candidates[h]:candidates[h].append(row)
(out/"candidate-matches.json").write_text(json.dumps([{"event_id":h,"candidates":v} for h,v in sorted(candidates.items())],indent=2))
(out/"candidate-summary.json").write_text(json.dumps({"tested":tested,"event_ids":len(events),"candidate_event_matches":len(candidates)},indent=2))
result=[{"event_id":h,"names":list(names.values()),"playlists":events[h]} for h,names in sorted(hits.items())]
(out/"matches.json").write_text(json.dumps(result,indent=2))
(out/"summary.json").write_text(json.dumps({"event_ids":len(events),"matched":len(result),"json_files":scanned,"bundles":rawscanned},indent=2))
print("Matched",len(result),"of",len(events),"event IDs")
