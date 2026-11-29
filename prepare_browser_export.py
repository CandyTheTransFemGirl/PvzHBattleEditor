import json, pathlib, UnityPy
from editor_server import named, SLOTS, ROOT
OUT=ROOT/"data/browser-export"
OUT.mkdir(parents=True,exist_ok=True)
SIZE=1048576
MARKER=b"PVZH_BROWSER_BATTLE_SLOT_V1:"
def save(env):
    return next(iter(env.files.values())).save(packer="none")
def duplicate_asset(env,old_slot,slot,registrations):
    import copy,re
    old,tree=named(env,"TextAsset",old_slot)
    sf=old.assets_file
    new_id=max([0,*sf.objects.keys()])+1
    new=copy.copy(old)
    new.path_id=new_id
    sf.objects[new_id]=new
    tree["m_Name"]=slot
    new.save_typetree(tree)
    added=0
    for bundle in env.objects:
        if bundle.type.name!="AssetBundle": continue
        bt=registrations.setdefault(bundle.path_id,bundle.read_typetree())
        for entry in list(bt["m_Container"]):
            key=entry[0] if isinstance(entry,(list,tuple)) else entry["first"]
            info=entry[1] if isinstance(entry,(list,tuple)) else entry["second"]
            if info["asset"]["m_PathID"]!=old.path_id or info["asset"]["m_FileID"]!=0: continue
            assert old_slot.lower() in key.lower()
            newkey=re.sub(re.escape(old_slot),slot.lower() if key==key.lower() else slot,key,flags=re.I)
            ni=copy.deepcopy(info)
            ni["asset"]["m_PathID"]=new_id
            start=info["preloadIndex"]
            refs=copy.deepcopy(bt["m_PreloadTable"][start:start+info["preloadSize"]])
            for ref in refs:
                if ref["m_FileID"]==0 and ref["m_PathID"]==old.path_id: ref["m_PathID"]=new_id
            ni["preloadIndex"]=len(bt["m_PreloadTable"])
            bt["m_PreloadTable"].extend(refs)
            bt["m_Container"].append((newkey,ni) if isinstance(entry,(list,tuple)) else {"first":newkey,"second":ni})
            added+=1
    assert added>0,"No asset registration copied"
    return new,tree

