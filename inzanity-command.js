/* Inzanity command mode — explicit overrides, no eval. */
const CommandInzanity=(()=>{
const norm=s=>String(s??'').toLowerCase().replace(/[^a-z0-9]/g,'');
const aliases={greenShadow:'Penelopea',solarFlare:'Sunflower',captainCombustible:'Scortchwood',rustbolt:'Cyborg',superBrainz:'CptBrainz',electricBoogaloo:'Disco',immorticia:'Witch',professorBrainstorm:'Professor',theSmash:'Gargantuar',chompzilla:'Chomper',grassKnuckles:'Grass_Knuckles'};
const fields={hp:'InitialHealth',herohealth:'InitialHealth',initialhealth:'InitialHealth',sun:'InitialSunCount',brains:'InitialSunCount',resources:'InitialSunCount',startingsun:'InitialSunCount',startingbrains:'InitialSunCount',initialsuncount:'InitialSunCount',draw:'NumCardsToDrawPerTurn',drawperturn:'NumCardsToDrawPerTurn',numcardstodrawperturn:'NumCardsToDrawPerTurn',initialcards:'InitialCardsToDrawFromDeck',startingpowers:'InitialCardsToDrawFromSuperpowerPool',initialpowers:'InitialCardsToDrawFromSuperpowerPool',initialcardstodrawfromsuperpowerpool:'InitialCardsToDrawFromSuperpowerPool',initialcardstodrawfromdeck:'InitialCardsToDrawFromDeck',hand:'MaxHandSize',maxhandsize:'MaxHandSize',blockchance:'SuperBlockChance',superblockchance:'SuperBlockChance'};
const flags={disablesurprisephase:'DisableSurprisePhase',mustplayallplayablecards:'MustPlayAllPlayableCards',disabledynamicdifficulty:'DisableDynamicDifficulty',delayherointros:'DelayHeroIntros',enablereadysetplant:'EnableReadySetPlant',hidesurprisevisual:'HideSurpriseVisual'};
const factions=[new Set(['Guardian','Kabloom','Mega-Grow','Smarty','Solar']),new Set(['Beastly','Brainy','Crazy','Hearty','Sneaky'])];
function parse(raw,cat,opts,index,limits,originalDecks=[[],[]],modifiers=[]){
 const out={sides:[{},{}],roles:{player:{},opponent:{}},global:{},flags:{},notes:[],unmatched:[]};
 const heroRows=[0,1].flatMap(side=>opts.heroes[String(side)].filter(h=>!h.startsWith('Empty')).map(id=>({side,id,names:[norm(id),...Object.entries(aliases).filter(([k,v])=>v===id).map(([k])=>norm(k))]})));
 const entries=Object.entries(cat);
 function cardIds(value){let n=norm(value);return entries.filter(([id,c])=>id===String(value).trim()||[c.internalName,c.cardId,c.localizedName].some(x=>x&&norm(x)===n)).map(([id])=>Number(id));}
 function bounded(v,min,max,label){let n=Number(v);if(!Number.isSafeInteger(n)||n<min||n>max)throw Error(label+' must be '+min+'–'+max+' (selected limits apply).');return n;}
 function filter(value){let s=value.trim(),m=s.match(/^(cost|strength|attack|health)\s*[:=]?\s*(\d+)$/i);if(!m)m=s.match(/^(\d+)\s+(cost|strength|attack|health)$/i)?.map((v,i,a)=>i===1?a[2]:i===2?a[1]:v);if(m){let key={cost:'Cost',strength:'Strength',attack:'Strength',health:'Health'}[m[1].toLowerCase()];return {stat:key,value:Number(m[2])};}let ids=cardIds(s);if(ids.length)return {ids};return {word:s};}
 for(let line of String(raw).split(/[\n;]+/).map(x=>x.trim()).filter(Boolean)){
  let laneCards=line.match(/^cards\s+in\s+lane\s+(\d+)\s*[:=]\s*(.*)$/i);if(laneCards){let lane=bounded(laneCards[1],1,5,'Lane'),value=laneCards[2].trim(),ids=[];if(value&&!/^(empty|none)$/i.test(value)){for(let chunk of value.split(',').map(x=>x.trim())){let words=chunk.match(/"[^"]+"|\S+/g)||[];while(words.length){let found=false;for(let n=words.length;n>=1;n--){let token=words.slice(0,n).join(' ').replace(/^"|"$/g,''),matches=cardIds(token);if(matches.length>1)throw Error('Ambiguous lane card: '+token+' — use a numeric GUID');if(matches.length===1){ids.push(matches[0]);words.splice(0,n);found=true;break;}}if(!found)throw Error('Unknown lane card: '+words[0]+' (lane '+lane+')');}}}(out.global.laneCards??={})[lane-1]=ids;continue;}
  let original=line.match(/^original\s+battle\s*[:=]\s*(.+)$/i);if(original){out.global.originalBattle=original[1].trim();continue;}
  let name=line.match(/^name\s*[:=]\s*(.+)$/i);if(name){out.global.name=name[1];continue;}
  let side=null,role=null,m=line.match(/^(plants?|zombies?|player|opponent|ai)\s+/i);if(m){let v=m[1].toLowerCase();if(v==='player'||v==='opponent'||v==='ai')role=v==='player'?'player':'opponent';else side=/^plant/.test(v)?0:1;line=line.slice(m[0].length);}
  let targets=side===null?[0,1]:[side],dest=role?[out.roles[role]]:targets.map(f=>out.sides[f]);
  m=line.match(/^faction\s*[:=]?\s*(plants?|zombies?|0|1|random)$/i);if(m){let f=/random/i.test(m[1])?null:/^(plant|0)/i.test(m[1])?0:1;if(role)out.roles[role].faction=f;else out.roles.player.faction=f;continue;}
  m=line.match(/^hero\s*[:=]\s*(.*)$/i);if(m&&(!m[1]||/^(blank|selected|choice)$/i.test(m[1]))){for(let d of dest)d.hero='';continue;}
  m=line.match(/^(?:deck|cards)\s*[:=]\s*(empty|none)$/i);if(m){for(let d of dest)d.exactCards=[];continue;}
  m=line.match(/^(?:deck|cards)\s*[:=]\s*(.+)$/i);if(m){let parts=m[1].split(',').map(x=>x.trim()),exact=[],ok=true;for(let part of parts){let q=part.match(/^(\d+)\s*[x×]\s*(.+)$/i)||part.match(/^(.+?)\s*[x×]\s*(\d+)$/i);if(!q){ok=false;break;}let count=/^\d+$/.test(q[1])?Number(q[1]):Number(q[2]),value=/^\d+$/.test(q[1])?q[2]:q[1];let ids=cardIds(value);if(ids.length!==1||!Number.isSafeInteger(count)||count<0||exact.length+count>limits.deck)throw Error('Invalid exact deck entry: '+part);for(let i=0;i<count;i++)exact.push(ids[0]);}if(ok){for(let d of dest)d.exactCards=exact.slice();continue;}}
  m=line.match(/^deck(?:\s*id)?\s*[:=]\s*(.*)$/i);let deckValue=m?m[1]:line;let knownDeck=(opts.decks||opts.choices.DeckId||[]).find(x=>x&&x.toLowerCase()===deckValue.toLowerCase());
  if(m&&(!deckValue||/^(blank|selected|choice)$/i.test(deckValue))){for(let d of dest)d.deck='';continue;}
  if(knownDeck){let matches=originalDecks.flatMap((a,f)=>a.filter(x=>x.id===knownDeck).map(x=>({...x,f})));if(matches.some(x=>x.size>limits.deck))throw Error('Original deck exceeds selected deck size limit');if(role||side!==null){for(let d of dest)d.deck=knownDeck;}else if(matches.length===1)out.sides[matches[0].f].deck=knownDeck;else out.roles.player.deck=knownDeck;continue;}
  m=line.match(/^lane\s*([1-5])\s*(?:terrain\s*)?[:=]\s*(ground|heights?|water|[012])$/i);if(m){(out.global.lanes??={})[Number(m[1])-1]=/^[012]$/.test(m[2])?Number(m[2]):/water/i.test(m[2])?2:/height/i.test(m[2])?0:1;continue;}
  m=line.match(/^terrain\s*[:=]\s*(.+)$/i);if(m&&m[1].includes(',')){let a=m[1].split(',').map(x=>x.trim().toLowerCase());if(a.length!==5||a.some(x=>! /^(ground|heights?|water|[012])$/.test(x)))throw Error('Terrain requires five valid lane values');out.global.lanes=Object.fromEntries(a.map((x,i)=>[i,/^[012]$/.test(x)?Number(x):x==='water'?2:x.startsWith('height')?0:1]));continue;}
  m=line.match(/^(?:hero\s*[:=]?\s*)?(.+)$/i);let hero=heroRows.find(h=>h.names.includes(norm(m[1])));if(hero){(role?out.roles[role]:out.sides[side??hero.side]).hero=hero.id;continue;}
  m=line.match(/^([a-z ]+?)\s*[:=]?\s*(\d+)$/i);if(m&&fields[norm(m[1])]){let k=fields[norm(m[1])],cap=k==='InitialHealth'?limits.hp:k==='InitialSunCount'?limits.resources:k==='SuperBlockChance'?100:k==='MaxHandSize'?100:4;for(let d of dest)(d.params??={})[k]=bounded(m[2],k==='InitialHealth'||k==='MaxHandSize'?1:0,cap,m[1]);continue;}
  m=line.match(/^(?:powers?|superpowers?)\s*[:=]\s*(.+)$/i);if(m){let empty=/^(none|empty|off)$/i.test(m[1].trim()),ids=empty?[]:m[1].split(/[,]+/).flatMap(v=>cardIds(v.trim().replace(/^(?:guid|guuid)\s*[:=]?\s*/i,'')));if(!empty&&(!ids.length||ids.some(id=>!index[id]?.isPower)))throw Error('Unknown superpower: '+m[1]);for(let d of dest)d.powers=ids;continue;}
  m=line.match(/^deck\s*size\s*[:=]?\s*(\d+)$/i);if(m){for(let d of dest)d.size=bounded(m[1],0,limits.deck,'Deck size');continue;}
  m=line.match(/^(?:board\s*ability|boardability)\s*[:=]?\s*(.+)$/i);if(m){let ids=/^(none|empty|off)$/i.test(m[1].trim())?[]:/^(used|vanilla|all used)$/i.test(m[1].trim())?[...new Set(modifiers.flatMap(x=>x.abilities||[]))].filter(id=>String(cat[id]?.flags||'').includes('B')).sort((a,b)=>a-b):/^all$/i.test(m[1].trim())?entries.filter(([id,c])=>String(c.flags||'').includes('B')).map(([id])=>Number(id)):m[1].split(/[ ,]+/).map(Number);if(ids.some(id=>!String(cat[id]?.flags||'').includes('B')))throw Error('Unknown board ability: '+m[1]);out.global.abilities=/^(none|empty|off)$/i.test(m[1].trim())?[]:[...new Set([...(out.global.abilities||[]),...ids])];continue;}
  m=line.match(/^(?:terrain\s*[:=]?\s*)?(ground|heights?|water)(?:\s+only)?$/i);if(m){out.global.terrain=/water/i.test(m[1])?2:/height/i.test(m[1])?0:1;continue;}
  m=line.match(/^(?:background|board)\s*[:=]\s*(.+)$/i);if(m){let name=(opts.choices.PlantsBoardName||[]).find(x=>norm(x)===norm(m[1])&&(opts.choices.ZombiesBoardName||[]).includes(x));if(!name)throw Error('Unknown common board background '+m[1]);out.global.background=name;continue;}
  m=line.match(/^(?:starting board|board cards)\s*[:=]\s*empty$/i);if(m){out.global.empty=true;continue;}
  m=line.match(/^superblock\s*[:=]\s*normal$/i);if(m){out.global.normalBlock=true;continue;}
  m=line.match(/^(deck exhaustion|dieswhendrawingonempty|timed turns|hastimedturns|mulliganatstartofgame|mulligan)\s*[:=]\s*(true|false|on|off)$/i);if(m){let k=/exhaustion|dieswhen/i.test(m[1])?'DiesWhenDrawingOnEmpty':/timed/i.test(m[1])?'HasTimedTurns':'MulliganAtStartOfGame';for(let d of dest)(d.params??={})[k]=/true|on/i.test(m[2]);continue;}
  m=line.match(/^([a-z]+)\s*[:=]\s*(true|false)$/i);if(m&&flags[norm(m[1])]){out.flags[flags[norm(m[1])]]=m[2].toLowerCase()==='true';continue;}
  m=line.match(/^(?:guid|guuid|card)\s*[:=]?\s*(.+)$/i);if(m){let ids=cardIds(m[1]);if(!ids.length)throw Error('Unknown card identifier: '+m[1]);for(let id of ids){let f=index[id]?.faction==='Plants'?0:index[id]?.faction==='Zombies'?1:factions.findIndex(x=>x.has(cat[id]?.stats?.Class));if(f<0&&side===null&&!role)throw Error('Specify Plant, Zombie, Player or Opponent for card '+id);((role?out.roles[role]:out.sides[side??f]).required??=[]).push(id);}continue;}
  m=line.match(/^(?:deck|tribe|trait|ability|component|rarity|class)\s*[:=]\s*(.+)$/i);let q=filter(m?m[1]:line);
  let isMatch=entries.some(([id,c])=>matches(id,c,index[id],q));
  if(!isMatch&&!m){out.unmatched.push(line);continue;}
  for(let d of dest)(d.filters??=[]).push({...q,explicit:side!==null||!!m});
 }
 out.deckSizes=Object.fromEntries(originalDecks.flat().map(x=>[x.id,x.size]));return out;
}
function matches(id,c,meta,q){if(q.ids)return q.ids.includes(Number(id));if(q.stat)return c.stats?.[q.stat]!==null&&c.stats?.[q.stat]!==undefined&&Number(c.stats[q.stat])===q.value;let v=norm(q.word);if(!v)return false;let variants=[v,v.replace(/s$/,''),v==='amphibious'?'aquatic':v];let strings=[c.localizedName,c.cardId,c.internalName,c.stats?.Type,c.stats?.Class,c.stats?.Rarity,c.stats?.Description,c.stats?.Set,...(meta?.types||[]).map(x=>x.split('.').pop()),...(meta?.tags||[]),...(meta?.subtypes||[])];return strings.some(x=>variants.some(w=>w&&norm(x).includes(w)));}
function outOfNormalBlock(cmd){return cmd.global.normalBlock===true;}
function apply(g,cmd,cat,index,limits,rand){
 let b=g.battle;const pick=a=>a[Math.floor(rand()*a.length)];
 for(let [role,k] of [['player','PlayerConfig'],['opponent','OpponentConfig']]){
  let c=b[k],side=cmd.roles[role].faction??c.Parameters.Faction,s={...cmd.sides[side],...cmd.roles[role],params:{...cmd.sides[side].params,...cmd.roles[role].params}},p=c.Parameters;p.Faction=side;
  if(s.hero!==undefined){c.HeroSelection=s.hero===''?1:0;c.HeroId=s.hero;if(role==='player')b.SkipHeroSelect=s.hero!=='';}
  Object.assign(p,s.params||{});if(outOfNormalBlock(cmd)){c.SuperblockMultiplier=1;p.SuperBlockChance=100;p.BlockMeterMax=80;p.SuperBlockTable={TableEntries:[{RngWeight:33,ChargeAmount:10},{RngWeight:34,ChargeAmount:20},{RngWeight:33,ChargeAmount:30}]};}
  if(s.exactCards!==undefined){let ids=s.exactCards.slice();if(ids.length>limits.deck)throw Error('Exact deck exceeds limit');g.decks[role]={DeckName:'',MainDeckCardIds:ids,SuperpowerOverrideCardIds:[]};c.DeckId='CUSTOM_DECK_'+role.toUpperCase();p.InitialCardsToDrawFromDeck=Math.min(p.InitialCardsToDrawFromDeck,ids.length);p.MulliganAtStartOfGame=p.InitialCardsToDrawFromDeck===4&&p.MulliganAtStartOfGame;}else if(s.deck!==undefined){c.DeckId=s.deck;g.decks[role]=null;if(s.deck===''){if(role==='player')b.SkipHeroSelect=false;}else{let d=cmd.deckSizes?.[s.deck];if(d!==undefined)p.InitialCardsToDrawFromDeck=Math.min(p.InitialCardsToDrawFromDeck,d);}}else if(s.filters?.length||s.required?.length||s.size!==undefined){
   let explicitIds=new Set((s.filters||[]).flatMap(q=>q.ids||[]));let all=Object.entries(cat).filter(([id,x])=>explicitIds.has(Number(id))||factions[side].has(x.stats?.Class)&&index[id]?.usable!==false&&!index[id]?.isPower);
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
  if(s.powers!==undefined){if(!g.decks[role])throw Error('Superpower override requires a custom deck for '+role+'; specify a card filter or deck size');if(!s.powers.length){p.InitialCardsToDrawFromSuperpowerPool=0;}g.decks[role].SuperpowerOverrideCardIds=s.powers.slice();}
 }

 Object.assign(b,cmd.flags);
 if(cmd.global.name!==undefined){b.Name=cmd.global.name;}if(cmd.global.abilities){b.BoardConfig.BoardAbilities=cmd.global.abilities.slice();if(!cmd.global.originalBattle)b.GameEvents=[];}
 if(cmd.global.background)b.BoardConfig.PlantsBoardName=b.BoardConfig.ZombiesBoardName=cmd.global.background;
 for(let [i,l] of b.BoardConfig.LaneEntries.entries()){let t=cmd.global.lanes?.[i]??cmd.global.terrain;if(t!==undefined){l.LaneType=t;l.Cards=l.Cards.filter(id=>t!==2||index[id]?.isAquatic);}if(cmd.global.empty)l.Cards=[];if(cmd.global.laneCards?.[i]!==undefined)l.Cards=cmd.global.laneCards[i].slice();}
 return g;
}
function reference(panel,cat,opts,index,input){
 const d=el('details');d.append(el('summary','Internal identifier list — searchable'));let search=el('input');search.placeholder='Search cards, GUIDs, heroes, components, tribes…';d.append(search);
 const rows=[];const add=(kind,label,command,description='')=>rows.push({kind,label,command,description});
 for(let side of [0,1])for(let id of opts.heroes[String(side)])if(!id.startsWith('Empty'))add('Hero',id,(side?'Zombie':'Plant')+' Hero: '+id);
 for(let [id,c] of Object.entries(cat)){let b=String(c.flags||'').includes('B');add(b?'Board ability':'Card',id+' · '+(c.localizedName||c.additionalInfo||c.internalName)+' · '+(c.internalName||'')+' · '+(c.cardId||''),(b?'BoardAbility: ':'GUID: ')+id,c.stats?.Description||c.additionalInfo||'No verified description in the catalogue.');}
 for(let t of [...new Set(Object.values(index).flatMap(c=>c.types||[]))].sort())add('Engine',t,'Component: '+t.split('.').pop(),'Matches decoded cards containing this component or query; does not add the component to a card.');
 for(let t of [...new Set(Object.values(index).flatMap(c=>[...(c.tags||[]),...(c.subtypes||[])]))].sort())add('Tag/subtype',String(t),'Trait: '+t,'Matches cards with this decoded tag or subtype.');
 for(let t of [...new Set(Object.values(cat).flatMap(c=>[c.stats?.Type,c.stats?.Class,c.stats?.Rarity].filter(Boolean)))].sort())add('Card category',t,'Deck: '+t);
 for(let t of ['Amphibious','Bullseye','Gravestone','Overshoot','Frenzy','Strikethrough','Team-Up','Deadly','Untrickable','Armored','Hunt','Double Strike','Anti-Hero'])add('Trait',t,'Trait: '+t);
 for(let t of ['Plant HP: 50','Zombie HP: 50','Plant Sun: 10','Zombie Brains: 10','Draw: 1','InitialCards: 4','Hand: 10','BlockChance: 50','Deck size: 40','Name: Break time!','Plant Deck: 300x 336','Zombie Deck: 300x 337','Plant Deck: Empty','Powers: None','BoardAbility: None','BoardAbility: All','BoardAbility: Used','Starting Board: Empty','Superblock: Normal','Deck exhaustion: Off','Timed turns: Off','Mulligan: Off','Plant Powers: 96','Zombie Powers: 55','Cost: 5','Strength: 1','Health: 3','Terrain: water','Terrain: heights','Terrain: ground','DisableSurprisePhase: false'])add('Command',t,t);
 for(let n of (opts.decks||opts.choices.DeckId||[]))if(n)add('Deck ID',n,'Player Deck: '+n);
 for(let t of ['Player Faction: Plants','Player Faction: Zombies','Opponent Faction: Plants','Opponent Faction: Zombies','Player Hero:','Player Deck:','Opponent Hero:','Opponent Deck:','Cards In Lane 1: 23 33','Cards In Lane 2: Peashooter, Wall-Nut','Cards In Lane 3: Empty','Lane 1: Water','Terrain: Heights, Ground, Ground, Ground, Water'])add('Command',t,t);
 for(let n of opts.choices.PlantsBoardName||[])if((opts.choices.ZombiesBoardName||[]).includes(n))add('Background',n,'Background: '+n);
 const format=a=>a.map(r=>r.kind+' | '+r.label+' | '+r.command+(r.description?' | '+r.description:'')).join('\n');
 let copyStatus=el('p');async function copyText(t){try{await navigator.clipboard.writeText(t);copyStatus.textContent='Copied.';}catch{let box=el('textarea');box.value=t;d.append(box);box.select();copyStatus.textContent='Select and copy the text below.';}}
 function action(parent,label,fn){let b=el('button',label);b.type='button';b.onclick=fn;parent.append(b);return b;}
 function saveList(list,name){let a=el('a'),u=URL.createObjectURL(new Blob([format(list)],{type:'text/plain;charset=utf-8'}));a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);}
 let tools=el('div',undefined,'toolbar');action(tools,'Copy full list',()=>copyText(format(rows)));action(tools,'Download full TXT',()=>saveList(rows,'PvZH-internal-identifiers.txt'));d.append(tools,copyStatus);
 const groups=[['Heroes',['Hero']],['Deck identifiers',['Deck ID']],['Cards and GUIDs',['Card']],['Board abilities',['Board ability']],['Engine components and queries',['Engine']],['Tribes and tags',['Tag/subtype']],['Traits',['Trait']],['Card categories',['Card category']],['Backgrounds',['Background']],['Battle commands',['Command']]];
 const sections=[];
 for(let [title,kinds] of groups){let group=el('details'),summary=el('summary'),bar=el('div',undefined,'toolbar'),result=el('div'),limit=35;group.append(summary,bar,result);let all=rows.filter(r=>kinds.includes(r.kind)),filtered=all;
 action(bar,'Copy section',()=>copyText(format(filtered)));action(bar,'Download TXT',()=>saveList(filtered,'PvZH-'+title.toLowerCase().replace(/[^a-z]+/g,'-')+'.txt'));
 let more=action(group,'Show more',()=>{limit+=80;render();});
 function render(){let q=norm(search.value);filtered=all.filter(r=>!q||norm(r.kind+' '+r.label+' '+r.command+' '+r.description).includes(q));group.hidden=!filtered.length;summary.textContent=title+' ('+filtered.length+')';result.replaceChildren();for(let r of filtered.slice(0,limit)){let row=el('div',undefined,'toolbar'),b=el('button',r.label);b.type='button';b.style.cssText='flex:1;min-width:0;text-align:left;overflow-wrap:anywhere';b.onclick=()=>{input.value+=(input.value?'\n':'')+r.command;input.dispatchEvent(new Event('input'));};row.style.margin='5px 0';row.append(b);action(row,'Copy',()=>copyText(r.command));result.append(row);if(r.description){let desc=el('small',r.description);desc.style.cssText='display:block;margin:0 0 10px;overflow-wrap:anywhere';result.append(desc);}}more.hidden=filtered.length<=limit;}
 sections.push(()=>{limit=35;render();if(search.value.trim())group.open=true;});render();d.append(group);}
 search.oninput=()=>sections.forEach(fn=>fn());panel.append(d);

}
return {parse,apply,reference};
})();