// The press box: reading, writing and approving league posts.
// Everything a person typed goes through esc() before it reaches the page.
window.PRESS=({L,S,esc,$,av})=>{
const EDITOR=L.commissioner,Y=S.seasons.map(s=>s.y),thisY=Y.at(-1),chop=y=>S.seasons.find(s=>s.y===y)?.chop,lastW=y=>chop(y)?.weeks.at(-1)??Math.max(...S.games.filter(g=>g.y===y).map(g=>g.w));
const team=y=>S.rows.filter(r=>r.y===y).sort((a,b)=>a.seed-b.seed).map(r=>r.m),writers=S.managers.flatMap(m=>m.split(' & ')).sort();
// In a chopped league, only the teams that made it through that week get ranked
const alive=(y,w)=>team(y).filter(m=>!chop(y)?.out.some(o=>o.m===m&&o.w<=w));
const GRADES=['A+','A','A-','B+','B','B-','C+','C','C-','D+','D','D-','F'];
const AWARDS=['Manager of the year','Best draft pick','Worst draft pick','Pickup of the year','Trade of the year','Robbery of the year','Worst start or sit','Choke of the year','Luckiest manager','Loudest for no reason'];
const T={
  power:{n:'Power rankings',d:'Rank every team and explain yourself.',week:1,title:o=>`Week ${o.w} power rankings`,intro:'Set the scene',list:'The rankings',
    items:o=>{const p=last('power',o.y);return(p?p.items.map(i=>i.k).filter(m=>alive(o.y,o.w).includes(m)):alive(o.y,o.w)).map(k=>({k,g:'',t:''}))}},
  recap:{n:'Week recap',d:'Scores fill in by themselves. You add the commentary.',week:1,title:o=>`Week ${o.w} recap`,intro:'How the week went',list:'The games',
    items:o=>[...S.games.filter(g=>g.y===o.y&&g.w===o.w).map(g=>({k:g.a+'|'+g.b,g:'',t:''})),...(chop(o.y)?.out||[]).filter(x=>x.w===o.w).map((x,n)=>({k:`${n?'Also chopped':'Chopped'} in week ${o.w}`,g:x.m,t:''})),{k:'Game ball',g:'',t:''},{k:'Dud of the week',g:'',t:''}]},
  draft:{n:'Draft recap',d:'Hand out grades nobody asked for.',title:o=>`${o.y} draft grades`,intro:'How draft night went',list:'The grades',items:o=>team(o.y).map(k=>({k,g:'',t:''}))},
  wrap:{n:'Season wrap-up',d:'End of year awards. Skip any you like.',title:o=>`The ${o.y} season awards`,intro:'The season in a few lines',list:'The awards',items:()=>[...AWARDS,'',''].map(k=>({k,g:'',t:''}))},
  trade:{n:'Trade court',d:'Two sides, one verdict.',week:1,title:()=>'Trade court is in session',intro:'What happened',list:'The deal',items:()=>[{k:'',g:'',t:''},{k:'',g:'',t:''},{k:'Verdict',g:'',t:''}]},
  talk:{n:'Trash talk',d:'Open mic. Pick a target or yell at everyone.',title:()=>'',intro:'Say it',items:()=>[{k:'Aimed at',g:'',t:''}]}};
let posts=[],loaded=null,editor=false,D=null,editing=null,box;
const last=(type,y,before)=>posts.find(p=>p.type===type&&p.y===y&&(!before||p.id!==before.id&&(before.live_at?p.live_at<before.live_at:true)));
const api=async(path,method='GET',data)=>{let r;try{r=await fetch('/api/'+path,{method,headers:data?{'content-type':'application/json'}:{},body:data&&JSON.stringify(data)})}catch{throw Error('Couldn’t reach the site. Check your connection and try again.')}
  const j=await r.json().catch(()=>null);if(!r.ok||!j)throw Error(j?.error||'Posting only works on the live site.');return j};
const load=()=>loaded??=api('posts').then(j=>{posts=j.posts;return true}).catch(()=>{loaded=null;return false});
const paras=s=>s?s.split(/\n+/).filter(x=>x.trim()).map(x=>`<p>${esc(x)}</p>`).join(''):'';
const when=p=>new Date(p.live_at||p.created||Date.now()).toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric'});
const label=p=>T[p.type].n+(T[p.type].week&&p.w?`, week ${p.w}`:'')+(p.y?` ${p.y}`:'');
const pick=(v,opts,blank,attrs)=>`<select ${attrs}>${blank===null?'':`<option value="">${blank}</option>`}${opts.map(o=>`<option value="${esc(o)}"${String(o)===String(v)?' selected':''}>${esc(o)}</option>`).join('')}</select>`;

// ---- Reading
// Regular season record as it stood after that week
const record=(m,y,w)=>{const g=S.games.filter(g=>g.y===y&&g.k==='regular'&&g.w<=w&&(g.a===m||g.b===m)),W=g.filter(g=>g.win===m).length,D=g.filter(g=>!g.win).length;return g.length?`${W}-${g.length-W-D}${D?'-'+D:''}`:''};
const parts={
  power:p=>{const prev=last('power',p.y,p)?.items.map(i=>i.k)||[];return`<ol class="ranks">${p.items.map((i,n)=>{const was=prev.indexOf(i.k),d=was<0?null:was-n,r=record(i.k,p.y,p.w);
    return`<li><b class="no">${n+1}</b><div><h3>${av(i.k)}${esc(i.k)}</h3><small>${r}${d===null?'':d>0?` <b class="mv up1">Up ${d}</b>`:d<0?` <b class="mv">Down ${-d}</b>`:' <b class="mv">No change</b>'}</small>${paras(i.t)}</div></li>`}).join('')}</ol>`},
  recap:p=>p.items.map(i=>{const [a,b]=i.k.split('|'),g=b&&S.games.find(g=>g.y===p.y&&g.w===p.w&&g.a===a&&g.b===b);
    return b?`<article class="gm">${g?`<div class="score">${[[g.a,g.pa],[g.b,g.pb]].map(([m,s])=>`<div class="${g.win===m?'won':''}"><span>${av(m)}${esc(m)}</span><b>${s.toFixed(2)}</b></div>`).join('')}</div>`:`<h3>${esc(a)} vs ${esc(b)}</h3>`}${paras(i.t)}</article>`:i.g||i.t?award(i):''}).join(''),
  draft:p=>`<ol class="ranks">${[...p.items].filter(i=>i.g||i.t).sort((a,b)=>(GRADES.indexOf(a.g)+99)%99-(GRADES.indexOf(b.g)+99)%99).map(i=>`<li><b class="no">${esc(i.g||'?')}</b><div><h3>${av(i.k)}${esc(i.k)}</h3>${paras(i.t)}</div></li>`).join('')}</ol>`,
  wrap:p=>p.items.filter(i=>i.k&&(i.g||i.t)).map(award).join(''),
  trade:p=>{const [a,b,v]=p.items;return`<div class="deal">${[a,b].map(x=>x?`<div><small>${esc(x.k||'Somebody')} gets</small>${paras(x.g)||'<p>Nothing</p>'}</div>`:'').join('')}</div>${v&&(v.g||v.t)?`<div class="aw"><small>Verdict</small><h3>${v.g?esc(v.g)+' won it':'Nobody won'}</h3>${paras(v.t)}</div>`:''}`},
  talk:p=>p.items[0]?.g?`<p class="note">Aimed at ${esc(p.items[0].g)}</p>`:''};
const award=i=>`<div class="aw"><small>${esc(i.k)}</small>${i.g?`<h3>${esc(i.g)}</h3>`:''}${paras(i.t)}</div>`;
const full=(p,h='h2')=>`<article class="post"><small class="lab">${esc(label(p))}</small><${h}>${esc(p.title||'No headline yet')}</${h}><p class="note">By ${esc(p.by||'nobody yet')}, ${when(p)}</p>${p.type==='talk'?parts.talk(p):''}<div class="body">${paras(p.intro)}</div>${p.type==='talk'?'':parts[p.type](p)}<div class="body">${paras(p.outro)}</div></article>`;
const listPage=async()=>{box.innerHTML='<h2>The press box</h2><p>Loading posts.</p>';const ok=await load();
  const [top,...rest]=posts;
  box.innerHTML=`<h2>The press box</h2><p>Power rankings, recaps, draft grades and trash talk from around the league. Anyone can send one in.</p><p><a class="btn" href="#write">Write something</a></p>
  ${!ok?'<p>Posts couldn’t load. Try again in a minute.</p>':!top?'<p>Nothing has run yet. Be the first.</p>':`<a class="lead1" href="#press/${top.id}"><small>${esc(label(top))}</small><b>${esc(top.title)}</b><span>By ${esc(top.by)}, ${when(top)}</span></a><ul class="list">${rest.map(p=>`<li><b><a href="#press/${p.id}">${esc(p.title)}</a></b><span>${esc(label(p))}. By ${esc(p.by)}, ${when(p)}</span></li>`).join('')}</ul>`}`};
const postPage=async id=>{box.innerHTML='<p>Loading.</p>';const ok=await load(),p=posts.find(p=>p.id===id);
  box.innerHTML=`<p><a href="#press">All posts</a></p>${p?full(p)+'<p><button type="button" class="btn" data-do="share">Share this</button></p>':`<p>${ok?'That post isn’t up anymore.':'Posts couldn’t load. Try again in a minute.'}</p>`}`};

// ---- Writing
const store={get:()=>{try{return JSON.parse(localStorage.pressDraft)}catch{return null}},set:()=>{if(!editing)try{localStorage.pressDraft=JSON.stringify(D)}catch{}},drop:()=>{try{delete localStorage.pressDraft}catch{}}};
const fresh=(type,by='')=>{const o={type,by,y:thisY,w:T[type].week?lastW(thisY):0,intro:'',outro:''};o.title=T[type].title(o);o.items=T[type].items(o);return o};
const area=(id,v,rows,ph,max)=>`<textarea data-f="${id}" rows="${rows}" maxlength="${max}" placeholder="${esc(ph)}">${esc(v)}</textarea>`;
const rows={
  power:(i,n)=>`<li class="er"><div class="eh"><b class="no">${n+1}</b><strong>${esc(i.k)}</strong><span><button type="button" data-do="up" data-n="${n}" aria-label="Move ${esc(i.k)} up"${n?'':' disabled'}>Up</button><button type="button" data-do="down" data-n="${n}" aria-label="Move ${esc(i.k)} down"${n<D.items.length-1?'':' disabled'}>Down</button></span></div>${area(`items.${n}.t`,i.t,2,'Why they’re here',800)}</li>`,
  recap:(i,n)=>{const [a,b]=i.k.split('|'),g=b&&S.games.find(g=>g.y===D.y&&g.w===D.w&&g.a===a&&g.b===b);return`<li class="er"><div class="eh"><strong>${b?`${esc(a)} ${g.pa.toFixed(2)}, ${esc(b)} ${g.pb.toFixed(2)}`:esc(i.k)}</strong></div>${b?'':pick(i.g,team(D.y),'Pick a manager',`data-f="items.${n}.g" aria-label="${esc(i.k)}"`)}${area(`items.${n}.t`,i.t,2,b?'What happened':'Why',800)}</li>`},
  draft:(i,n)=>`<li class="er"><div class="eh"><strong>${esc(i.k)}</strong>${pick(i.g,GRADES,'Grade',`data-f="items.${n}.g" aria-label="Grade for ${esc(i.k)}"`)}</div>${area(`items.${n}.t`,i.t,2,'Best pick, worst pick, what were they thinking',800)}</li>`,
  wrap:(i,n)=>`<li class="er"><div class="eh">${n<AWARDS.length?`<strong>${esc(i.k)}</strong>`:`<input data-f="items.${n}.k" maxlength="80" value="${esc(i.k)}" placeholder="Make up an award" aria-label="Award name">`}</div><input data-f="items.${n}.g" maxlength="200" value="${esc(i.g)}" placeholder="Winner" aria-label="Winner">${area(`items.${n}.t`,i.t,2,'Why',800)}</li>`,
  trade:(i,n)=>n<2?`<li class="er">${pick(i.k,team(D.y),'Pick a manager',`data-f="items.${n}.k" aria-label="Side ${n+1}"`)}${area(`items.${n}.g`,i.g,2,'What they got',200)}</li>`:`<li class="er"><div class="eh"><strong>Verdict</strong></div>${pick(i.g,team(D.y),'Who won it',`data-f="items.2.g" aria-label="Who won"`)}${area('items.2.t',i.t,2,'Why',800)}</li>`,
  talk:(i)=>`<li class="er"><div class="eh"><strong>Aimed at</strong></div>${pick(i.g,S.managers,'The whole league','data-f="items.0.g" aria-label="Aimed at"')}</li>`};
const form=()=>{const t=T[D.type];
  box.innerHTML=`<p><a href="${editor?'#desk':'#press'}">${editor?'The editor’s desk':'All posts'}</a></p><h2>${editing?'Edit post':'Write something'}</h2>
  ${editing?'':`<div class="fmt" role="group" aria-label="Format">${Object.entries(T).map(([k,v])=>`<button type="button" data-do="type" data-k="${k}" aria-pressed="${k===D.type}"><b>${v.n}</b><span>${v.d}</span></button>`).join('')}</div>`}
  <form class="ed"><div class="picks"><label>Who’s writing${pick(D.by,writers,'Pick your name','data-f="by"')}</label>${D.type==='talk'?'':`<label>Season${pick(D.y,[...Y].reverse(),null,'data-f="y"')}</label>`}${t.week?`<label>Week${pick(D.w,Array.from({length:18},(_,i)=>i+1),null,'data-f="w"')}</label>`:''}</div>
  <label>Headline<input data-f="title" maxlength="100" value="${esc(D.title)}" placeholder="Say something"></label>
  ${D.type==='power'?`<details><summary>Paste a list from the group chat</summary><p class="note">One team per line, best first, like “1. ${esc(team(D.y)[0])} - too good, it’s annoying”. Names get matched for you.</p><textarea id="paste" rows="5" aria-label="Pasted list"></textarea><button type="button" class="btn alt" data-do="paste">Fill in the rankings</button></details>`:''}
  <label>${t.intro}${area('intro',D.intro,D.type==='talk'?8:4,D.type==='talk'?'Let it out':'Optional',3000)}</label>
  ${D.type==='recap'&&D.items.length<3?'<p class="note">Scores for that week aren’t on the site yet. You can still write it up above.</p>':''}
  ${t.list?`<h3>${t.list}</h3>`:''}<ol class="rows">${D.items.map(rows[D.type]).join('')}</ol>
  ${D.type==='talk'?'':`<label>Parting shot${area('outro',D.outro,3,'Optional',1500)}</label>`}
  <p class="note">First names only. No money or contact info.</p><p id="msg" role="status"></p>
  <p class="acts"><button type="button" class="btn alt" data-do="look">Preview</button>${editing?'<button type="button" class="btn" data-do="save">Save changes</button>':editor?'<button type="button" class="btn" data-do="live">Put it live</button>':'<button type="button" class="btn" data-do="send">Send it in</button>'}</p></form><div id="look"></div>`};
const writePage=async()=>{await load();if(!editing&&!(D&&T[D.type])){const s=store.get();D=s&&T[s.type]&&Array.isArray(s.items)?s:fresh('power',editor?EDITOR:'')}if(editor&&!D.by)D.by=EDITOR;form()};
const say=m=>{const e=$('#msg');if(e){e.textContent=m;e.scrollIntoView({block:'nearest'})}};
const parse=text=>{const names=D.items.map(i=>i.k),alias={};for(const m of names)for(const a of [m,m.replace(' & ',' and '),...m.split(' & '),...(L.nicknames[m]||[])])alias[a.toLowerCase()]=m;
  const keys=Object.keys(alias).sort((a,b)=>b.length-a.length),got=[];
  for(const line of text.split('\n')){const s=line.replace(/^[\s#*•-]*\d*\s*[.):-]?\s*/,''),k=keys.find(k=>s.toLowerCase().startsWith(k)&&!/[a-z]/i.test(s[k.length]||''));
    if(k&&!got.some(g=>g.k===alias[k]))got.push({k:alias[k],g:'',t:s.slice(k.length).replace(/^[\s:.,()–\u2014-]+/,'').slice(0,800)});else if(got.length&&s.trim()&&!k)got.at(-1).t=(got.at(-1).t+' '+s.trim()).trim().slice(0,800)}
  return{got,missing:names.filter(m=>!got.some(g=>g.k===m))}};

// ---- The editor's desk
let desk=[];
const deskPage=async()=>{box.innerHTML='<h2>The editor’s desk</h2><p>Loading.</p>';let me;try{me=await api('me')}catch(e){box.innerHTML=`<h2>The editor’s desk</h2><p>${esc(e.message)}</p>`;return}
  editor=me.editor;if(!editor){box.innerHTML=`<h2>The editor’s desk</h2>${me.ready?`<form id="login" class="ed"><label>Passphrase<input type="password" id="key" autocomplete="current-password" required></label><p id="msg" role="status"></p><p><button class="btn">Sign in</button></p></form>`:'<p>The passphrase isn’t set up yet.</p>'}`;return}
  desk=(await api('desk')).posts;const item=p=>`<li data-id="${p.id}"><b>${esc(p.title)}</b><span>${esc(label(p))}. By ${esc(p.by)}, ${when(p)}</span><div class="acts">${p.status==='live'?'<button type="button" class="btn alt" data-do="down1">Take down</button>':'<button type="button" class="btn" data-do="up1">Put it live</button>'}<button type="button" class="btn alt" data-do="read">Read</button><button type="button" class="btn alt" data-do="edit">Edit</button><button type="button" class="btn alt" data-do="del">Delete</button></div><div class="peek"></div></li>`,
    w=desk.filter(p=>p.status!=='live'),l=desk.filter(p=>p.status==='live');
  box.innerHTML=`<h2>The editor’s desk</h2><p class="acts"><a class="btn" href="#write">Write something</a><button type="button" class="btn alt" data-do="out">Sign out</button></p><p id="msg" role="status"></p><h3>Waiting on you</h3>${w.length?`<ul class="list desk">${w.map(item).join('')}</ul>`:'<p>Nothing waiting.</p>'}<h3>Live</h3>${l.length?`<ul class="list desk">${l.map(item).join('')}</ul>`:'<p>Nothing live yet.</p>'}`};

const act={
  type:b=>{const old=D;D=fresh(b.dataset.k,old.by);D.intro=old.intro;store.set();form();$(`[data-k="${D.type}"]`).focus()},
  up:b=>move(+b.dataset.n,-1),down:b=>move(+b.dataset.n,1),
  paste:()=>{const {got,missing}=parse($('#paste').value);if(!got.length)return say('No team names found in that. Start each line with a name.');D.items=[...got,...missing.map(k=>({k,g:'',t:''}))];store.set();form();say(missing.length?`Filled in ${got.length}. Not in your list, so they’re at the bottom: ${missing.join(', ')}.`:'All filled in.')},
  look:()=>{$('#look').innerHTML=full(D);$('#look').scrollIntoView()},
  send:async()=>{await api('posts','POST',{doc:D});store.drop();D=null;box.innerHTML='<h2>Sent</h2><p>It goes up as soon as the editor approves it. The site doesn’t send an alert, so drop a nudge in the group chat.</p><p><a class="btn" href="#press">Back to the press box</a></p>'},
  live:async()=>{const r=await api('posts','POST',{doc:D,live:true});store.drop();D=null;loaded=null;location.hash='press/'+r.id},
  save:async()=>{await api('posts/'+editing,'PUT',{doc:D});editing=D=null;loaded=null;location.hash='desk'},
  up1:async(b,id)=>{await api('posts/'+id,'PUT',{status:'live'});loaded=null;await deskPage();say('It’s live.')},
  down1:async(b,id)=>{await api('posts/'+id,'PUT',{status:'waiting'});loaded=null;await deskPage();say('Taken down. It’s back in the waiting list.')},
  del:async(b,id)=>{if(!confirm('Delete this post for good?'))return;await api('posts/'+id,'DELETE');loaded=null;await deskPage();say('Deleted.')},
  read:(b,id)=>{const e=b.closest('li').querySelector('.peek');e.innerHTML=e.innerHTML?'':full(desk.find(p=>p.id===id),'h3')},
  edit:(b,id)=>{const {status,created,live_at,id:_,...doc}=desk.find(p=>p.id===id);D=structuredClone(doc);editing=id;const want=T[D.type].items(D);while(D.items.length<want.length&&['wrap','trade','talk'].includes(D.type))D.items.push(want[D.items.length]);location.hash='write'},
  out:async()=>{await api('logout','POST',{});editor=false;deskPage()},
  share:async()=>{const url=location.href;try{if(navigator.share)await navigator.share({url});else{await navigator.clipboard.writeText(url);$('[data-do=share]').textContent='Link copied'}}catch{}}};
const move=(n,d)=>{const a=D.items;[a[n],a[n+d]]=[a[n+d],a[n]];store.set();form();const dir=d<0?'up':'down',b=$(`[data-do=${dir}][data-n="${n+d}"]`);(b.disabled?$(`[data-do=${d<0?'down':'up'}][data-n="${n+d}"]`):b).focus()};
const start=el=>{box=el;
  el.addEventListener('click',async e=>{const b=e.target.closest('[data-do]');if(!b||b.disabled)return;const busy=['send','live','save','up1','down1','del'].includes(b.dataset.do);if(busy)b.disabled=true;
    try{await act[b.dataset.do](b,b.closest('[data-id]')?.dataset.id)}catch(err){say(err.message)}finally{if(busy)b.disabled=false}});
  el.addEventListener('input',e=>{const f=e.target.dataset.f;if(!f||!D)return;const p=f.split('.'),v=e.target.value;if(p[0]==='items')D.items[p[1]][p[2]]=v;else if(f==='y'||f==='w'){const was=T[D.type].title(D);D[f]=+v;if(D.title===was)D.title=T[D.type].title(D);
      const next=T[D.type].items(D),keep=D.items;if(!(D.type==='power'&&f==='w'))D.items=next.map((i,n)=>({...i,...((['wrap','trade'].includes(D.type)?keep[n]:keep.find(k=>k.k===i.k))||{})}));store.set();form();$(`[data-f="${f}"]`).focus();return}else D[f]=v;store.set()});
  el.addEventListener('submit',async e=>{e.preventDefault();if(e.target.id!=='login')return;try{await api('login','POST',{key:$('#key').value});await deskPage()}catch(err){say(err.message)}});
  load().then(ok=>{const p=posts[0],h=$('#latest');if(ok&&p&&h)h.innerHTML=`<a class="lead1" href="#press/${p.id}"><small>Latest: ${esc(label(p))}</small><b>${esc(p.title)}</b><span>By ${esc(p.by)}, ${when(p)}</span></a>`}).catch(()=>{})};
const route=(k,id)=>{if(k!=='write'&&editing){editing=null;D=null}return k==='write'?api('me').then(m=>{editor=m.editor}).catch(()=>{}).then(writePage):k==='desk'?deskPage():id?postPage(id):listPage()};
return{start,route}};
