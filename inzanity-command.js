/* Inzanity command mode — explicit overrides, no eval. */
const CommandInzanity=(()=>{
const norm=s=>String(s??'').toLowerCase().replace(/[^a-z0-9]/g,'');
const aliases={greenShadow:'Penelopea',solarFlare:'Sunflower',captainCombustible:'Scortchwood',rustbolt:'Cyborg',superBrainz:'CptBrainz',electricBoogaloo:'Disco',immorticia:'Witch',professorBrainstorm:'Professor',theSmash:'Gargantuar',chompzilla:'Chomper',grassKnuckles:'Grass_Knuckles'};
const fields={hp:'InitialHealth',herohealth:'InitialHealth',initialhealth:'InitialHealth',sun:'InitialSunCount',brains:'InitialSunCount',resources:'InitialSunCount',startingsun:'InitialSunCount',startingbrains:'InitialSunCount',initialsuncount:'InitialSunCount',draw:'NumCardsToDrawPerTurn',drawperturn:'NumCardsToDrawPerTurn',numcardstodrawperturn:'NumCardsToDrawPerTurn',initialcards:'InitialCardsToDrawFromDeck',initialcardstodrawfromdeck:'InitialCardsToDrawFromDeck',hand:'MaxHandSize',maxhandsize:'MaxHandSize',blockchance:'SuperBlockChance',superblockchance:'SuperBlockChance'};
const flags={disablesurprisephase:'DisableSurprisePhase',mustplayallplayablecards:'MustPlayAllPlayableCards',disabledynamicdifficulty:'DisableDynamicDifficulty',delayherointros:'DelayHeroIntros',enablereadysetplant:'EnableReadySetPlant',hidesurprisevisual:'HideSurpriseVisual'};
const factions=[new Set(['Guardian','Kabloom','Mega-Grow','Smarty','Solar']),new Set(['Beastly','Brainy','Crazy','Hearty','Sneaky'])];
function parse(raw,cat,opts,index,limits){
 const out={sides:[{},{}],global:{},flags:{},notes:[],unmatched:[]};
 const heroRows=[0,1].flatMap(side=>opts.heroes[String(side)].filter(h=>!h.startsWith('Empty')).map(id=>({side,id,names:[norm(id),...Object.entries(aliases).filter(([k,v])=>v===id).map(([k])=>norm(k))]})));
 const entries=Object.entries(cat);
 function cardIds(value){let n=norm(value);return entries.filter(([id,c])=>id===String(value).trim()||[c.internalName,c.cardId,c.localizedName].some(x=>x&&norm(x)===n)).map(([id])=>Number(id));}
 function bounded(v,min,max,label){let n=Number(v);if(!Number.isSafeInteger(n)||n<min||n>max)throw Error(label+' must be '+min+'–'+max+' (selected limits apply).');return n;}
 function filter(value){let s=value.trim(),m=s.match(/^(cost|strength|attack|health)\s*[:=]?\s*(\d+)$/i);if(!m)m=s.match(/^(\d+)\s+(cost|strength|attack|health)$/i)?.map((v,i,a)=>i===1?a[2]:i===2?a[1]:v);if(m){let key={cost:'Cost',strength:'Strength',attack:'Strength',health:'Health'}[m[1].toLowerCase()];return {stat:key,value:Number(m[2])};}let ids=cardIds(s);if(ids.length)return {ids};return {word:s};}
 for(let line of String(raw).split(/[\n;]+/).map(x=>x.trim()).filter(Boolean)){
  let side=null,m=line.match(/^(plants?|zombies?)\s+/i);if(m){side=/^plant/i.test(m[1])?0:1;line=line.slice(m[0].length);}
  let targets=side===null?[0,1]:[side];
  m=line.match(/^(?:hero\s*[:=]?\s*)?(.+)$/i);let hero=heroRows.find(h=>h.names.includes(norm(m[1]))&&(side===null||h.side===side));if(hero){out.sides[hero.side].hero=hero.id;continue;}
  m=line.match(/^([a-z ]+?)\s*[:=]?\s*(\d+)$/i);if(m&&fields[norm(m[1])]){let k=fields[norm(m[1])],cap=k==='InitialHealth'?limits.hp:k==='InitialSunCount'?limits.resources:k==='SuperBlockChance'?100:k==='MaxHandSize'?10:4;for(let f of targets)(out.sides[f].params??={})[k]=bounded(m[2],k==='InitialHealth'||k==='MaxHandSize'?1:0,cap,m[1]);continue;}
  m=line.match(/^deck\s*size\s*[:=]?\s*(\d+)$/i);if(m){for(let f of targets)out.sides[f].size=bounded(m[1],1,limits.deck,'Deck size');continue;}
  m=line.match(/^(?:board\s*ability|boardability)\s*[:=]?\s*(.+)$/i);if(m){let ids=m[1].split(/[ ,]+/).map(Number);if(ids.some(id=>!String(cat[id]?.flags||'').includes('B')))throw Error('Unknown board ability: '+m[1]);out.global.abilities=[...new Set([...(out.global.abilities||[]),...ids])];continue;}
  m=line.match(/^(?:terrain\s*[:=]?\s*)?(ground|heights?|water)(?:\s+only)?$/i);if(m){out.global.terrain=/water/i.test(m[1])?2:/height/i.test(m[1])?0:1;continue;}
  m=line.match(/^(?:background|board)\s*[:=]\s*(.+)$/i);if(m){let name=(opts.choices.PlantsBoardName||[]).find(x=>norm(x)===norm(m[1])&&(opts.choices.ZombiesBoardName||[]).includes(x));if(!name)throw Error('Unknown common board background '+m[1]);out.global.background=name;continue;}
  m=line.match(/^([a-z]+)\s*[:=]\s*(true|false)$/i);if(m&&flags[norm(m[1])]){out.flags[flags[norm(m[1])]]=m[2].toLowerCase()==='true';continue;}
  m=line.match(/^(?:guid|guuid|card)\s*[:=]?\s*(.+)$/i);if(m){let ids=cardIds(m[1]);if(!ids.length)throw Error('Unknown card identifier: '+m[1]);for(let id of ids){let f=factions.findIndex(x=>x.has(cat[id]?.stats?.Class));if(f<0)throw Error('Not a playable faction card: '+id+' (board abilities use BoardAbility)');if(side!==null&&side!==f)throw Error('Card '+id+' belongs to the other faction');(out.sides[f].required??=[]).push(id);}continue;}
  m=line.match(/^(?:deck|tribe|trait|ability|component|rarity|class)\s*[:=]\s*(.+)$/i);let q=filter(m?m[1]:line);
  let isMatch=entries.some(([id,c])=>matches(id,c,index[id],q));
  if(!isMatch&&!m){out.unmatched.push(line);continue;}
  for(let f of targets)(out.sides[f].filters??=[]).push({...q,explicit:side!==null||!!m});
 }
 return out;
}
function matches(id,c,meta,q){if(q.ids)return q.ids.includes(Number(id));if(q.stat)return c.stats?.[q.stat]!==null&&c.stats?.[q.stat]!==undefined&&Number(c.stats[q.stat])===q.value;let v=norm(q.word);if(!v)return false;let variants=[v,v.replace(/s$/,''),v==='amphibious'?'aquatic':v];let strings=[c.localizedName,c.cardId,c.internalName,c.stats?.Type,c.stats?.Class,c.stats?.Rarity,c.stats?.Description,c.stats?.Set,...(meta?.types||[]).map(x=>x.split('.').pop()),...(meta?.tags||[]),...(meta?.subtypes||[])];return strings.some(x=>variants.some(w=>w&&norm(x).includes(w)));}
function apply(g,cmd,cat,index,limits,rand){
 let b=g.battle;const pick=a=>a[Math.floor(rand()*a.length)];
 for(let [role,k] of [['player','PlayerConfig'],['opponent','OpponentConfig']]){
  let c=b[k],side=c.Parameters.Faction,s=cmd.sides[side],p=c.Parameters;
  if(s.hero){c.HeroSelection=0;c.HeroId=s.hero;if(role==='player')b.SkipHeroSelect=true;}
  Object.assign(p,s.params||{});
  if(s.hero||s.filters?.length||s.required?.length||s.size){
   let all=Object.entries(cat).filter(([id,x])=>factions[side].has(x.stats?.Class)&&index[id]?.usable!==false&&!index[id]?.isPower);
   let qs=s.filters||[],pool=all.filter(([id,x])=>qs.every(q=>matches(id,x,index[id],q)));
   if(!pool.length&&qs.length){pool=all.filter(([id,x])=>qs.some(q=>matches(id,x,index[id],q)));if(pool.length)cmd.notes.push((side?'Zombie':'Plant')+': combined filters had no intersection; using their union.');}
   if(!pool.length){if(qs.some(q=>q.explicit))throw Error('No matching '+(side?'Zombie':'Plant')+' cards for requested filters');pool=all;}
   let required=[...new Set(s.required||[])],n=s.size??Math.min(limits.deck,Math.max(required.length,g.decks[role]?.MainDeckCardIds.length||Math.min(40,limits.deck)));
   if(required.length>n)throw Error('Required cards exceed requested deck size');
   let ids=[...required];while(ids.length<n)ids.push(Number(pick(pool)[0]));
   for(let i=ids.length-1;i>0;i--){let j=Math.floor(rand()*(i+1));[ids[i],ids[j]]=[ids[j],ids[i]];}
   g.decks[role]={DeckName:'',MainDeckCardIds:ids,SuperpowerOverrideCardIds:g.decks[role]?.SuperpowerOverrideCardIds||[]};c.DeckId='CUSTOM_DECK_'+role.toUpperCase();
   p.InitialCardsToDrawFromDeck=Math.min(p.InitialCardsToDrawFromDeck,n);p.MulliganAtStartOfGame=p.InitialCardsToDrawFromDeck===4&&p.MulliganAtStartOfGame;
  }
 }
 Object.assign(b,cmd.flags);
 if(cmd.global.abilities){b.BoardConfig.BoardAbilities=cmd.global.abilities.slice();b.GameEvents=[];}
 if(cmd.global.background)b.BoardConfig.PlantsBoardName=b.BoardConfig.ZombiesBoardName=cmd.global.background;
 if(cmd.global.terrain!==undefined)for(let l of b.BoardConfig.LaneEntries){l.LaneType=cmd.global.terrain;l.Cards=l.Cards.filter(id=>l.LaneType!==2||index[id]?.isAquatic);}
 return g;
}
function reference(panel,cat,opts,index,input){
 const d=el('details');d.append(el('summary','Internal identifier list — searchable'));let search=el('input');search.placeholder='Search cards, GUIDs, heroes, components, tribes…';d.append(search);
 const rows=[];const add=(kind,label,command)=>rows.push({kind,label,command});
 for(let side of [0,1])for(let id of opts.heroes[String(side)])if(!id.startsWith('Empty'))add('Hero',id,(side?'Zombie':'Plant')+' Hero: '+id);
 for(let [id,c] of Object.entries(cat)){let b=String(c.flags||'').includes('B');add(b?'Board ability':'Card',id+' · '+(c.localizedName||c.additionalInfo||c.internalName)+' · '+(c.internalName||'')+' · '+(c.cardId||''),(b?'BoardAbility: ':'GUID: ')+id);}
 for(let t of [...new Set(Object.values(index).flatMap(c=>c.types||[]))].sort())add('Engine',t,'Component: '+t.split('.').pop());
 for(let t of [...new Set(Object.values(index).flatMap(c=>[...(c.tags||[]),...(c.subtypes||[])]))].sort())add('Tag/subtype',String(t),'Trait: '+t);
 for(let t of [...new Set(Object.values(cat).flatMap(c=>[c.stats?.Type,c.stats?.Class,c.stats?.Rarity].filter(Boolean)))].sort())add('Card category',t,'Deck: '+t);
 for(let t of ['Amphibious','Bullseye','Gravestone','Overshoot','Frenzy','Strikethrough','Team-Up','Deadly','Untrickable','Armored','Hunt','Double Strike','Anti-Hero'])add('Trait',t,'Trait: '+t);
 for(let t of ['Plant HP: 50','Zombie HP: 50','Plant Sun: 10','Zombie Brains: 10','Draw: 1','InitialCards: 4','Hand: 10','BlockChance: 50','Deck size: 40','Cost: 5','Strength: 1','Health: 3','Terrain: water','Terrain: heights','Terrain: ground','DisableSurprisePhase: false'])add('Command',t,t);
 for(let n of opts.choices.PlantsBoardName||[])if((opts.choices.ZombiesBoardName||[]).includes(n))add('Background',n,'Background: '+n);
 let result=el('div'),info=el('p'),more=el('button','Show more');let limit=40;function render(){let q=norm(search.value),list=rows.filter(r=>!q||norm(r.kind+' '+r.label+' '+r.command).includes(q));result.replaceChildren();info.textContent=list.length+' identifiers; tap an entry to append its command.';for(let r of list.slice(0,limit)){let b=el('button',r.kind+' · '+r.label);b.type='button';b.style.cssText='display:block;width:100%;text-align:left;overflow-wrap:anywhere;margin:4px 0';b.onclick=()=>{input.value+=(input.value?'\n':'')+r.command;};result.append(b);}more.hidden=list.length<=limit;}search.oninput=()=>{limit=40;render();};more.onclick=()=>{limit+=80;render();};d.append(info,result,more);render();panel.append(d);
}
return {parse,apply,reference};
})();