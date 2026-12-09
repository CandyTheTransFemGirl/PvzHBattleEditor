import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
const src=fs.readFileSync('simulator.js','utf8');
const boot=src.lastIndexOf('(async()=>{try{let [c,n,m,d,o,w,h]');
assert.ok(boot>0,'Locate browser initialization');
const elements=new Map();
const context=vm.createContext({console,window:{addEventListener(){}},document:{getElementById(id){if(!elements.has(id))elements.set(id,{});return elements.get(id)}},setTimeout(){},clearTimeout(){},structuredClone,assert,cardData:JSON.parse(fs.readFileSync('data/unity-cards/0000_TextAsset.embedded.json'))[0],catalogData:JSON.parse(fs.readFileSync('card-guids.json')).byGuid});
vm.runInContext(src.slice(0,boot),context,{filename:'simulator.js'});
vm.runInContext(`
native=cardData;catalog=catalogData;aiThinking=true;
const findCard=name=>Number(Object.keys(native).find(id=>card(id).name.toLowerCase()===name.toLowerCase()||native[id].prefabName===name));
const resetTest=()=>{S={turn:1,phase:0,limit:100,p:[0,1].map(f=>({hero:f?"CptBrainz":"Sunflower",controller:"ai",slot:0,hp:20,maxHP:20,hand:[],handMods:[],deck:[],powers:[],res:1,max:10})),lanes:[0,1,2].map(type=>({type,u:[[],[]]})),boardEffects:[],log:[],turnLog:[],turnLogTurn:1,disableBlockMeters:true}};
const put=(name,f,l)=>{let id=findCard(name);assert.ok(Number.isFinite(id),name);let u=unit(id);S.lanes[l].u[f].push(u);return u};
resetTest();
let pec=put("Pecanolith",0,0),nut=put("Health Nut",0,1);syncAuras();assert.equal(combatAttack(pec),pec.h);assert.equal(combatAttack(nut),nut.h);
let other=put("Binary Stars",1,1);syncAuras();assert.equal(combatAttack(other),other.h);S.lanes[0].u[0]=[];syncAuras();assert.equal(combatAttack(other),other.a);assert.equal(combatAttack(nut),nut.h);
assert.equal(damageMultiplier(ref(1,1,other)),2);S.lanes[1].u[1]=[];syncAuras();assert.equal(damageMultiplier(ref(1,-1)),1);
resetTest();let sneeze=put("Sneezing Zombie",1,1);syncAuras();assert.ok(playerAuraValues(0,"Unhealable").length);S.p[0].hp=10;applyEffect("HealEffectDescriptor",{HealAmount:4},ref(0,-1),{self:ref(0,-1)});assert.equal(S.p[0].hp,10);S.lanes[1].u[1]=[];applyEffect("HealEffectDescriptor",{HealAmount:4},ref(0,-1),{self:ref(0,-1)});assert.equal(S.p[0].hp,14);
resetTest();let spyris=put("Spyris",0,1);assert.ok(playerAuraValues(0,"GravestoneSpy").length);S.lanes[1].u[0]=[];assert.equal(playerAuraValues(0,"GravestoneSpy").length,0);
resetTest();let p=S.p[0];p.hand=[422,440,422];p.deck=[440,440,422];assert.equal(replaceOpeningCards(p,[0,0,1,2]),2);assert.equal(p.hand.length,3);assert.equal(p.deck.length,3);assert.equal(p.hand[0],440);assert.equal(p.hand[1],440);
p.hand=[422];p.deck=[440];openingMulligan(0,p,false);assert.equal(p.hand[0],422);
resetTest();S.p[0].hand=[422];let target=handEntities()[0];applyEffect("SetStatEffectDescriptor",{StatType:"Attack",Value:4,ModifyOperation:"Set"},target,{self:target});applyEffect("SetStatEffectDescriptor",{StatType:"Health",Value:4,ModifyOperation:"Set"},target,{self:target});assert.equal(card(422).a+handMeta(0)[0].a,4);assert.equal(card(422).h+handMeta(0)[0].h,4);

resetTest();put("Undying Pharaoh",1,1);damageHero(1,50,true);assert.equal(S.p[1].hp,1);S.lanes[1].u[1]=[];damageHero(1,1,true);assert.equal(S.p[1].hp,0);
resetTest();put("Wing-Nut",0,0);let z=put("Binary Stars",1,1);syncAuras();assert.ok(ability(z,"NoExtraAttacks"));S.lanes[0].u[0]=[];syncAuras();assert.ok(!ability(z,"NoExtraAttacks"));
resetTest();let pea=unit(450);S.lanes[1].u[0].push(pea);S.boardEffects=[{id:567,f:0}];syncAuras();assert.equal(pea.a,card(450).a+1);assert.equal(boardHandBuff(0,450).a,1);assert.equal(costFor(0,450),card(450).cost+1);S.boardEffects=[];syncAuras();assert.equal(pea.a,card(450).a);
resetTest();let count=0,defs=new Set(),kinds=new Set();
for(let id of Object.keys(native))for(let ent of effects(id)){
 let e=Object.fromEntries(ent.components.map(x=>[typename(x.$type),x.$data||{}]));if(!e.Continuous)continue;
 count++;defs.add(id);for(let k of Object.keys(e).filter(x=>x.endsWith("EffectDescriptor"))){kinds.add(k);assert.ok(["BuffEffectDescriptor","GrantAbilityEffectDescriptor","GrantTriggeredAbilityEffectDescriptor","ModifySunCostEffectDescriptor"].includes(k),id+" unknown continuous descriptor "+k)}
 // Exercise every native predicate with real refs; unknown queries must throw rather than silently pass.
 resetTest();let c=card(id),f=c.side??0,self;if(c.keys.includes("BoardAbility")){S.boardEffects.push({id:Number(id),f});self=boardRefs()[0]}else if(c.keys.includes("Environment")){S.lanes[1].env={id:Number(id),f};self={kind:"env",id:Number(id),f,l:1}}else{let u=unit(id);S.lanes[1].u[f].push(u);self=ref(f,1,u)}
 for(let side of [0,1]){S.p[side].hand=[450,422,440,227];for(let l of [0,2])S.lanes[l].u[side].push(unit(side?227:450))}
 for(let target of [...entities(),...handEntities(),...S.lanes.map((_,l)=>({kind:"lane",l,f}))]){let ctx={self,target,source:self};query(e.SelfEntityFilter?.Query,self,ctx);query(e.PrimaryTargetFilter.Query,target,ctx)}
 syncAuras();for(let side of [0,1])for(let id of S.p[side].hand){costFor(side,id);boardHandBuff(side,id)}
}
assert.equal(count,57);assert.equal(defs.size,52);assert.equal(kinds.size,4);console.log("PASS: all "+count+" continuous definitions across "+defs.size+" cards and board abilities audited; predicate smoke checks and consumer regressions");


resetTest();let ivy=put("Poison Ivy",0,1);syncAuras();assert.equal(ivy.a,card(ivy.id).a+4);let blocker=unit(227);S.lanes[1].u[1].push(blocker);syncAuras();assert.equal(ivy.a,card(ivy.id).a);S.lanes[1].u[1]=[];syncAuras();assert.equal(ivy.a,card(ivy.id).a+4);
resetTest();let plantern=put("Plantern",0,1);syncAuras();assert.equal(plantern.a,card(plantern.id).a);S.lanes[1].env={id:399,f:0};syncAuras();assert.equal(plantern.a,card(plantern.id).a+1);assert.ok(ability(plantern,"Truestrike"));assert.ok(plantern.auraTriggers.some(g=>g.g===562));delete S.lanes[1].env;syncAuras();assert.equal(plantern.a,card(plantern.id).a);assert.ok(!ability(plantern,"Truestrike"));assert.equal(plantern.auraTriggers.length,0);
resetTest();let guardian=put("Umbrella Leaf",0,1),protectedPlant=unit(450);S.lanes[0].u[0].push(protectedPlant);syncAuras();assert.ok(ability(protectedPlant,"Untrickable"));S.lanes[1].u[0]=[];syncAuras();assert.ok(!ability(protectedPlant,"Untrickable"));
resetTest();let teacher=put("Zombology Teacher",1,1);let trick=Object.keys(native).map(card).find(c=>c.side===1&&playableTrick(c)&&c.cost>=2&&!c.keys.includes("Superpower"));assert.ok(trick);assert.equal(costFor(1,trick.id),trick.cost-1);S.lanes[1].u[1]=[];assert.equal(costFor(1,trick.id),trick.cost);
resetTest();S.lanes[1].env={id:539,f:1};assert.ok(continuousGrantValues({kind:"lane",f:1,l:1},"Graveyard").length);assert.equal(continuousGrantValues({kind:"lane",f:1,l:0},"Graveyard").length,0);delete S.lanes[1].env;assert.equal(continuousGrantValues({kind:"lane",f:1,l:1},"Graveyard").length,0);
resetTest();let binary=put("Binary Stars",1,1);syncAuras();assert.equal(aiLanePressure(1,1).out,combatAttack(binary)*2);
console.log("PASS: conditional aura transitions, environment grants, adjacent protection, dynamic discounts, Graveyard lane permissions, AI damage forecasts");
console.log("PASS: health attacks, aura removal, damage multipliers, healing immunity, gravestone visibility, mulligans, hand stats");
`,context);
