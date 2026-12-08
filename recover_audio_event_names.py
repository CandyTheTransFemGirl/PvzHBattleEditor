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
