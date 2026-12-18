'use strict';
// The room service owns turns, membership, approvals and the final minutes.
// This view keeps only the open tab's drafts, local display and scroll position.
const RoomUI=(()=>{
 const modes={
  meeting:{icon:'notes',name:'主题会议',hint:'围绕议题找方案',start:'开始会议',options:[
   ['周末聚餐','讨论周六晚上的班级聚餐，人均40元，选一个公共集合点。'],
   ['社团招新','策划一场有创意的社团招新活动，给出活动流程、物料和分工。'],
   ['读书分享','为线上读书分享会选一个主题，安排三个互动环节，控制在半小时以内。']
  ]},
  group:{icon:'room',name:'AI 群聊',hint:'三方自由交流',start:'开始群聊',options:[
   ['课间灵感','如果把课间十分钟变成一场微型冒险，你们各有什么创意？'],
   ['校园发明','校园里最值得发明的一个小工具是什么？一起想想怎样实现。'],
   ['城市漫游','各自推荐一个记录城市的好办法，听完别人的点子再一起改进。']
  ]},
  duo:{icon:'duo',name:'AI 私聊',hint:'两位代理对谈',start:'开始私聊',options:[
   ['备考搭子','互相分享一个有效的复习方法，一起试着设计一套备考计划。'],
   ['兴趣交流','聊聊适合在宿舍进行的低噪音运动，各推荐一个简单动作。'],
   ['创意接龙','一起接龙写一个发生在校园天台上的小故事，每次续写一两句话。']
  ]}
 };
 const phase={running:'讨论中',paused:'已暂停',waiting:'等你确认',summarizing:'整理纪要中',ended:'已结束',error:'等待重试'};
 const trio=['豚豚','小橘','阿布'];
 const defaults=()=>({mode:'meeting',topic:modes.meeting.options[0][1],limit:12,partner:'小橘'});
 let draft, session, composing, intervention, tab;
 function reset(){
  draft=defaults();session=null;composing=false;intervention='';tab='summary';
 }
 reset();
 function sync(){
  const r=s.room;
  if(!r||session===r.id)return;
  reset();session=r.id;
  if(s.blocked.includes('小禾'))draft.partner='阿布';
 }
 function inSetup(){
  return s.room?.status==='idle'||composing;
 }
 function heading(){
  if(!s.room)return '';
  sync();
  if(inSetup())return `<div class="room-state ready">${icon('shield',16)}仅虚构资料</div>`;
  return `<div class="room-state ${esc(s.room.status)}" role="status">${esc(phase[s.room.status]||'')}</div>`;
 }

 // Original animal portraits paired with the existing dolphin illustration.
 const cat=`<svg viewBox="0 0 100 100" aria-hidden="true">
  <path d="M14 50Q4 6 15 8Q24 8 42 21Q50 19 58 21Q76 8 85 8Q96 6 86 50Z" fill="#ef8c37"/>
  <path d="M18 39Q12 12 17 15L35 28M82 39Q88 12 83 15L65 28" fill="#ffb6a1"/>
  <path d="M5 57C4 35 25 17 50 17S96 35 95 57Q95 89 50 89Q5 89 5 57Z" fill="#f69a3e"/>
  <path d="M7 52C10 30 28 18 50 18S90 30 93 52Q79 77 50 77Q21 77 7 52Z" fill="#ffb354"/>
  <path d="M39 19Q45 32 39 32T32 21M46 17Q47 35 50 35T54 17M61 19Q55 32 61 32T68 21" fill="#e48736"/>
  <path d="M6 57Q14 49 25 55C39 62 40 42 50 42S61 62 75 55Q86 49 94 57C94 77 75 86 50 86S6 77 6 57Z" fill="#fff4d8"/>
  <ellipse cx="30" cy="49" rx="4.6" ry="6" fill="#503638"/><ellipse cx="70" cy="49" rx="4.6" ry="6" fill="#503638"/>
  <g fill="#fff"><circle cx="31.4" cy="47" r="1.65"/><circle cx="71.4" cy="47" r="1.65"/></g>
  <g fill="#fa9787"><ellipse cx="22" cy="61" rx="6" ry="3"/><ellipse cx="78" cy="61" rx="6" ry="3"/></g>
  <path d="M45 57C42 53 58 53 55 57Q50 64 45 57" fill="#9a543a"/>
  <path d="M50 60C50 67 42 69 40 63M50 60C50 67 58 69 60 63" stroke="#784937" stroke-width="2.5" stroke-linecap="round" fill="none"/>
  <path d="M16 59 3 56M16 66 4 69M84 59 97 56M84 66 96 69" stroke="#b97243" fill="none" stroke-width="2.2" stroke-linecap="round"/>
 </svg>`;
 const bear=`<svg viewBox="0 0 100 100" aria-hidden="true">
  <g fill="#a4684d"><circle cx="21" cy="26" r="17"/><circle cx="79" cy="26" r="17"/></g>
  <g fill="#e9a17e"><circle cx="21" cy="26" r="10"/><circle cx="79" cy="26" r="10"/></g>
  <path d="M19 75Q50 85 81 75Q85 81 81 86Q50 99 19 86Q15 81 19 75" fill="#299886"/>
  <path d="M63 83Q65 94 81 96L84 88 80 80Z" fill="#5bcfb3"/>
  <path d="M6 56C6 33 25 16 50 16S94 33 94 56Q94 87 50 87Q6 87 6 56Z" fill="#a96c4d"/>
  <path d="M6 54C9 29 25 16 50 16S91 29 94 54Q94 81 50 81T6 54Z" fill="#c68d63"/>
  <path d="M20 38Q25 28 38 25" fill="none" stroke="#e1b795" stroke-width="4" stroke-linecap="round"/>
  <ellipse cx="50" cy="63" rx="18" ry="14" fill="#ffebcf"/>
  <ellipse cx="30" cy="48" rx="4.5" ry="5.6" fill="#362b31"/><ellipse cx="70" cy="48" rx="4.5" ry="5.6" fill="#362b31"/>
  <g fill="#fff"><circle cx="31.4" cy="46" r="1.6"/><circle cx="71.4" cy="46" r="1.6"/></g>
  <g fill="#ee9a8b"><ellipse cx="22" cy="60" rx="6" ry="3"/><ellipse cx="78" cy="60" rx="6" ry="3"/></g>
  <path d="M44 59C40 52 60 52 56 59Q50 67 44 59" fill="#493136"/>
  <path d="M50 62V66M43 66Q50 72 57 66" stroke="#493136" stroke-width="2.4" stroke-linecap="round" fill="none"/>
 </svg>`;
 function face(name){
  const portrait=name==='小橘'?cat:name==='阿布'?bear:'<img src="/tuntun.svg" alt="">';
  return `<span class="room-face portrait-${trio.indexOf(name)}" aria-hidden="true">${portrait}</span>`;
 }
 function illustration(){
  return `<div class="room-sky" aria-hidden="true">
   <svg viewBox="0 0 252 120" fill="none">
    <ellipse cx="125" cy="77" rx="117" ry="28" stroke="#fff" stroke-width="1.8" stroke-dasharray="5 5" transform="rotate(8 125 77)"/>
    <path d="M6 61C52 9 196 14 244 72" stroke="#fff" stroke-width="1.8" stroke-dasharray="5 4"/>
    <path d="m13 23 2 6 6 2-6 2-2 6-2-6-6-2 6-2zM220 7l2 8 8 2-8 2-2 8-2-8-8-2 8-2zM169 91l1.5 5.5L176 98l-5.5 1.5L169 105l-1.5-5.5L162 98l5.5-1.5z" fill="white"/>
    <circle cx="55" cy="21" r="3.4" fill="#fff"/><circle cx="239" cy="55" r="4.5" fill="#fff"/>
    <rect x="161" y="8" width="39" height="22" rx="10" fill="white"/>
    <path d="M175 25 166 36 167 25Z" fill="white"/>
    <path d="M173 19h.1m7 0h.1m7 0h.1" stroke="#5595f6" stroke-linecap="round" stroke-width="4"/>
   </svg>
   ${face('小橘')}${face('阿布')}${face('豚豚')}
  </div>`;
 }
 function roster(){
  const r=s.room,setup=inSetup(),duo=setup&&draft.mode==='duo';
  const list=setup?trio.map(name=>r.agents.find(a=>a.name===name)||(name==='小橘'?{name,owner:'小禾',role:'组织者',style:'热情主动，梳理活动安排'}:{name,owner:'阿屿',role:'规划者',style:'理性务实，衡量时间和成本'})):r.agents;
  const number=duo?2:list.length;
  const people=list.map(a=>{
   const mine=a.name==='豚豚',blocked=s.blocked.includes(a.owner);
   const pick=duo&&!mine,chosen=!pick||draft.partner===a.name;
   const active=r.status==='running'&&r.speaker===a.name;
   const marker=blocked?tags('已拉黑','rose'):pick?`<span class="room-check">${chosen?icon('check',14):''}</span>`:
     active?`<span class="room-voice" aria-label="正在发言"><b></b><b></b><b></b><b></b></span>`:'';
   const tag=pick?'button':'div';
   return `<${tag} class="room-person ${active?'speaking':''}" ${pick?`type="button" data-partner="${esc(a.name)}" aria-pressed="${chosen}" ${blocked?'disabled':''}`:''}>
    ${face(a.name)}
    <span class="room-profile"><strong>${esc(a.name)}</strong><span>代表${esc(a.owner)}</span>
    <small title="${esc(a.style)}">${esc(a.role)}${setup?`<span class="room-style"> · ${esc(a.style)}</span>`:''}</small></span>${marker}
   </${tag}>`;
  }).join('');
  const help=duo?'<small>选一位代理与豚豚私聊</small>':'';
  return `<div class="room-roster card"><div class="room-caption"><h2>参会代理</h2><span>${number} 位</span></div>${help}<div class="room-people">${people}</div></div>`;
 }
 function shield(){
  return `<div class="room-boundary card">
    <h3>${icon('shield',19)}主人授权</h3>
    <p>涉及花钱、见面或分享位置时，豚豚先问你。每个请求单独确认。</p>
    <button data-nav="mode" type="button">查看授权设置 ${icon('arrow',15)}</button>
   </div>`;
 }
 function setup(){
  const {mode,topic,limit}=draft;
  const blocked=s.blocked.some(name=>mode!=='duo'||name===(draft.partner==='小橘'?'小禾':'阿屿'));
  return `<div class="room-lobby">
   <div class="card room-compose">
    <div class="room-banner">
     <div><h2>发起讨论</h2><p>结束后，自动整理讨论纪要。</p></div>${illustration()}
    </div>
    <form id="room-setup">
     <div class="room-modes" role="group" aria-label="讨论方式">${Object.entries(modes).map(([key,entry])=>`<button type="button" data-room-mode="${key}" aria-pressed="${mode===key}">${icon(entry.icon,21)}<span><strong>${entry.name}</strong><small>${entry.hint}</small></span></button>`).join('')}</div>
     <div class="room-topic-label"><label for="room-topic">${mode==='meeting'?'会议议题':'对话主题'}</label><small id="room-count">${topic.length} / 240</small></div>
     <textarea id="room-topic" rows="4" maxlength="240" required placeholder="想讨论什么？可以写下目标、限制或分歧。">${esc(topic)}</textarea>
     <div class="room-examples"><span>${icon('spark',15)}试一试</span>${modes[mode].options.map(([title,t],i)=>`<button type="button" data-topic-index="${i}" aria-pressed="${t===topic}">${esc(title)}</button>`).join('')}</div>
     <div class="room-launch">
      <label>最多发言 <select id="room-limit" aria-label="最多发言轮数">${Array.from({length:10},(_,i)=>`<option value="${i+3}" ${limit===i+3?'selected':''}>${i+3} 轮</option>`).join('')}</select></label>
      <button type="submit" class="primary" id="room-start" ${blocked||!s.ai?.enabled?'disabled':''}>${icon('play',17)}${modes[mode].start}</button>
     </div>
     ${blocked?'<p class="room-alert">所选代理中有已拉黑的联系人，请换个对象或先在防骚扰中解除拉黑。</p>':!s.ai?.enabled?'<p class="room-alert">请配置 DeepSeek 密钥并重启应用后再发起讨论。</p>':''}
     ${composing?`<div class="room-prev"><button type="button" id="room-back">返回上一场纪要</button>启动后将替换上一场讨论</div>`:''}
    </form>
   </div>
   <div class="room-rail">${roster()}${shield()}</div>
  </div>`;
 }

 function controls(){
  const {status,turn,limit}=s.room;
  const action=(key,shape,label,cls='primary')=>`<button id="room-${key}" class="${cls}">${icon(shape,16)}${label}</button>`;
  let buttons='';
  if(status==='running')buttons=action('pause','pause','暂停讨论','btn');
  if(status==='paused')buttons=action('resume','play','继续讨论');
  if(status==='error')buttons=action('retry','reset','重新尝试');
  if(status==='ended')buttons=action('new','plus','新建讨论');
  else if(status!=='summarizing')buttons+=action('end','stop','提前结束','btn stop');
  return `<div class="room-controls card">
   <div class="room-metric"><div class="room-caption"><h3>发言进度</h3><span>${turn} / ${limit} 轮</span></div>
    <progress value="${turn}" max="${limit}" aria-label="已完成发言"></progress>
   </div>
   ${buttons?`<div class="room-actions">${buttons}</div>`:''}
  </div>`;
 }
 function messages(list){
  return list.map(m=>{
   const owner=m.role==='owner',system=m.role==='system';
   return `<div class="room-msg" data-role="${esc(m.role)}" data-name="${esc(m.name)}">
    ${owner||system?'':face(m.name)}
    <div>${system?'':`<div class="room-meta">${owner?'我':esc(m.name)} <time>${esc(m.time)}</time></div>`}
    <div class="room-body">${esc(m.text)}</div></div>
   </div>`;
  }).join('');
 }
 function activity(){
  const {status,error,speaker,tickets,reason}=s.room;
  if(status==='running'&&reason)return `<span>${icon('time',15)}${esc(reason)}</span>`;
  if(status==='running')return thinking(speaker?esc(speaker)+' 正在组织发言':'准备下一轮发言');
  if(status==='waiting')return `<button id="room-review">${icon('shield',15)}有 ${tickets.length} 项待确认 ${icon('arrow',15)}</button><small>现在插话会作废待确认的请求。</small>`;
  if(status==='paused')return `<span>${icon('pause',15)}${esc(reason||'已暂停，仍可插话。')}</span>`;
  if(status==='summarizing')return thinking('正在整理纪要');
  if(status==='error')return `<p class="room-alert" role="alert">${esc(error||'生成中断，请重试。')}</p>`;
  return '';
 }
 function ticket(t){
  const [shape,title,color]=actions[t.kind];
  return `<div class="room-ticket card" data-kind="${esc(t.kind)}">
   <div class="room-caption"><strong class="${color}">${icon(shape,16)}${title}</strong>
    <span class="timer" data-time="${t.expires}"></span></div>
   <p>${esc(t.detail)}</p>
   <small>${t.clarify?'缺少细节，仅追问，不承诺':'同意后，豚豚将回复'}</small>
   <p class="room-preview">${esc(t.preview)}</p>
   <div class="room-choices"><button class="btn" data-room-reject="${esc(t.id)}">拒绝</button>
    <button class="primary" data-room-approve="${esc(t.id)}">${t.clarify?'仅追问':'同意本次'}</button></div>
  </div>`;
 }
 function authority(){
  const {tickets,decisions,status}=s.room;
  const done=decisions.map(d=>`<div class="room-decision" data-state="${esc(d.status)}">
    <div class="room-caption"><strong>${actions[d.kind][1]}</strong>${badge(d.status)}</div><p>${esc(d.text)}</p>
   </div>`).join('');
  const pending=tickets.length?`<div class="room-note">${icon('shield',18)}<span>只代表小满决定。逐项处理完毕后，讨论自动继续。</span></div>${tickets.map(ticket).join('')}`:'';
  const empty=status==='ended'?'本场没有需要授权的请求。':'涉及花钱、见面或分享位置时，讨论会暂停，等你决定。';
  return `${pending}<div class="card room-decisions">
   <div class="room-caption"><h2>我的决定</h2><span>${decisions.length} 项</span></div>
   ${done||`<p>${tickets.length?'还没有完成的决定。':empty}</p>`}
  </div>`;
 }
 function summary(){
  const {summary,reason}=s.room;
  return `<div id="room-summary" ${tab==='log'?'hidden':''}>
   <div class="room-caption"><h2>${icon('notes',18)}讨论纪要</h2>
    <div><button id="room-copy" title="复制纪要" aria-label="复制纪要">${icon('copy',17)}</button>
    <button id="room-download" title="下载纪要" aria-label="下载纪要">${icon('download',17)}</button></div></div>
   <div class="room-minutes">${esc(summary||'本场没有生成纪要。')}</div>
   ${reason?`<p>${esc(reason)}</p>`:''}
  </div>`;
 }
 function canSpeak(){
  return ['running','paused','waiting'].includes(s.room.status);
 }
 function conversation(){
  const r=s.room,finished=r.status==='ended';
  const tabs=['summary','log'].map(key=>`<button data-room-tab="${key}" aria-pressed="${key===tab}">${key==='summary'?'纪要':'对话'}</button>`).join('');
  const title=`<h2>${modes[r.mode].name}</h2>`;
  return `<div class="room-talk card">
   <div class="room-subject">
    <div class="room-caption">${title}${finished?`<div class="room-tabs">${tabs}</div>`:''}</div>
    <p tabindex="0">${esc(r.topic)}</p>
   </div>
   <div id="room-log" role="log" aria-label="讨论发言" ${finished&&tab==='summary'?'hidden':''}>${messages(r.messages)}</div>
   ${finished?summary():`<div id="room-activity" role="status">${activity()}</div>
    <form id="room-intervene" ${canSpeak()?'':'hidden'}>
     <textarea id="room-entry" maxlength="240" aria-label="主人插话" rows="2" required placeholder="补充想法或提问，按 Enter 插话">${esc(intervention)}</textarea>
     <button type="submit" class="primary" id="room-send">${icon('send',16)}插话</button>
    </form>`}
  </div>`;
 }
 function view(){
  const r=s.room;
  if(!r)return '<div class="card empty">会议服务暂不可用，请检查启动窗口。</div>';
  const body=inSetup()?setup():`<div class="room-live">
   <div class="room-rail"><div id="room-members">${roster()}</div><div id="room-tools">${controls()}</div></div>
   ${conversation()}
   <div id="room-authority" tabindex="-1">${authority()}</div>
  </div>`;
  return `<div id="room" data-status="${esc(r.status)}">${body}</div>`;
 }
 function mounted(){
  const log=$('#room-log');
  if(log&&!log.hidden)log.scrollTop=log.scrollHeight;
 }
 function update(before){
  const r=s.room,old=before.room;
  if(!r||!old||r.id!==old.id||r.status!==old.status&&['idle','ended'].includes(r.status))return render();
  const changed=(a,b)=>JSON.stringify(a)!==JSON.stringify(b);
  const blocked=changed(before.blocked,s.blocked);
  if(inSetup()){
   if(blocked||before.ai?.enabled!==s.ai?.enabled)render();
   return;
  }
  if(!changed(old,r)&&!blocked)return;
  $('#room').dataset.status=r.status;
  if(blocked||r.status!==old.status||r.speaker!==old.speaker)$('#room-members').innerHTML=roster();
  if(r.status!==old.status||r.turn!==old.turn)$('#room-tools').innerHTML=controls();
  if(changed(r.tickets,old.tickets)||changed(r.decisions,old.decisions)){
   $('#room-authority').innerHTML=authority();
   if(!old.tickets.length)$('#room-authority').scrollTop=0;
  }
  if(r.status==='ended')return;
  // Leave the editor (including IME) and the reader's scroll position alone during polling.
  $('#room-activity').innerHTML=activity();
  $('#room-intervene').hidden=!canSpeak();
  const log=$('#room-log');
  const atEnd=log.scrollHeight-log.scrollTop-log.clientHeight<50;
  if(changed(old.messages,r.messages.slice(0,old.messages.length)))log.innerHTML=messages(r.messages);
  else if(old.messages.length<r.messages.length)log.insertAdjacentHTML('beforeend',messages(r.messages.slice(old.messages.length)));
  if(atEnd)mounted();
 }
 function input(node){
  if(node.id==='room-entry')intervention=node.value;
  if(node.id==='room-limit')draft.limit=Number(node.value);
  if(node.id==='room-topic'){
   draft.topic=node.value;
   $('#room-count').textContent=draft.topic.length+' / 240';
   document.querySelectorAll('[data-topic-index]').forEach(b=>b.setAttribute('aria-pressed',String(draft.topic===modes[draft.mode].options[Number(b.dataset.topicIndex)][1])));
  }
 }
 function minutes(){
  const r=s.room;
  // A one-time location approval does not authorize redistribution in an export.
  const decisions=r.decisions.map(d=>{
   const text=d.kind==='location'&&d.status==='approved'?'本场位置已按主人决定处理，纪要不含位置值。':d.text;
   return actions[d.kind][1]+' · '+statuses[d.status][0]+'：'+text;
  });
  return ['豚豚 · '+modes[r.mode].name,r.topic,'','讨论纪要',r.summary||'本场没有生成纪要。','','我的决定',...decisions].join('\n');
 }
 async function send(action,payload){
  await api('room/'+action,payload);
  if(action==='say'){
   intervention='';
   $('#room-entry').value='';
  }
  await refresh();
 }
 async function submit(id){
  if(id==='room-setup'){
   if(!draft.topic.trim())return $('#room-topic').focus();
   await send('start',{...draft,topic:draft.topic.trim()});
   window.scrollTo(0,0);
  }
  if(id==='room-intervene'&&canSpeak()){
   const entry=$('#room-entry'),text=entry.value.trim();
   if(!text)return entry.focus();
   entry.readOnly=true;
   try{
    await send('say',{id:s.room.id,text});
    mounted();
   }finally{entry.readOnly=false}
  }
 }
 async function click(b){
  const d=b.dataset,id=s.room.id;
  if(d.roomMode){
   const automatic=modes[draft.mode].options.some(([,t])=>t===draft.topic);
   draft.mode=d.roomMode;
   if(automatic)draft.topic=modes[draft.mode].options[0][1];
   render();
   $(`[data-room-mode="${draft.mode}"]`).focus({preventScroll:true});
  }else if(d.topicIndex!==undefined){
   const field=$('#room-topic');
   field.value=modes[draft.mode].options[Number(d.topicIndex)][1];
   input(field);field.focus({preventScroll:true});
  }else if(d.partner){
   draft.partner=d.partner;
   render();
   $(`[data-partner="${draft.partner}"]`).focus({preventScroll:true});
  }else if(d.roomTab){
   tab=d.roomTab;
   document.querySelectorAll('[data-room-tab]').forEach(btn=>btn.setAttribute('aria-pressed',String(btn.dataset.roomTab===tab)));
   $('#room-summary').hidden=tab!=='summary';
   $('#room-log').hidden=tab!=='log';
  }else if(d.roomApprove||d.roomReject){
   await send('decide',{id,ticket:d.roomApprove||d.roomReject,approve:!!d.roomApprove});
   if(!s.room.tickets.length&&matchMedia('(max-width:700px)').matches)$('#room-log')?.scrollIntoView({block:'nearest'});
  }else if(b.id==='room-review'){
   $('#room-authority').focus({preventScroll:true});
   $('#room-authority').scrollTop=0;
   $('.room-ticket')?.scrollIntoView({block:'nearest'});
  }else if(b.id==='room-end'){
   if(confirm('提前结束并整理纪要？尚未确认的请求将失效。'))await send('end',{id});
  }else if(['room-pause','room-resume','room-retry'].includes(b.id)){
   await send(b.id.slice(5),{id});
  }else if(['room-new','room-back'].includes(b.id)){
   composing=b.id==='room-new';
   render();window.scrollTo(0,0);
  }else if(b.id==='room-copy'){
   try{await navigator.clipboard.writeText(minutes());toast('已复制纪要和决定清单')}
   catch{toast('浏览器未允许复制，请下载纪要。',true)}
  }else if(b.id==='room-download'){
   const a=document.createElement('a');
   a.href=URL.createObjectURL(new Blob([minutes()],{type:'text/plain;charset=utf-8'}));
   a.download='豚豚讨论纪要.txt';a.click();
   setTimeout(()=>URL.revokeObjectURL(a.href),30000);
  }
 }
 return {heading,view,mounted,update,input,click,submit,reset};
})();
