import json, pathlib, UnityPy
from editor_server import named, SLOTS, ROOT
OUT=ROOT/"data/browser-export"
OUT.mkdir(parents=True,exist_ok=True)
SIZE=1048576
MARKER=b"PVZH_BROWSER_BATTLE_SLOT_V1:"
def save(env):
    return next(iter(env.files.values())).save(packer="none")
def rename_container(env,old_slot,slot):
    # Rename the corresponding AssetBundle container key, retaining its original PPtr.
    renamed=0
    for bundle in env.objects:
        if bundle.type.name!="AssetBundle": continue
        bt=bundle.read_typetree()
        for entry in bt["m_Container"]:
            key=entry[0] if isinstance(entry,(list,tuple)) else entry["first"]
            if old_slot.lower() in key.lower():
                import re
                newkey=re.sub(re.escape(old_slot),slot.lower() if key==key.lower() else slot,key,flags=re.I)
                if isinstance(entry,(list,tuple)):
                    idx=bt["m_Container"].index(entry)
                    bt["m_Container"][idx]=(newkey,entry[1])
                else: entry["first"]=newkey
                renamed+=1
        bundle.save_typetree(bt)
    assert renamed>0, "No original container key found"

for faction,(progression,old_slot) in SLOTS.items():
    slot="CUSTOM_BATTLE_001"
    env=UnityPy.load(str(ROOT/"data_assets_39"))
    obj,tree=named(env,"TextAsset",old_slot)
    original=json.loads(tree["m_Script"])
    original["Id"]=slot
    tree["m_Name"]=slot
    rename_container(env,old_slot,slot)
    placeholder=MARKER+b" "*(SIZE-len(MARKER))
    tree["m_Script"]=placeholder.decode("ascii")
    obj.save_typetree(tree)
    deck_slots=[]
    for role,old_deck in (("PLAYER","Deck_NightCap_R2"),("OPPONENT","Deck_Brainfreeze_R2")):
        deck_id=f"CUSTOM_DECK_{role}"
        dobj,dtree=named(env,"TextAsset",old_deck)
        deck_original=json.loads(dtree["m_Script"])
        assert "MainDeckCardIds" in deck_original
        dtree["m_Name"]=deck_id
        rename_container(env,old_deck,deck_id)
        marker=("PVZH_CUSTOM_DECK_"+role+":").encode()
        pad=marker+b" "*(SIZE-len(marker))
        dtree["m_Script"]=pad.decode()
        dobj.save_typetree(dtree)
        deck_slots.append((role,deck_id,marker,pad))
    template=save(env)
    decks={}
    for role,deck_id,marker,pad in deck_slots:
        assert template.count(pad)==1
        decks[role.lower()]={"offset":template.index(pad),"capacity":SIZE,"slot":deck_id,"marker":marker.decode()}
    assert template.count(placeholder)==1, "Expected unique uncompressed slot"
    offset=template.index(placeholder)
    prog=UnityPy.load(str(ROOT/"plant_1"))
    obj,tree=named(prog,"MonoBehaviour",progression)
    tree["Nodes"]=[{"NodeId":slot}]
    obj.save_typetree(tree)
    p=save(prog)
    _,check=named(UnityPy.load(p),"MonoBehaviour",progression)
    assert check["Nodes"]==[{"NodeId":slot}]
    other=SLOTS[1-faction][0]
    _,before=named(UnityPy.load(str(ROOT/"plant_1")),"MonoBehaviour",other)
    _,after=named(UnityPy.load(p),"MonoBehaviour",other)
    assert before==after
    (OUT/f"v3-{faction}-battle.bin").write_bytes(template)
    (OUT/f"v3-{faction}-progression.bin").write_bytes(p)
    (OUT/f"v3-{faction}.json").write_text(json.dumps({"offset":offset,"capacity":SIZE,"slot":slot,"marker":MARKER.decode(),"decks":decks}))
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
    print("Verified browser template",faction,len(template),offset)