for faction,(progression,old_slot) in SLOTS.items():
    slot=("Plant" if faction==0 else "Zombie")+" Environment Test Node"
    env=UnityPy.load(str(ROOT/"data_assets_39"))
    obj,tree=named(env,"TextAsset",slot)
    original=json.loads(named(env,"TextAsset",old_slot)[1]["m_Script"])
    original["Id"]=slot
    tree["m_Name"]=slot
    placeholder=MARKER+b" "*(SIZE-len(MARKER))
    tree["m_Script"]=placeholder.decode("ascii")
    obj.save_typetree(tree)
    deck_slots=[]
    for role,side in (("PLAYER",faction),("OPPONENT",1-faction)):
        deck_id=("Plant" if side==0 else "Zombie")+" Environment Test Deck"
        dobj,dtree=named(env,"TextAsset",deck_id)
        deck_original=json.loads(dtree["m_Script"])
        assert "MainDeckCardIds" in deck_original
        dtree["m_Name"]=deck_id
        marker=("PVZH_CUSTOM_DECK_"+role+":").encode()
        pad=marker+b" "*(SIZE-len(marker))
        dtree["m_Script"]=pad.decode()
        dobj.save_typetree(dtree)
        deck_slots.append((role,deck_id,marker,pad,deck_original))
    template=save(env)
    decks={}
    for role,deck_id,marker,pad,deck_original in deck_slots:
        assert template.count(pad)==1
        decks[role.lower()]={"offset":template.index(pad),"capacity":SIZE,"slot":deck_id,"marker":marker.decode(),"original":deck_original}
    assert template.count(placeholder)==1, "Expected unique uncompressed slot"
    offset=template.index(placeholder)
    prog=UnityPy.load(str(ROOT/"plant_1"))
    obj,tree=named(prog,"MonoBehaviour",progression)
    tree["Nodes"]=[{"NodeId":slot} for _ in tree["Nodes"]]
    obj.save_typetree(tree)
    p=next(iter(prog.files.values())).save(packer="original")
    _,check=named(UnityPy.load(p),"MonoBehaviour",progression)
    assert len(check["Nodes"])==131 and all(n["NodeId"]==slot for n in check["Nodes"])
    other=SLOTS[1-faction][0]
    _,before=named(UnityPy.load(str(ROOT/"plant_1")),"MonoBehaviour",other)
    _,after=named(UnityPy.load(p),"MonoBehaviour",other)
    assert before==after
    # Determine the uncompressed UnityFS layout from the actual generated header.
    import struct
    def header(data):
        pos=data.index(b"\x00")+1
        version=struct.unpack_from(">I",data,pos)[0]; pos+=4
        for _ in range(2): pos=data.index(b"\x00",pos)+1
        size,compressed,raw,flags=struct.unpack_from(">QIII",data,pos)
        return pos,version,size,compressed,raw,flags
    hp,version,total,compressed,raw,flags=header(template)
    assert flags & 63 == 0 and compressed==raw and not flags&128
    original_header=header((ROOT/"data_assets_39").read_bytes())
    assert original_header[5]&63 in (2,3), "Original bundle metadata is not LZ4; inspect before exporting"
    meta_start=hp+20
    if version>=7: meta_start=(meta_start+15)&~15
    data_start=meta_start+raw
    if flags&512: data_start=(data_start+15)&~15
    info=template[meta_start:meta_start+raw]
    count=struct.unpack_from(">I",info,16)[0]
    blocks=[struct.unpack_from(">IIH",info,20+10*i) for i in range(count)]
    assert all(a==b and c&63==0 for a,b,c in blocks)
    assert sum(a for a,b,c in blocks)==len(template)-data_start
    layout={"header":hp,"metaStart":meta_start,"dataStart":data_start,"flags":flags,"codec":original_header[5]&63,"blocks":[a for a,b,c in blocks]}
    (OUT/f"v5-{faction}-battle.bin").write_bytes(template)
    (OUT/f"v5-{faction}-progression.bin").write_bytes(p)
    (OUT/f"v5-{faction}.json").write_text(json.dumps({"offset":offset,"capacity":SIZE,"slot":slot,"marker":MARKER.decode(),"decks":decks,"layout":layout}))
    # Simulate browser replacement: UTF-8 JSON plus ASCII whitespace.
    original["PlayerConfig"]["Parameters"]["InitialHealth"]=37
    payload=json.dumps(original,ensure_ascii=False,separators=(",",":")).encode()
    patched=template[:offset]+payload.ljust(SIZE,b" ")+template[offset+SIZE:]
    for role,meta in decks.items():
        d=meta["original"]
        start=meta["offset"]
        patched=patched[:start]+json.dumps(d).encode().ljust(SIZE,b" ")+patched[start+SIZE:]
    for role,meta in decks.items():
        _,dcheck=named(UnityPy.load(patched),"TextAsset",meta["slot"])
        assert json.loads(dcheck["m_Script"])==meta["original"]
    _,check=named(UnityPy.load(patched),"TextAsset",slot)
    assert json.loads(check["m_Script"])==original
    for obj in UnityPy.load(patched).objects:
        if obj.type.name=="AssetBundle":
            entries=obj.read_typetree()["m_Container"]
            assert len(entries)==2403
            assert all(a[0]<=b[0] for a,b in zip(entries,entries[1:]))
            for name in (slot.lower(),*(m["slot"].lower() for m in decks.values())):
                assert any(name in e[0].lower() for e in entries),name
    original_env=UnityPy.load(str(ROOT/"data_assets_39"))
    exported_env=UnityPy.load(patched)
    original_objects={o.path_id:o for o in original_env.objects}
    exported_objects={o.path_id:o for o in exported_env.objects}
    assert set(original_objects)<=set(exported_objects)
    assert len(exported_objects)==len(original_objects)
    modified={named(original_env,"TextAsset",name)[0].path_id for name in (slot,*(m["slot"] for m in decks.values()))}
    for pid,o in original_objects.items():
        if pid not in modified:
            assert o.get_raw_data()==exported_objects[pid].get_raw_data(),f"Original object changed: {pid}"
    print("Verified only three existing developer assets changed",faction,len(template),offset)

