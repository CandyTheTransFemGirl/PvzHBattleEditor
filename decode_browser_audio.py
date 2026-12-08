import json, pathlib, struct, subprocess, tempfile, shutil, hashlib
from concurrent.futures import ThreadPoolExecutor
root=pathlib.Path("data/decoded-ui-audio-recipes")
out=pathlib.Path("data/browser-audio")
out.mkdir(parents=True,exist_ok=True)
bundles=["ftue_streaming_banks_1","streaming_banks_1","global_data_1","global_gameplay_1","global_menu_1","global_persistent_1","init_1"]
rows=[]; banks=[]; jobs=[]
with tempfile.TemporaryDirectory() as temp:
    tmp=pathlib.Path(temp)
    for bundle in bundles:
        base=root/bundle
        for item in json.loads((base/"manifest.json").read_text()):
            if not item.get("payload"): continue
            src=base/item["payload"]
            if not src.exists():
                rows.append({"bundle":bundle,"name":item["name"],"error":"missing extracted payload"}); continue
            if src.suffix==".wem":
                jobs.append((bundle,pathlib.Path(item["name"]).stem,src))
            elif src.suffix==".bnk":
                data=src.read_bytes(); chunks={}; pos=0
                while pos+8<=len(data):
                    tag,size=struct.unpack_from("<4sI",data,pos); pos+=8
                    if pos+size>len(data): break
                    chunks[tag]=data[pos:pos+size]; pos+=size
                report={"bundle":bundle,"name":item["name"],"chunks":{k.decode("ascii",errors="replace"):len(v) for k,v in chunks.items()},"embedded_ids":[]}
                idx=chunks.get(b"DIDX",b""); payload=chunks.get(b"DATA",b"")
                for i in range(0,len(idx)-11,12):
                    mid,offset,size=struct.unpack_from("<III",idx,i)
                    if offset+size>len(payload): continue
                    path=tmp/(bundle+"_"+str(mid)+".wem"); path.write_bytes(payload[offset:offset+size])
                    jobs.append((bundle,str(mid),path)); report["embedded_ids"].append(mid)
                banks.append(report)
    def convert(job):
        bundle,mid,src=job
        dest=out/bundle/(mid+".ogg"); dest.parent.mkdir(parents=True,exist_ok=True)
        wav=tmp/(bundle+"_"+mid+".wav")
        row={"bundle":bundle,"id":mid,"source_bytes":src.stat().st_size}
        try:
            meta=subprocess.run(["vgmstream-cli","-m",str(src)],capture_output=True,text=True,timeout=30)
            row["decoder_metadata"]=meta.stdout[:4000]
            subprocess.run(["vgmstream-cli","-i","-o",str(wav),str(src)],capture_output=True,check=True,timeout=120)
            subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-i",str(wav),"-c:a","libvorbis","-q:a","5",str(dest)],capture_output=True,check=True,timeout=120)
            probe=subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration:stream=sample_rate,channels","-of","json",str(dest)],text=True)
            row.update(json.loads(probe)); row["path"]=dest.relative_to(out).as_posix()
        except Exception as e:
            row["error"]=str(e)
            if getattr(e,"stderr",None): row["stderr"]=e.stderr.decode(errors="replace")[-1000:] if isinstance(e.stderr,bytes) else e.stderr[-1000:]
            dest.unlink(missing_ok=True)
        finally: wav.unlink(missing_ok=True)
        return row
    # De-duplicate within a bundle before writing.
    jobs=list({(b,i):(b,i,p) for b,i,p in jobs}.values())
    with ThreadPoolExecutor(max_workers=4) as pool: rows.extend(pool.map(convert,jobs))
report={"converted":sum("path" in r for r in rows),"failed":sum("error" in r for r in rows),"banks":banks,"audio":rows}
(out/"manifest.json").write_text(json.dumps(report,indent=2))
print("Converted",report["converted"],"Failed",report["failed"])
if not report["converted"]: raise SystemExit("No audio decoded")
