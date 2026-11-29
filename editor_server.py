"""Local Battle Editor server: pip install UnityPy; python editor_server.py"""
import argparse
import copy
import io
import json
import pathlib
import re
import zipfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import UnityPy

ROOT = pathlib.Path(__file__).resolve().parent
SLOTS = {0: ("Campaign_Plant_RandomBattles", "Patrol_Node_BrainFreeze_01"),
         1: ("Campaign_Zombie_RandomBattles", "Patrol_Node_Nightcap_02")}

def named(env, kind, name):
    matches = []
    for obj in env.objects:
        if obj.type.name != kind:
            continue
        tree = obj.read_typetree()
        if tree.get("m_Name") == name:
            matches.append((obj, tree))
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one {name}, found {len(matches)}")
    return matches[0]

def bundle_bytes(env):
    if len(env.files) != 1:
        raise ValueError("Expected a single original bundle")
    return next(iter(env.files.values())).save(packer="original")

def build(name, battle):
    if not isinstance(name, str) or not name.strip() or len(name)>100:
        raise ValueError("Enter a battle name of 1–100 characters")
    if not isinstance(battle, dict) or not all(k in battle for k in ("PlayerConfig","OpponentConfig","BoardConfig")):
        raise ValueError("Select a battle, not a deck")
    faction = battle["PlayerConfig"]["Parameters"]["Faction"]
    if type(faction) is not int or faction not in SLOTS:
        raise ValueError("Player faction must be Plants or Zombies")
    progression, slot = SLOTS[faction]
    battle = copy.deepcopy(battle)
    battle["Id"] = slot
    env = UnityPy.load(str(ROOT/"data_assets_39"))
    obj, tree = named(env,"TextAsset",slot)
    original = json.loads(tree["m_Script"])
    if original.get("Id") != slot:
        raise ValueError("Original slot identifier mismatch")
    tree["m_Script"] = json.dumps(battle, ensure_ascii=True, separators=(",",":"))
    obj.save_typetree(tree)
    data = bundle_bytes(env)
    prog = UnityPy.load(str(ROOT/"plant_1"))
    obj, tree = named(prog,"MonoBehaviour",progression)
    tree["Nodes"] = [{"NodeId":slot}]
    obj.save_typetree(tree)
    progression_data = bundle_bytes(prog)
    # Reopen exported bundles before returning them.
    _, check = named(UnityPy.load(data),"TextAsset",slot)
    if json.loads(check["m_Script"]) != battle:
        raise ValueError("Battle roundtrip verification failed")
    _, check = named(UnityPy.load(progression_data),"MonoBehaviour",progression)
    if check["Nodes"] != [{"NodeId":slot}]:
        raise ValueError("Progression roundtrip verification failed")
    safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name.strip()).strip(". ") or "Custom Battle"
    out = io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("data_assets_39",data)
        z.writestr("plant_1",progression_data)
    return safe+".zip",out.getvalue()

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,directory=str(ROOT),**kwargs)
    def do_POST(self):
        if self.path != "/api/custom-battle":
            self.send_error(404)
            return
        try:
            length=int(self.headers.get("Content-Length","0"))
            if not 0<length<=5_000_000:
                raise ValueError("Invalid request size")
            request=json.loads(self.rfile.read(length))
            filename, data=build(request["name"],request["battle"])
            self.send_response(200)
            self.send_header("Content-Type","application/zip")
            self.send_header("Content-Length",str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except Exception as e:
            msg=json.dumps({"error":str(e)}).encode()
            self.send_response(400)
            self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(msg)))
            self.end_headers()
            self.wfile.write(msg)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=8765)
    args=parser.parse_args()
    print(f"Open http://127.0.0.1:{args.port}/")
    ThreadingHTTPServer(("127.0.0.1",args.port),Handler).serve_forever()