# Dual-faction Inzanity: reuse the same two faction decks in both perspectives.
env=UnityPy.load(str(ROOT/"data_assets_39"))
slots={}
for side in ("Plant","Zombie"):
    for kind in ("Node","Deck"):
        name=f"{side} Environment Test {kind}"
        obj,t=named(env,"TextAsset",name)
        marker=f"PVZH_DUAL_{side.upper()}_{kind.upper()}:".encode()
        pad=marker+b" "*(SIZE-len(marker))
        t["m_Script"]=pad.decode()
        obj.save_typetree(t)
        slots[side.lower()+kind]={"slot":name,"marker":marker.decode(),"capacity":SIZE}
template=save(env)
for m in slots.values():
    pad=m["marker"].encode().ljust(SIZE,b" ")
    assert template.count(pad)==1
    m["offset"]=template.index(pad)
prog=UnityPy.load(str(ROOT/"plant_1"))
for f,(progression,_) in SLOTS.items():
    obj,t=named(prog,"MonoBehaviour",progression)
    target=slots[("plant" if f==0 else "zombie")+"Node"]["slot"]
    t["Nodes"]=[{"NodeId":target} for _ in t["Nodes"]]
    obj.save_typetree(t)
p=next(iter(prog.files.values())).save(packer="original")
for f,(progression,_) in SLOTS.items():
    _,t=named(UnityPy.load(p),"MonoBehaviour",progression)
    assert len(t["Nodes"])==131 and all(n["NodeId"]==slots[("plant" if f==0 else "zombie")+"Node"]["slot"] for n in t["Nodes"])
# Determine the uncompressed UnityFS layout from the actual generated header.
import struct
def header(data):
    pos=data.index(b"\x00")+1
    version=struct.unpack_from(">I",data,pos)[0]; pos+=4
    for _ in range(2): pos=data.index(b"\x00",pos)+1
    size,compressed,raw,flags=struct.unpack_from(">QIII",data,pos)
    return pos,version,size,compressed,raw,flags
hp,version,total,compressed,raw,flags=header(template)
assert flags & 63 == 0 and compressed==raw and not flags&128
original_header=header((ROOT/"data_assets_39").read_bytes())
assert original_header[5]&63 in (2,3), "Original bundle metadata is not LZ4; inspect before exporting"
meta_start=hp+20
if version>=7: meta_start=(meta_start+15)&~15
data_start=meta_start+raw
if flags&512: data_start=(data_start+15)&~15
info=template[meta_start:meta_start+raw]
count=struct.unpack_from(">I",info,16)[0]
blocks=[struct.unpack_from(">IIH",info,20+10*i) for i in range(count)]
assert all(a==b and c&63==0 for a,b,c in blocks)
assert sum(a for a,b,c in blocks)==len(template)-data_start
layout={"header":hp,"metaStart":meta_start,"dataStart":data_start,"flags":flags,"codec":original_header[5]&63,"blocks":[a for a,b,c in blocks]}

(OUT/"v6-dual-battle.bin").write_bytes(template)
(OUT/"v6-dual-progression.bin").write_bytes(p)
(OUT/"v6-dual.json").write_text(json.dumps({"slots":slots,"layout":layout}))
# Verify the template preserves all original object identities and container bytes.
before={o.path_id:o for o in UnityPy.load(str(ROOT/"data_assets_39")).objects}
after={o.path_id:o for o in UnityPy.load(template).objects}
assert before.keys()==after.keys()
changed={named(env,"TextAsset",m["slot"])[0].path_id for m in slots.values()}
assert len(changed)==4
for pid,obj in before.items():
    if pid not in changed: assert obj.get_raw_data()==after[pid].get_raw_data()
print("Verified dual template and both progression lists")

# Dual-faction Inzanity: reuse the same two faction decks in both perspectives.
env=UnityPy.load(str(ROOT/"data_assets_39"))
slots={}
for key,name in {"plantNode":"Plant Environment Test Node","zombieNode":"Zombie Environment Test Node","plantPlayerDeck":"Plant Environment Test Deck","plantOpponentDeck":"Zombie Test Deck","zombiePlayerDeck":"Zombie Environment Test Deck","zombieOpponentDeck":"Plant Test deck"}.items():
        obj,t=named(env,"TextAsset",name)
        marker=f"PVZH_DUAL_{key}:".encode()
        pad=marker+b" "*(SIZE-len(marker))
        t["m_Script"]=pad.decode()
        obj.save_typetree(t)
        slots[key]={"slot":name,"marker":marker.decode(),"capacity":SIZE}
template=save(env)
for m in slots.values():
    pad=m["marker"].encode().ljust(SIZE,b" ")
    assert template.count(pad)==1
    m["offset"]=template.index(pad)
