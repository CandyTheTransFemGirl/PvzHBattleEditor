import copy,json,pathlib,zipfile,UnityPy
from editor_server import named,SLOTS,ROOT
# Use the exact append/register implementation, without executing the browser template builder.
source=(ROOT/"prepare_browser_export.py").read_text()
exec(source[:source.index("for faction,(progression,old_slot) in SLOTS.items():")])
out=ROOT/"diagnostics"/"retest-v2"
out.mkdir(parents=True,exist_ok=True)
def pack(env): return next(iter(env.files.values())).save(packer="original")
def write(name,files):
    # Include pristine copies of any unmodified bundles to prevent carryover between tests.
    complete={k:files.get(k,(ROOT/k).read_bytes()) for k in ("plant_1","data_assets_39","en_14")}
    with zipfile.ZipFile(out/(name+".zip"),"w",zipfile.ZIP_DEFLATED) as z:
        for k,v in complete.items(): z.writestr(k,v)
    with zipfile.ZipFile(out/(name+".zip")) as z:
        assert z.testzip() is None
        assert set(z.namelist())==set(complete)
for f,(progression,old) in SLOTS.items():
    side="PLAY-AS-PLANTS" if f==0 else "PLAY-AS-ZOMBIES"
    # First: change only the progression, using a known vanilla node.
    def redirect(target):
        env=UnityPy.load(str(ROOT/"plant_1"))
        obj,t=named(env,"MonoBehaviour",progression)
        t["Nodes"]=[{"NodeId":target} for _ in t["Nodes"]]
        obj.save_typetree(t)
        result=pack(env)
        _,check=named(UnityPy.load(result),"MonoBehaviour",progression)
        assert len(check["Nodes"])==131 and all(n["NodeId"]==target for n in check["Nodes"])
        return result
    write(side+"-01-vanilla-redirect",{"plant_1":redirect(old)})
    # Second: append a clone using a native-style identifier. No custom deck or padding.
    env=UnityPy.load(str(ROOT/"data_assets_39"))
    regs={}
    slot="Patrol_Node_Custom_01"
    obj,t=duplicate_asset(env,old,slot,regs)
    b=json.loads(t["m_Script"])
    assert b["PlayerConfig"]["Parameters"]["Faction"]==f
    assert b["OpponentConfig"]["Parameters"]["Faction"]==1-f
    b["Id"]=slot
    for role in ("PlayerConfig","OpponentConfig"):
        b[role]["Parameters"]["InitialHealth"]=21
    t["m_Script"]=json.dumps(b,separators=(",",":"))
    obj.save_typetree(t)
    for o in env.objects:
        if o.path_id in regs:
            reg=regs[o.path_id]
            reg["m_Container"].sort(key=lambda x:x[0])
            o.save_typetree(reg)
    result=pack(env)
    check=UnityPy.load(result)
    _,t=named(check,"TextAsset",slot)
    assert json.loads(t["m_Script"])==b
    for o in check.objects:
        if o.type.name=="AssetBundle":
            entries=o.read_typetree()["m_Container"]
            assert len(entries)==2404
            assert any(slot.lower() in x[0] for x in entries)
    write(side+"-04-new-clone-21hp",{"plant_1":redirect(slot),"data_assets_39":result})
    # Third: keep a known ID and change only a tiny numeric value, no registration changes.
    env=UnityPy.load(str(ROOT/"data_assets_39"))
    obj,t=named(env,"TextAsset",old)
    b=json.loads(t["m_Script"])
    for role in ("PlayerConfig","OpponentConfig"):
        b[role]["Parameters"]["InitialHealth"]=25
    t["m_Script"]=json.dumps(b,separators=(",",":"))
    obj.save_typetree(t)
    result=pack(env)
    _,t=named(UnityPy.load(result),"TextAsset",old)
    assert json.loads(t["m_Script"])==b
    write(side+"-05-existing-node-25hp",{"plant_1":redirect(old),"data_assets_39":result})
    print("Verified",side)

    # Isolate internal ID lookup from Unity asset filename lookup.
    # This is a diagnostic only: existing node path is deliberately retained.
    env=UnityPy.load(str(ROOT/"data_assets_39"))
    obj,t=named(env,"TextAsset",old)
    b=json.loads(t["m_Script"])
    b["Id"]=slot
    for role in ("PlayerConfig","OpponentConfig"):
        b[role]["Parameters"]["InitialHealth"]=22
    t["m_Script"]=json.dumps(b,separators=(",",":"))
    obj.save_typetree(t)
    result=pack(env)
    _,check=named(UnityPy.load(result),"TextAsset",old)
    assert json.loads(check["m_Script"])==b
    write(side+"-06-custom-id-original-path-22hp",{"plant_1":redirect(slot),"data_assets_39":result})
    # Second control: custom asset path, but original internal ID; do not change progression.
    # Retain the original object; compare whether the appended alias is ever discovered.
    # No replacement is used in the eventual editor; test 06 isolates ID lookup only.

    # New ID with matching English localization, preserving the original rows.
    env=UnityPy.load(str(ROOT/"data_assets_39"))
    regs={}
    obj,t=duplicate_asset(env,old,slot,regs)
    b=json.loads(t["m_Script"])
    b["Id"]=slot
    for role in ("PlayerConfig","OpponentConfig"):
        b[role]["Parameters"]["InitialHealth"]=23
    prefix="Node_"+slot
    b["PreGameConfig"]["Name"]=prefix+":Name"
    b["PreGameConfig"]["Description"]=prefix+":Description"
    t["m_Script"]=json.dumps(b,separators=(",",":"))
    obj.save_typetree(t)
    for o in env.objects:
        if o.path_id in regs:
            reg=regs[o.path_id]
            reg["m_Container"].sort(key=lambda x:x[0])
            o.save_typetree(reg)
    result=pack(env)
    _,check=named(UnityPy.load(result),"TextAsset",slot)
    assert json.loads(check["m_Script"])==b
    loc=UnityPy.load(str(ROOT/"en_14"))
    lo,lt=named(loc,"TextAsset","LocalizedStrings")
    original_script=lt["m_Script"]
    assert prefix+":Name," not in original_script
    sep="\r\n" if "\r\n" in original_script else "\n"
    lt["m_Script"]=original_script+("" if original_script.endswith("\n") else sep)+prefix+":Name,Custom Battle 23 HP"+sep+prefix+":Description,Custom battle test"+sep
    lo.save_typetree(lt)
    localized=pack(loc)
    _,lc=named(UnityPy.load(localized),"TextAsset","LocalizedStrings")
    assert lc["m_Script"]==lt["m_Script"]
    assert lc["m_Script"].startswith(original_script)
    write(side+"-07-localized-custom-23hp",{"plant_1":redirect(slot),"data_assets_39":result,"en_14":localized})

    # Existing developer-test ID: verify it is absent from all supplied progression lists.
    target="Plant Environment Test Node" if f==0 else "Zombie Environment Test Node"
    for filename in ("plant_1","zombie_config_progression_1"):
        for o in UnityPy.load(str(ROOT/filename)).objects:
            if o.type.name=="MonoBehaviour":
                assert target not in json.dumps(o.read_typetree()),target
    env=UnityPy.load(str(ROOT/"data_assets_39"))
    _,vanilla=named(env,"TextAsset",old)
    obj,t=named(env,"TextAsset",target)
    b=json.loads(vanilla["m_Script"])
    b["Id"]=target
    for role in ("PlayerConfig","OpponentConfig"):
        b[role]["Parameters"]["InitialHealth"]=24
    t["m_Script"]=json.dumps(b,separators=(",",":"))
    obj.save_typetree(t)
    result=pack(env)
    _,check=named(UnityPy.load(result),"TextAsset",target)
    assert json.loads(check["m_Script"])==b
    write(side+"-08-unused-test-id-24hp",{"plant_1":redirect(target),"data_assets_39":result})
