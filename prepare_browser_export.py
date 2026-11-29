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
    slot="CUSTOM_BATTLE_001"
    env=UnityPy.load(str(ROOT/"data_assets_39"))
    registrations={}
    obj,tree=duplicate_asset(env,old_slot,slot,registrations)
    original=json.loads(tree["m_Script"])
    original["Id"]=slot
    tree["m_Name"]=slot
    placeholder=MARKER+b" "*(SIZE-len(MARKER))
    tree["m_Script"]=placeholder.decode("ascii")
    obj.save_typetree(tree)
    deck_slots=[]
    for role,old_deck in (("PLAYER","Deck_NightCap_R2"),("OPPONENT","Deck_Brainfreeze_R2")):
        deck_id=f"CUSTOM_DECK_{role}"
        dobj,dtree=duplicate_asset(env,old_deck,deck_id,registrations)
        deck_original=json.loads(dtree["m_Script"])
        assert "MainDeckCardIds" in deck_original
        dtree["m_Name"]=deck_id
        marker=("PVZH_CUSTOM_DECK_"+role+":").encode()
        pad=marker+b" "*(SIZE-len(marker))
        dtree["m_Script"]=pad.decode()
        dobj.save_typetree(dtree)
        deck_slots.append((role,deck_id,marker,pad))
    for bundle in env.objects:
        if bundle.path_id in registrations:
            bt=registrations[bundle.path_id]
            bt["m_Container"].sort(key=lambda x:x[0])
            bundle.save_typetree(bt)
    template=save(env)
    decks={}
    for role,deck_id,marker,pad in deck_slots:
        assert template.count(pad)==1
        decks[role.lower()]={"offset":template.index(pad),"capacity":SIZE,"slot":deck_id,"marker":marker.decode()}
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
    (OUT/f"v4-{faction}-battle.bin").write_bytes(template)
    (OUT/f"v4-{faction}-progression.bin").write_bytes(p)
    (OUT/f"v4-{faction}.json").write_text(json.dumps({"offset":offset,"capacity":SIZE,"slot":slot,"marker":MARKER.decode(),"decks":decks,"layout":layout}))
    # Simulate browser replacement: UTF-8 JSON plus ASCII whitespace.
    original["PlayerConfig"]["Parameters"]["InitialHealth"]=37
    payload=json.dumps(original,ensure_ascii=False,separators=(",",":")).encode()
    patched=template[:offset]+payload.ljust(SIZE,b" ")+template[offset+SIZE:]
    for role,meta in decks.items():
        d={"DeckName":"","MainDeckCardIds":[1,2,3],"SuperpowerOverrideCardIds":[]}
        start=meta["offset"]
        patched=patched[:start]+json.dumps(d).encode().ljust(SIZE,b" ")+patched[start+SIZE:]
    for role,meta in decks.items():
        _,dcheck=named(UnityPy.load(patched),"TextAsset",meta["slot"])
        assert json.loads(dcheck["m_Script"])["MainDeckCardIds"]==[1,2,3]
    _,check=named(UnityPy.load(patched),"TextAsset",slot)
    assert json.loads(check["m_Script"])==original
    for obj in UnityPy.load(patched).objects:
        if obj.type.name=="AssetBundle":
            entries=obj.read_typetree()["m_Container"]
            assert len(entries)==2406
            assert all(a[0]<=b[0] for a,b in zip(entries,entries[1:]))
            for name in ("custom_battle_001","custom_deck_player","custom_deck_opponent"):
                assert any(name in e[0].lower() for e in entries),name
    original_env=UnityPy.load(str(ROOT/"data_assets_39"))
    exported_env=UnityPy.load(patched)
    original_objects={o.path_id:o for o in original_env.objects}
    exported_objects={o.path_id:o for o in exported_env.objects}
    assert set(original_objects)<=set(exported_objects)
    assert len(exported_objects)==len(original_objects)+3
    for pid,o in original_objects.items():
        if o.type.name!="AssetBundle":
            assert o.get_raw_data()==exported_objects[pid].get_raw_data(),f"Original object changed: {pid}"
    print("Verified all original objects preserved; added three assets",faction,len(template),offset)