prog=UnityPy.load(str(ROOT/"plant_1"))
for f,(progression,_) in SLOTS.items():
    obj,t=named(prog,"MonoBehaviour",progression)
    target=slots[("plant" if f==0 else "zombie")+"Node"]["slot"]
    t["Nodes"]=[{"NodeId":target} for _ in t["Nodes"]]
    obj.save_typetree(t)
p=next(iter(prog.files.values())).save(packer="original")
for f,(progression,_) in SLOTS.items():
    _,t=named(UnityPy.load(p),"MonoBehaviour",progression)
    assert len(t["Nodes"])==131 and all(n["NodeId"]==slots[("plant" if f==0 else "zombie")+"Node"]["slot"] for n in t["Nodes"])
# Determine the uncompressed UnityFS layout from the actual generated header.
import struct
def header(data):
    pos=data.index(b"\x00")+1
    version=struct.unpack_from(">I",data,pos)[0]; pos+=4
    for _ in range(2): pos=data.index(b"\x00",pos)+1
    size,compressed,raw,flags=struct.unpack_from(">QIII",data,pos)
    return pos,version,size,compressed,raw,flags
hp,version,total,compressed,raw,flags=header(template)
assert flags & 63 == 0 and compressed==raw and not flags&128
original_header=header((ROOT/"data_assets_39").read_bytes())
assert original_header[5]&63 in (2,3), "Original bundle metadata is not LZ4; inspect before exporting"
meta_start=hp+20
if version>=7: meta_start=(meta_start+15)&~15
data_start=meta_start+raw
if flags&512: data_start=(data_start+15)&~15
info=template[meta_start:meta_start+raw]
count=struct.unpack_from(">I",info,16)[0]
blocks=[struct.unpack_from(">IIH",info,20+10*i) for i in range(count)]
assert all(a==b and c&63==0 for a,b,c in blocks)
assert sum(a for a,b,c in blocks)==len(template)-data_start
layout={"header":hp,"metaStart":meta_start,"dataStart":data_start,"flags":flags,"codec":original_header[5]&63,"blocks":[a for a,b,c in blocks]}

(OUT/"v7-dual-battle.bin").write_bytes(template)
(OUT/"v7-dual-progression.bin").write_bytes(p)
(OUT/"v7-dual.json").write_text(json.dumps({"slots":slots,"layout":layout}))
# Verify the template preserves all original object identities and container bytes.
before={o.path_id:o for o in UnityPy.load(str(ROOT/"data_assets_39")).objects}
after={o.path_id:o for o in UnityPy.load(template).objects}
assert before.keys()==after.keys()
changed={named(env,"TextAsset",m["slot"])[0].path_id for m in slots.values()}
assert len(changed)==6
for pid,obj in before.items():
    if pid not in changed: assert obj.get_raw_data()==after[pid].get_raw_data()
print("Verified dual template and both progression lists")

# Collect real original modifier templates and reference counts for the extra test decks.
from collections import Counter
refs=Counter()
modifiers=[]
terrain=Counter()
for o in UnityPy.load(str(ROOT/"data_assets_39")).objects:
    if o.type.name!="TextAsset": continue
    try:
        t=o.read_typetree(); b=json.loads(t["m_Script"])
    except Exception: continue
    if not isinstance(b,dict): continue
    for role in ("PlayerConfig","OpponentConfig"):
        if isinstance(b.get(role),dict): refs[b[role].get("DeckId","")]+=1
    if not isinstance(b.get("BoardConfig"),dict): continue
    board=b["BoardConfig"]
    terrain[tuple(l["LaneType"] for l in board.get("LaneEntries",[]))]+=1
    if board.get("BoardAbilities") or b.get("GameEvents"):
        modifiers.append({"id":b.get("Id"),"faction":b.get("PlayerConfig",{}).get("Parameters",{}).get("Faction"),"abilities":board.get("BoardAbilities",[]),"events":b.get("GameEvents",[])})
(OUT/"original-modifiers.json").write_text(json.dumps(modifiers))
(OUT/"original-terrain.json").write_text(json.dumps([{"lanes":list(k),"count":v} for k,v in terrain.items()]))
print("Test deck reference counts", {k:refs[k] for k in ("Plant Test deck","Zombie Test Deck","Plant Environment Test Deck","Zombie Environment Test Deck")})
