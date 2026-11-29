import json, pathlib, UnityPy
from editor_server import named, SLOTS, ROOT
OUT=ROOT/"data/browser-export"
OUT.mkdir(parents=True,exist_ok=True)
SIZE=1048576
MARKER=b"PVZH_BROWSER_BATTLE_SLOT_V1:"
def save(env):
    return next(iter(env.files.values())).save(packer="none")
for faction,(progression,slot) in SLOTS.items():
    env=UnityPy.load(str(ROOT/"data_assets_39"))
    obj,tree=named(env,"TextAsset",slot)
    original=json.loads(tree["m_Script"])
    placeholder=MARKER+b" "*(SIZE-len(MARKER))
    tree["m_Script"]=placeholder.decode("ascii")
    obj.save_typetree(tree)
    template=save(env)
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
    (OUT/f"{faction}-battle.bin").write_bytes(template)
    (OUT/f"{faction}-progression.bin").write_bytes(p)
    (OUT/f"{faction}.json").write_text(json.dumps({"offset":offset,"capacity":SIZE,"slot":slot,"marker":MARKER.decode()}))
    # Simulate browser replacement: UTF-8 JSON plus ASCII whitespace.
    original["PlayerConfig"]["Parameters"]["InitialHealth"]=37
    payload=json.dumps(original,ensure_ascii=False,separators=(",",":")).encode()
    patched=template[:offset]+payload.ljust(SIZE,b" ")+template[offset+SIZE:]
    _,check=named(UnityPy.load(patched),"TextAsset",slot)
    assert json.loads(check["m_Script"])==original
    print("Verified browser template",faction,len(template),offset)
