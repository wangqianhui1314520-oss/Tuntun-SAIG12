'use strict';
const shapes={
  room:'M15 8a3 3 0 1 1-6 0 3 3 0 1 1 6 0ZM6.5 20v-1c0-5.8 11-5.8 11 0v1h-11ZM5.6 5.8a3 3 0 0 0 0 5.9M1 19v-1.8a4 4 0 0 1 3.5-3.4M18.4 5.8a3 3 0 0 1 0 5.9M23 19v-1.8a4 4 0 0 0-3.5-3.4',
  duo:'M13 12a3 3 0 1 1 0-6 3 3 0 1 1 0 6ZM6.5 12a3 3 0 1 1 0-6M9 20v-1.5c0-5.5 12-5.5 12 0V20ZM2 20v-2a4 4 0 0 1 4-3',
  notes:'M7 5H5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2M9 2h6a2 2 0 0 1 2 2v2H7V4a2 2 0 0 1 2-2Zm-1 9h8m-8 5h5',
  pause:'M7 5h2v14H7zM15 5h2v14h-2z',
  play:'M6 4v16l13-8Z',
  stop:'M5 5h14v14H5Z',
  copy:'M5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1M10 9h10a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H10a1 1 0 0 1-1-1V10a1 1 0 0 1 1-1Z',
  download:'M12 3v12m-5-5 5 5 5-5M4 15v4a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-4',
  mail:'M4 4h16a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Zm-2 2 10 7 10-7',
  book:'M12 6c-3-2-6-2-10-1v14q5-2 10 1 5-3 10-1V5c-4-1-7-1-10 1Zm0 0v14',
  card:'M4 4h16a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2ZM6 10h4m-4 4h2m6-3h4m-4 4h2',
  heart:'M12 21 4 13C-2 6 7 0 12 7 17 0 26 6 20 13Z',
  search:'M18 10a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0ZM16 16l5 5',
  guide:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0Zm-6-4-2.3 5.7L8 16l2.3-5.7L16 8Z',
  chat:'M21 11.5a9 9 0 0 1-9.5 9A10 10 0 0 1 7 19.4L3 21l1.3-4.3A9.05 9.05 0 1 1 21 11.5ZM8 10h8m-8 4h5',
  tune:'M3 6h5m4 0h9M3 12h10m4 0h4M3 18h3m4 0h11M8 4v4m9 2v4m-7 2v4',
  shield:'M12 2 3.5 5.5v5c0 5.4 3.8 9.2 8.5 11.5 4.7-2.3 8.5-6.1 8.5-11.5v-5ZM8 12l2.6 2.5L16 9',
  inbox:'M4.5 4h15L22 14v5a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1v-5ZM2.5 14H8l1.5 2h5l1.5-2h5.5M12 7v5m-2.5-2.5L12 12l2.5-2.5',
  check:'m5 12 4.5 4.5L19 7',
  lock:'M6 10h12a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2Zm1 0V7a5 5 0 1 1 10 0v3m-5 4v3',
  person:'M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0ZM4 21v-1a7 6 0 0 1 7-6h2a7 6 0 0 1 7 6v1',
  star:'m12 2 3 6 6.7 1-4.9 4.8L18 21l-6-3-6 3 1.2-7.2L2.3 9 9 8Z',
  building:'M5 21V3h11v18M2 21h20m-6-13h4v13M9 7h3m-3 4h3m-3 4h3',
  phone:'M7 2h10q2 0 2 2v16q0 2-2 2H7q-2 0-2-2V4q0-2 2-2Zm4 16h2',
  home:'m2 11 10-8 10 8m-18-1v10h6v-6h4v6h6V10',
  calendar:'M5 5h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2ZM8 3v4m8-4v4M3 10h18M8 14h2m4 0h2m-8 3h2',
  pin:'M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0Zm-5 0a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z',
  pay:'M20 8H5a2 2 0 0 1 0-4h13v4M3 6v12q0 2 2 2h15V8m0 4h-5v4h5',
  meet:'M14 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0ZM3 20a7 5 0 0 1 14 0m1-15q5 4 0 7m1 3q3 2 3 5',
  close:'m6 6 12 12M6 18 18 6',
  reset:'M3 10a9 9 0 1 1 2 8M3 4v6h6',
  link:'M14 3h7v7m0-7L11 13m-1-8H5q-2 0-2 2v12q0 2 2 2h12q2 0 2-2v-5',
  time:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM12 6v6l4 2',
  arrow:'M5 12h14m-6-6 6 6-6 6',
  send:'m21 3-7 18-3-8-8-3ZM11 13 21 3',
  plus:'M5 12h14M12 5v14',
  ban:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM5 5l14 14',
  info:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM12 11v6m0-10v.4',
  eye:'M2 12Q12-4 22 12Q12 28 2 12Zm13 0a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z',
  spark:'m10 4 2.1 6.1L18 12l-5.9 2L10 20l-2-6-6-2 6-1.9L10 4Zm9-2v6m-3-3h6m-3 11v5m-2.5-2.5h5',
};
const icon=(name,size=19)=>`<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${shapes[name]}"/></svg>`;
const box=(i,c='blue')=>`<span class="ibox ${c}">${icon(i,21)}</span>`;
const $=s=>document.querySelector(s);
const esc=s=>String(s).replace(/[&<>"']/g,k=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[k]));
const key=new URLSearchParams(location.hash.slice(1)).get('key');
const guest=location.search.includes('guest');
const openRoom=new URLSearchParams(location.search).get('room')==='1'&&!guest;
if(key){
 if(!guest)sessionStorage.setItem('tuntunOwner',key);
 history.replaceState(null,'',guest?'/?guest=1':openRoom?'/?room=1':'/');
}
const token=guest?'':sessionStorage.getItem('tuntunOwner');
const notices=new Set(['blocked','limited','topic']);
const statuses={clarified:['已追问','blue'],allow:['正常回复','mint'],deny:['保护隐私','purple'],pending:['等待确认','orange'],unknown:['谨慎回应','gray'],approved:['已同意','mint'],rejected:['已拒绝','rose'],expired:['已失效','gray']};
const tags=(txt,cls='blue')=>`<span class="tag ${cls}">${esc(txt)}</span>`;
const badge=status=>tags(...(statuses[status]||['提示','gray']));
const pages={
  chat:['chat','对话','在这里模拟来访者发消息，或打开访客端单独对话。'],
  room:['room','AI 会议室','让代理们轮流讨论，你可以随时插话或暂停。'],
  mode:['tune','授权设置','决定豚豚可以说什么，哪些事需要你点头。'],
  pending:['inbox','待我确认','逐项查看将要发出的回复。你的决定只对本次请求有效。'],
  guard:['shield','防骚扰','按联系人限制消息，拦截不想收到的话题。'],
};
const actions={pay:['pay','支出申请','orange'],meet:['meet','见面邀请','purple'],location:['pin','位置分享','blue'],field:['lock','资料分享','mint']};
const peers=['小禾','阿屿'];
// Drafts belong to one contact in this tab. Never persist visitor text in storage.
const drafts=new Map();
let page='chat', peer=peers[0], s, toastTimer, busy=false, seq=0;
function toast(msg,bad=false){
 const t=$('#toast');t.textContent=msg;t.className=bad?'show bad':'show';clearTimeout(toastTimer);toastTimer=setTimeout(()=>t.className='',2800);
}
async function api(path,body){
 const controller=new AbortController();
 const timeout=setTimeout(()=>controller.abort(),45000);
 let res,obj;
 try{
  res=await fetch('/api/'+path,{method:body?'POST':'GET',signal:controller.signal,headers:{...(token?{'Authorization':'Bearer '+token}:{}),...(body?{'Content-Type':'application/json'}:{})},body:body?JSON.stringify(body):undefined});
  obj=await res.json();
 }catch{
  throw new Error('连接中断，请检查本地服务和最新消息后再试。');
 }finally{clearTimeout(timeout)}
 if(!res.ok){
  const error=new Error(obj.error||'服务暂时不可用，请稍后重试。');
  error.status=res.status;
  throw error;
 }
 return obj;
}
const brand=`<div class="brand"><span><img src="/tuntun.svg" alt=""></span><strong>豚豚</strong><b>守护台</b></div>`;
const avatar=p=>`<span class="face ${p==='阿屿'?'purple':p==='小满'?'blue':'peach'}">${esc(p.at(-1))}</span>`;
const art=`<div class="art" aria-hidden="true"><div class="sun"></div><div class="waves"></div><div class="orbs"></div><img src="/tuntun.svg" alt=""><span>${icon('shield',33)}</span></div>`;
function frame(){
 const nav=k=>`<button data-nav="${k}">${icon(pages[k][0],20)}<span>${pages[k][1]}</span>${k==='pending'?'<b id="dot"></b>':''}</button>`;
 $('#app').className=s.owner?'owner':'guest';
 $('#app').innerHTML=s.owner?`<aside>${brand}<nav>
 <label>主人工作台</label>${['chat','room','mode','pending','guard'].map(nav).join('')}
</nav>
 <div class="account">${avatar('小满')}<div><strong>小满</strong><small>模拟主人</small></div>${icon('lock',17)}</div></aside>
 <main><header><div class="crumb">武汉市青年卡 <span>/</span> 主人授权与隐私边界 </div><div class="row"><button class="flat" data-action="guide" aria-haspopup="dialog">${icon('guide',17)}新手引导</button><button class="flat" data-action="reset">${icon('reset',16)}重置演示</button><a class="btn" href="/?guest=1" target="_blank" rel="noopener noreferrer">${icon('link',16)}打开访客端</a></div></header>
 <section><div id="heading"></div><div id="panel"></div></section></main>`:
 `<main><header>${brand}${tags('访客端 · 仅虚构数据','mint')}</header><section><div id="panel"></div></section></main>`;
}
// A walkthrough lives outside #panel: a background refresh never erases a
// visitor's draft or commits a walkthrough choice to the live inbox.
const seenGuide='tuntun.guide.v1';
function firstVisit(){
 try{return localStorage.getItem(seenGuide)!=='done'}catch{return true}
}
function showGuide(){
 if(!s?.owner||$('#guide'))return;
 const dialog=document.createElement('dialog');
 dialog.id='guide';
 dialog.setAttribute('aria-labelledby','guide-title');
 dialog.setAttribute('aria-describedby','guide-text');
 document.body.append(dialog);
 const sample=[['pay','垫付 20 元'],['meet','书店见面'],['location','分享位置']];
 const picked=new Set(['meet']);
 let step=0;
 const steps=[
  ['资料边界','你好，我是豚豚','在「授权设置」里对隐私助手说“别透露爱好和位置”，两项就会一起保密。你也可以手动决定，哪些信息需要先问过你。'],
  ['逐项确认','一条消息，可以只答应一件事','试着点选上面的示例。真正收到邀请时，在「待我确认」预览每一条回复，再决定是否发出去。'],
  ['双端对话','换到访客端，看看对方收到什么','在「对话」里模拟来信，或点「打开访客端」单独发消息。遇到打扰，可在「防骚扰」中拉黑联系人、限制频率或屏蔽话题。']
 ];
 function illustration(){
  if(step===0)return `${art}<div class="float-chip chip-left">${icon('check',17)}爱好可聊</div><div class="float-chip chip-right">${icon('lock',15)}手机保密</div>`;
  if(step===1)return `<div class="example"><div class="sample-quote">“先垫 20 元，今晚七点书店见，再发个定位。”</div>
   <div class="sample-choices">${sample.map(([id,text])=>`<button type="button" data-choice="${id}" aria-pressed="${picked.has(id)}">${icon(actions[id][0],21)}${text}<span>${icon('check',12)}</span></button>`).join('')}</div></div>`;
  const selected=sample.filter(([id])=>picked.has(id)).map(([,label])=>label);
  const reply=selected.length?'这次主人同意：'+selected.join('、')+'。':'主人没有同意这次的请求。';
  return `<div class="tour-preview"><div>${icon('eye',16)}访客视角 · 示例</div><div><img src="/tuntun.svg" alt=""><span>${reply}</span></div></div>`;
 }
 function paint(){
  const [tag,title,desc]=steps[step];
  dialog.innerHTML=`<div class="guide-image">${illustration()}</div>
   <div class="guide-copy"><div class="guide-tag">${icon('guide',16)}${tag} <span>${step+1} / 3</span></div>
   <h2 id="guide-title" tabindex="-1">${title}</h2><p id="guide-text">${desc}</p>
   <div class="guide-controls"><button class="flat" data-tour="skip">跳过引导</button>
   ${step?'<button class="btn" data-tour="back">上一步</button>':''}
   <button class="primary" data-tour="next">${step===2?'开始使用':'下一步'} ${icon('arrow',17)}</button></div></div>`;
  if(dialog.open)$('#guide-title').focus({preventScroll:true});
 }
 dialog.addEventListener('click',ev=>{
  ev.stopPropagation();
  const btn=ev.target.closest('button');if(!btn)return;
  const {tour,choice}=btn.dataset;
  if(choice){
   if(picked.has(choice))picked.delete(choice);else picked.add(choice);
   btn.setAttribute('aria-pressed',String(picked.has(choice)));
   return;
  }
  if(tour==='skip'||(tour==='next'&&step===2)){dialog.close();return}
  step+=tour==='next'?1:-1;paint();
 });
 dialog.addEventListener('close',()=>{
  try{localStorage.setItem(seenGuide,'done')}catch{}
  dialog.remove();
  if(!document.activeElement||document.activeElement===document.body)$('#entry')?.focus({preventScroll:true});
 },{once:true});
 paint();dialog.showModal();$('#guide-title').focus({preventScroll:true});
}
function heading(){
 if(!s.owner)return;
 document.querySelectorAll('[data-nav]').forEach(n=>n.classList.toggle('active',n.dataset.nav===page));
 $('#dot').textContent=s.pending.length||'';
 const roomLink=$('nav [data-nav=room]');
 roomLink.classList.toggle('needs-you',!!s.room?.tickets?.length);
 roomLink.title=s.room?.tickets?.length?'会议中有待确认请求':'AI 会议室';
 let right=page==='room'?RoomUI.heading():page==='mode'?`<div class="saved">${icon('check',16)} 更改即时生效</div>`:
 page==='pending'?`<button class="btn" data-nav="chat">${icon('chat',16)}返回对话</button>`:
 page==='chat'?`<button class="btn" data-nav="mode">${icon('tune',16)}调整授权</button>`:'';
 $('#heading').innerHTML=`<div><h1>${pages[page][1]}</h1><p>${pages[page][2]}</p></div>${right}`;
}
const rowHead=(name,right='')=>`<div class="card-head"><h2>${name}</h2>${right}</div>`;
const hint=msg=>`<div class="hint">${icon('info',16)}<div>${msg}</div></div>`;
// Privacy assistant state belongs to this owner tab only, not to visitor chat.
const commonFields=['nickname','hobby','building','phone','room','schedule','location'];
const groupLabels={'个人资料':'个人','联系方式':'联系','校园信息':'校园','住宿与行踪':'住宿与位置','私密信息':'私密'};
const fieldIcons={nickname:'person',hobby:'star',building:'building',phone:'phone',room:'home',schedule:'calendar',location:'pin',realname:'person',gender:'person',birthday:'calendar',age:'time',wechat:'chat',qq:'chat',email:'mail',school:'building',major:'book',classroom:'meet',student_id:'card',grades:'book',address:'home',idcard:'card',bank:'pay',health:'heart',family:'meet'};
const groupColors={'个人资料':'blue','联系方式':'purple','校园信息':'orange','住宿与行踪':'mint','私密信息':'rose'};
const suggested=['隐藏爱好和位置','联系方式都保密','哪些可以公开？'];
function blankPrivacy(){return {messages:[],draft:'',group:'常用',matched:[],context:[],query:'',working:false}}
let privacy=blankPrivacy();
function fieldRows(){
 const {group,query,matched}=privacy;
 const q=query.trim().toLowerCase();
 let rows=s.fields.filter(f=>q?[f.label,f.group,f.key].some(txt=>txt.toLowerCase().includes(q)):
  group==='常用'?commonFields.includes(f.key):group==='匹配'?matched.includes(f.key):group===f.group);
 if(!q&&group==='常用')rows.sort((a,b)=>commonFields.indexOf(a.key)-commonFields.indexOf(b.key));
 if(!rows.length)return '<p class="nothing">没有找到对应资料，试试其他名称。</p>';
 const labels={public:'可直接说',ask:'每次问我',private:'不透露'};
 return rows.map(f=>`<div class="fieldrow" data-field="${f.key}">${box(fieldIcons[f.key]||'lock',groupColors[f.group])}<div class="fill"><strong>${esc(f.label)}</strong><small>${esc(f.value)}</small></div>
 <div class="modes">${Object.entries(labels).map(([m,l])=>{
 const dis=m==='public'&&!['nickname','hobby'].includes(f.key);
 return `<button data-key="${f.key}" data-mode="${m}" aria-pressed="${m===f.mode}" aria-label="${esc(f.label)}：${l}" class="${m===f.mode?m:''}" ${dis?'disabled title="此项需逐次确认或保密"':''}>${dis?icon('lock',12):''}${l}</button>`}).join('')}</div></div>`).join('');
}
function fieldGroupMenu(){
 const groups=['常用',...new Set(s.fields.map(f=>f.group))];
 return groups.map(g=>`<button data-group="${esc(g)}" aria-pressed="${!privacy.query&&g===privacy.group}">${esc(groupLabels[g]||g)}</button>`).join('');
}
function updateTable(){
 if(!$('#field-list'))return;
 $('#group-menu').innerHTML=fieldGroupMenu();
 $('#field-list').innerHTML=fieldRows();
 $('#field-list').scrollTop=0;
 $('#field-count').textContent=s.fields.filter(f=>f.mode==='private').length+' / '+s.fields.length+' 项保密';
 const show=privacy.group==='匹配'&&!privacy.query;
 $('#match-bar').hidden=!show;
 $('#match-bar span').textContent='本次匹配 · '+privacy.matched.length+' 项';
}
function transcript(){
 const list=privacy.messages.map(m=>{
  if(m.mine)return `<div class="owner-said">${esc(m.text)}</div>`;
  const labels=m.matched?.map(key=>s.fields.find(f=>f.key===key)?.label).filter(Boolean)||[];
  const pills=labels.slice(0,6).map(l=>`<span>${esc(l)}</span>`).join('')+(labels.length>6?`<span>+${labels.length-6}</span>`:'');
  return `<div class="assistant-said"><div>${esc(m.text)}</div>${labels.length?`<button data-show-fields="${m.matched.join(',')}" class="result-fields" aria-label="查看这 ${labels.length} 项资料">${pills}${icon('arrow',15)}</button>`:''}</div>`;
 }).join('');
 return (list||'<p class="assistant-tip">说出想保密的资料类型，或问问哪些信息可以公开。</p>')+(privacy.working?thinking('隐私助手正在回复'):'');
}
function modes(){
 return `<div class="grid settings"><div class="card fields">
 <div class="card-head"><h2>资料权限 <span id="field-count"></span></h2><label class="field-filter">${icon('search',16)}<input type="search" id="field-filter" maxlength="30" value="${esc(privacy.query)}" placeholder="搜索资料" aria-label="搜索资料"></label></div>
 <div id="group-menu" aria-label="资料分组"></div>
 <div id="match-bar" hidden>${icon('spark',15)}<span class="fill"></span><button data-group="常用">返回常用 ${icon('close',14)}</button></div>
 <div class="table-head"><span>资料与虚构示例</span><span>对外回复权限</span></div>
 <div id="field-list"></div>
 ${hint('灰色锁定项不能直接公开。更改权限会撤销待确认请求，已发送的消息不会撤回。')}</div>
 <div class="privacy-stack">
 <div class="card privacy-card">
 <div class="assistant-title"><div><h2>${icon('spark',21)}AI 隐私助手</h2><p>${icon('lock',13)}仅主人可见</p></div>${art}</div>
 <div class="assistant-body">
 <div id="privacy-chat" role="log" aria-label="与隐私助手的对话" aria-live="polite">${transcript()}</div>
 <div class="suggested">${suggested.map((t,i)=>`<button data-suggest="${i}">${t}</button>`).join('')}</div>
 <form id="privacy-form"><textarea id="privacy-entry" aria-label="隐私助手消息" rows="2" maxlength="300" placeholder="例如：别透露昵称、住处和课表">${esc(privacy.draft)}</textarea>
 <div><small>只写类型，不填真实信息</small><button type="submit" class="primary" aria-label="发送给隐私助手">${icon('send',16)}发送</button></div></form>
 </div></div>
 <div class="card policy-note"><h3>${icon('shield',18)}授权始终由你决定</h3><p>助手只会收紧权限。要重新分享，请在资料列表手动调整。涉及花钱、见面或分享位置，仍需逐次确认。</p></div>
 </div></div>`;
}
function scrollPrivacy(){
 const log=$('#privacy-chat');if(log)log.scrollTop=log.scrollHeight;
}
function showFields(keys){
 privacy.matched=keys;privacy.group='匹配';privacy.query='';
 $('#field-filter').value='';
 updateTable();
}
function drawPrivacy(){
 if(!$('#privacy-chat'))return;
 $('#privacy-chat').innerHTML=transcript();
 $('#privacy-form button').disabled=privacy.working;
 $('#privacy-entry').readOnly=privacy.working;
 scrollPrivacy();
}
async function talkPrivacy(){
 const entry=$('#privacy-entry'),draft=entry.value,text=draft.trim();
 if(!text)return;
 privacy.messages.push({mine:true,text});
 privacy.draft='';entry.value='';
 privacy.working=true;drawPrivacy();
 let reply;
 try{
  reply=await api('privacy',{text,context:privacy.context});
  privacy.messages.push(reply);privacy.context=reply.matched;
 }catch(err){
  privacy.messages.pop();
  privacy.draft=entry.value=draft;
  if(err.status===409)privacy.context=[];
  throw err;
 }finally{
  privacy.working=false;privacy.messages=privacy.messages.slice(-24);
  drawPrivacy();entry.focus({preventScroll:true});
 }
 await refresh();
 if(reply.matched.length)showFields(reply.matched);
}
function thinking(label){
 return `<div class="thinking" role="status"><span class="spinner" aria-hidden="true"></span>${label}…</div>`;
}
function messages(outgoing){
 const rows=s.chat.filter(m=>!notices.has(m.status));
 if(outgoing)rows.push(outgoing);
 if(!rows.length)return `<div class="empty intro">${art}<h2>你好，我是豚豚</h2><p>我可以聊聊公开的爱好。<br>需要主人决定的事，我会先问过主人。</p></div>`;
 return rows.map(m=>{
  const mine=m.role==='peer';
  const notice=m.status==='expired'?'系统提示':['approved','rejected','clarified'].includes(m.status)?'主人决定':'';
  const face=notice?icon('shield',18):'<img src="/tuntun.svg" alt="">';
  return `<div class="msg ${mine?'peer':'tuntun'}">${mine?avatar(peer):`<span class="face blue">${face}</span>`}
   <div><div class="meta">${mine?peer:notice||'豚豚'} <time>${esc(m.time.slice(0,5))}</time>${m.status?badge(m.status):''}</div><div class="bubble">${esc(m.text)}</div></div></div>`;
 }).join('')+(outgoing?thinking('豚豚正在回复'):'');
}
function drawChat(outgoing){
 $('#messages').innerHTML=messages(outgoing);
 scrollChat();
}
function tray(){
 if(!s.pending.length)return '';
 const rows=s.pending.slice(0,3).map(t=>{
  const [i,,color]=actions[t.kind];
  return `<div class="rule">${box(i,color)}<div class="fill"><strong>${esc(t.detail.split('｜')[0])}</strong><small>来自${esc(t.peer)}</small></div><span class="timer" data-time="${t.expires}"></span></div>`;
 }).join('');
 return `<div class="card tray"><div class="tray-title"><div><h2>主人收件箱</h2><p>有 ${s.pending.length} 项请求等你确认</p></div>${art}</div>
 <div class="mini">${rows}<button class="primary wide" data-nav="pending">逐项确认 ${icon('arrow',16)}</button></div></div>`;
}
function chat(){
 return `<div class="grid chatgrid"><div class="card chat">
 <div class="chatbar"><div class="face blue"><img src="/tuntun.svg" alt=""></div><div class="fill"><h2>豚豚${s.ai?.enabled?`<span class="ai-label">${icon('spark',14)}AI 识别</span>`:''}</h2><small><i></i> ${s.owner && !s.ai?.enabled ? '仅浏览 · 重启输入密钥可对话' : '主人的沟通助手'}</small></div>
 ${s.owner?`<div class="peerselect"><span>模拟来访者</span><select aria-label="模拟来访者" id="peer">${peers.map(p=>`<option ${peer===p?'selected':''}>${p}</option>`).join('')}</select></div>`:`<strong>我是 · ${peer}</strong>`}</div>
 <div id="messages" role="log" aria-label="与豚豚的对话">${messages()}</div>
 <div class="compose">
 <form id="send"><textarea id="entry" rows="2" maxlength="300" aria-label="访客消息" placeholder="以${peer}的身份发消息，请使用虚构信息…">${esc(drafts.get(peer)||'')}</textarea><button class="primary" type="submit">${icon('send',16)}发送</button></form>
 <div class="tips"><span>Enter 发送 · Shift + Enter 换行</span><span>${s.owner?`每人 ${s.window} 秒内最多 ${s.limit} 条`:'请勿输入真实个人信息'}</span></div></div></div>
 ${s.owner?`<div class="stack" id="tray">${tray()}</div>`:''}</div>`;
}
function tickets(){
 return s.pending.length?`<div class="tickets">${s.pending.map(t=>{
 let [i,title,c]=actions[t.kind], [name,...phrase]=t.detail.split('｜对方原话：');
 return `<div class="card ticket"><div class="row">${box(i,c)}<h2 class="fill">${title}</h2><span class="timer" data-time="${t.expires}"></span></div><h3>${esc(name)}</h3>
 <label>${t.peer} 的原话</label><div class="quote">${esc(phrase.join('｜对方原话：'))}</div>
 <div class="outbox"><label>${icon('eye',15)} 同意后仅发送这段话</label><div>${esc(t.preview)}</div></div>
 <div class="row"><button class="btn" data-no="${t.id}">拒绝</button><button class="primary" data-yes="${t.id}">${t.clarify?'仅追问细节':'同意这一次'}</button></div></div>`}).join('')}</div>
 ${hint('每张卡单独生效，120 秒未处理自动失效。仅模拟发送回复，不发生转账，不读取设备定位。')}
`:
 `<div class="card empty full">${art}<h2>没有待确认的请求</h2><p>新的支出、见面和位置请求会出现在这里。</p><button class="primary" data-nav="chat">返回对话 ${icon('arrow',17)}</button></div>`;
}


function guard(){
 return `<div class="grid guard">
 <div class="card contacts">${art}<div class="pad"><h2>${box('ban','rose')}联系人黑名单</h2><p>拉黑后，来信不再送达，未处理的请求同时失效。</p>
 ${peers.map(p=>`<div class="contact">${avatar(p)}<strong class="fill">${p}</strong>${s.blocked.includes(p)?tags('已拉黑','rose'):tags('可联系','mint')}<button class="btn" data-block="${p}">${s.blocked.includes(p)?'解除拉黑':'拉黑'}</button></div>`).join('')}</div>
 </div><div class="stack"><div class="card pad"><h2>${box('time')}发送频率</h2><p>按人分别统计。超出上限后暂时拦截，窗口滑过后自动恢复。</p>
 <form id="rate" class="row">每人<input type="number" id="window" aria-label="秒数" min="1" max="600" required value="${s.window}">秒内最多<input type="number" id="limit" aria-label="条数" min="1" max="30" required value="${s.limit}">条<button class="btn" type="submit">保存限频</button></form></div>
 <div class="card pad"><h2>${box('chat','purple')}敏感话题</h2><p>命中任一话题即拦截，消息正文不进入聊天记录。</p>
 <div class="words">${s.topics.map((t,i)=>`<button data-remove="${i}" aria-label="移除${esc(t)}">${esc(t)} ${icon('close',14)}</button>`).join('')}</div>
 <form id="topic" class="row"><input class="fill" id="newtopic" aria-label="新增话题" placeholder="输入想拦截的话题" maxlength="20" required><button type="submit" class="btn">${icon('plus',16)}添加</button></form></div>
 ${hint('更改限频或话题规则会撤销所有待确认请求。修改限频还会重新计数。')}</div></div>`;
}
function timers(){
 document.querySelectorAll('[data-time]').forEach(n=>{const t=Math.max(0,Math.ceil(Number(n.dataset.time)-Date.now()/1000));n.textContent=`剩余 ${t}s`;});
}
function scrollChat(){if($('#messages'))$('#messages').scrollTop=$('#messages').scrollHeight}
function render(){
 heading();
 $('#panel').innerHTML=({mode:modes,chat,pending:tickets,guard,room:RoomUI.view})[page]();
 if(page==='room')RoomUI.mounted();
 if(page==='mode'){updateTable();scrollPrivacy()}
 timers();scrollChat();
}
async function refresh(full=false,target=peer){
 const n=++seq;const latest=await api('state?peer='+encodeURIComponent(target));
 if(n!==seq)return;
 if(latest.peer!==target)throw new Error('会话已切换，请重新打开对话。');
 const before=s; s=latest;peer=target;
 if(!before){if(openRoom&&s.owner)page='room';frame();full=true}
 if(full){render();return}
 if(JSON.stringify(before)===JSON.stringify(s))return;
 heading();
 if(page==='chat'){
  if(JSON.stringify(s.chat)!==JSON.stringify(before.chat))drawChat();
  if(s.owner)$('#tray').innerHTML=tray();
 }else if(page==='guard'){
  const rules=state=>JSON.stringify([state.limit,state.window,state.blocked,state.topics]);
  if(rules(before)!==rules(s))render();
 }else if(page==='mode'){
  if(JSON.stringify(before.fields)!==JSON.stringify(s.fields))updateTable();
 }else if(page==='pending'){
  render();
 }else if(page==='room'){
  RoomUI.update(before);
 }
 timers();
}
const navigate=k=>{
 if(s.owner&&(k==='room'||page==='room'))history.replaceState(null,'',k==='room'?'/?room=1':'/');
 page=k;render();window.scrollTo(0,0)
};
async function act(action){
 if(busy)return toast('正在处理上一个请求，请稍候。');
 busy=true;++seq;
 try{await action()}catch(err){toast(err.message,true);await refresh().catch(()=>{})}finally{busy=false}
}
async function post(path,body,msg){
 const r=await api(path,body);await refresh(true);if(msg)toast(msg);return r;
}
async function chatTask(button,label,run){
 const controls=document.querySelectorAll('.chatgrid :is(button,select):enabled');
 const content=button.innerHTML;
 controls.forEach(c=>c.disabled=true);
 button.setAttribute('aria-busy','true');
 button.innerHTML=`<span class="spinner" aria-hidden="true"></span>${label}`;
 try{await run()}finally{
  button.innerHTML=content;
  button.removeAttribute('aria-busy');
  controls.forEach(c=>c.disabled=false);
 }
}
async function send(text){
 if(!text.trim())return;
 const entry=$('#entry'),target=peer;
 const now=()=>new Date().toTimeString().slice(0,8);
 const outgoing={role:'peer',text:text.trim(),status:'',time:now()};
 await chatTask($('#send button'),'处理中',async()=>{
  entry.readOnly=true;entry.value='';
  drawChat(outgoing);
  try{
   const reply=await api('send',{peer:target,text});
   drafts.delete(target);
   if(notices.has(reply.status))toast(reply.text,true);
   else if(target===peer){
    // A successful POST is final even if the next history refresh fails.
    s.chat.push(outgoing,{role:'tuntun',text:reply.text,status:reply.status,time:now()});
   }
  }catch(err){
   drafts.set(target,text);
   entry.value=text;
   throw err;
  }finally{
   entry.readOnly=false;
   if(target===peer){drawChat();entry.focus({preventScroll:true})}
  }
  await refresh();
 });
}
function configure(topics,limit=s.limit,window=s.window){
 return post('configure',{limit,window,topics},'防骚扰规则已保存');
}
document.addEventListener('click',event=>{
 const b=event.target.closest('button');if(!b||b.disabled||b.type==='submit'&&b.form)return;
 const d=b.dataset;
 act(async()=>{
 if(d.nav)navigate(d.nav);
 else if(b.closest('#room'))await RoomUI.click(b);
 else if(d.action==='guide')showGuide();
 else if(d.action==='reset'){
 if(confirm('恢复默认授权和防骚扰设置，并清空本次对话、会议和所有待确认请求？')){
  await api('reset',{});
  drafts.clear();privacy=blankPrivacy();RoomUI.reset();page='chat';peer=peers[0];history.replaceState(null,'','/');
  s.chat=[];s.pending=[];render();window.scrollTo(0,0);
  await refresh(true);toast('已恢复默认设置');
 }
 }
 else if(d.group){privacy.group=d.group;privacy.query='';$('#field-filter').value='';updateTable()}
 else if(d.showFields){showFields(d.showFields.split(','));$('.fields').scrollIntoView({block:'nearest'})}
 else if(d.suggest!==undefined){
  const entry=$('#privacy-entry');privacy.draft=entry.value=suggested[Number(d.suggest)];entry.focus();
 }
 else if(d.mode){
  const top=$('#field-list').scrollTop;
  await api('mode',{key:d.key,mode:d.mode});await refresh();$('#field-list').scrollTop=top;
  toast('授权设置已生效');
 }
 else if(d.yes||d.no){await post('decide',{id:d.yes||d.no,approve:!!d.yes},d.yes?'仅发送了预览中的回复':'已拒绝本次请求')}
 else if(d.block){const blocked=!s.blocked.includes(d.block);await post('block',{peer:d.block,blocked},blocked?'已拉黑该联系人':'已解除拉黑')}
 else if(d.remove!==undefined){await configure(s.topics.filter((_,i)=>i!==Number(d.remove)))}
 });
});
document.addEventListener('input',e=>{
 if(e.target.closest('#room'))RoomUI.input(e.target);
 if(e.target.id==='entry')drafts.set(peer,e.target.value);
 if(e.target.id==='privacy-entry')privacy.draft=e.target.value;
 if(e.target.id==='field-filter'){privacy.query=e.target.value;updateTable()}
});
document.addEventListener('change',e=>{
 if(e.target.closest('#room'))return RoomUI.input(e.target);
 if(e.target.id!=='peer')return;
 const select=e.target,target=select.value,entry=$('#entry');
 // Keep the current name and history together until the next contact loads.
 select.value=peer;
 if(busy||target===peer)return;
 act(async()=>{
  select.disabled=true;entry.readOnly=true;
  try{await refresh(true,target)}
  finally{select.disabled=false;entry.readOnly=false}
 });
});
document.addEventListener('submit',e=>{
 e.preventDefault();
 const id=e.target.id;
 act(async()=>{
 if(e.target.closest('#room'))return RoomUI.submit(id);
 if(id==='send')await send($('#entry').value);
 if(id==='privacy-form')await talkPrivacy();
 if(id==='rate')await configure(s.topics,Number($('#limit').value),Number($('#window').value));
 if(id==='topic')await configure([...s.topics,$('#newtopic').value.trim()]);
 });
});
document.addEventListener('keydown',e=>{
 if(e.target.id==='room-entry'&&e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();e.target.form.requestSubmit()}
 if(e.target.id==='entry'&&e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();$('#send').requestSubmit()}
 if(e.target.id==='privacy-entry'&&e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();$('#privacy-form').requestSubmit()}
});
refresh(true).then(()=>{
 if(s.owner&&!openRoom&&firstVisit())showGuide();
 setInterval(()=>{timers();if(!busy&&!document.hidden)refresh().catch(()=>toast('本地服务已断开，请检查启动窗口。',true))},1100);
 document.addEventListener('visibilitychange',()=>{if(!busy&&!document.hidden)refresh().catch(()=>{})});
}).catch(err=>{$('#app').innerHTML=`<div class="loading">${esc(err.message)} 请重新打开启动窗口中的网址。</div>`});
