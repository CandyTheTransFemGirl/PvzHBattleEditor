from pathlib import Path
p=Path("android-app/app/src/main/assets/index.html")
s=p.read_text()
# Native bridge is only injected into the bundled copy, not the website.
bridge="""<style>
body { padding-bottom: 20px !important; }
button { min-height: 48px; }
#inzanity-panel label:has(input[type=checkbox]) { display:flex; align-items:center; gap:12px; margin:12px 0; min-height:48px; }
#inzanity-panel input[type=checkbox] { flex:0 0 24px; width:24px; height:24px; margin:0; }
#android-status { overflow-wrap:anywhere; }
</style><script>
window.androidInstallResult=message=>{const e=document.getElementById('android-status');if(e)e.textContent=message;};
let lastNativeZip=null;
async function nativeZip(blob,name){
 const reader=new FileReader();reader.onload=()=>{lastNativeZip=reader.result.split(',')[1];AndroidEditor.saveZip(name,lastNativeZip);};reader.readAsDataURL(blob);
}
document.addEventListener('DOMContentLoaded',()=>{
 const panel=document.createElement('section');panel.innerHTML='<h3>Android installation</h3><button id="pick-assets">Select data_assets_39</button> <button id="pick-progression">Select plant_1</button> <button id="install-last">Install last generated ZIP</button><p id="android-status">Generate a ZIP first. Select each original bundle separately.</p>';
 document.body.prepend(panel);
 document.getElementById('pick-assets').onclick=()=>AndroidEditor.chooseFile('data_assets_39');
 document.getElementById('pick-progression').onclick=()=>AndroidEditor.chooseFile('plant_1');
 document.getElementById('install-last').onclick=()=>lastNativeZip?AndroidEditor.installZip(lastNativeZip):window.androidInstallResult('Generate a ZIP first.');
 const click=HTMLAnchorElement.prototype.click;
 HTMLAnchorElement.prototype.click=function(){if(this.download&&this.download.endsWith('.zip')&&this.href.startsWith('blob:')){fetch(this.href).then(r=>r.blob()).then(b=>nativeZip(b,this.download)).catch(e=>window.androidInstallResult(String(e)));return;}return click.call(this);};
});
</script>"""
assert '</script>' in s, 'Editor script missing'
if '</body>' in s:
    s=s.replace('</body>',bridge+'</body>',1)
else:
    s=s.replace('</html>',bridge+'</html>',1) if '</html>' in s else s.rstrip()+'\n'+bridge+'\n'
p.write_text(s)
print('Native bridge injected successfully')
