'use strict';
const book = JSON.parse(document.getElementById('book-data').textContent);
const $ = id => document.getElementById(id);
const root = $('main');
const chapters = book.chapters;
const state = {tab:'read', chapter:0, version:0, other:0, size:20, changes:true, scope:'chapter', query:'', order:'new', meaning:'creative'};
const titles = {read:'阅读', diff:'版本对照', trail:'创作轨迹', review:'审读'};
const pad = n => String(n).padStart(2,'0');
const el = (tag, cls, text) => {
  const elem = document.createElement(tag);
  if (cls) elem.className = cls;
  if (text !== undefined) elem.textContent = text;
  return elem;
};
function button(label, action, cls='') {
  const b=el('button',cls,label);
  b.type='button'; b.addEventListener('click',action);
  return b;
}
function select(options, value, change, label) {
  const field=el('select');
  field.setAttribute('aria-label',label);
  for (const [k,v] of options) {
    const option=el('option',null,v); option.value=k; field.append(option);
  }
  field.value=value;
  field.addEventListener('change',()=>change(field.value));
  return field;
}
const date = s => s ? s.slice(0,16).replace('T',' ') : '';
const chapter = () => chapters[state.chapter];
const version = () => chapter()?.versions[state.version];
const vname = (v,i) => '第 '+(i+1)+' 版 · '+v.label;
function locate(key) {
  for (let i=0;i<chapters.length;i++) {
    const j=chapters[i].versions.findIndex(v=>v.id===key);
    if(j>=0) return [i,j];
  }
  return null;
}
function setChapter(i,j) {
  state.chapter=i;
  const c=chapter();
  state.version=j ?? (c ? c.versions.findIndex(v=>v.id===c.pick) : 0);
  state.other=state.version>0 ? state.version-1 : (c?.versions.length>1 ? 1 : 0);
  state.query='';
}
function show(tab, scroll=true) {
  state.tab=tab;
  draw();
  if(scroll) window.scrollTo(0,0);
}
function openDraft(key,tab='read') {
  const where=locate(key);
  if(!where) return;
  setChapter(...where);
  show(tab);
}
function jump(n) {
  show('read');
  const block=$('para'+n);
  if(!block) return;
  block.classList.add('selected');
  const back=button('返回审读',()=>show('review'),'back');
  block.append(back);
  block.scrollIntoView({block:'center'});
}
function buildNav() {
  $('tabs').replaceChildren();
  $('chapters').replaceChildren();
  for(const [key,label] of Object.entries(titles)) {
    if(key!=='read' && !book.studio) continue;
    if(key==='trail' && !book.withTrail) continue;
    const b=button(label,()=>show(key),'tab');
    b.setAttribute('aria-pressed',state.tab===key);
    $('tabs').append(b);
  }
  chapters.forEach((c,i)=>{
    const b=button('',()=>{setChapter(i); show(state.tab);},'chapter');
    b.setAttribute('aria-current',i===state.chapter?'page':'false');
    b.append(el('span','chapter-no',pad(c.n)),el('span','chapter-name',c.title));
    if(book.studio) b.append(el('span','small',c.versions.length+' 版'));
    $('chapters').append(b);
  });
}
function header(wide, subtitle, heading) {
  const c=chapter();
  root.className=wide?'wide':'';
  const h=el('div','heading');
  h.append(el('div','eyebrow',subtitle || (c?'第 '+pad(c.n)+' 章':'')));
  h.append(el('h2','',heading || version()?.title || c?.title || book.title));
  root.append(h);
}
function versionsBar() {
  const list=el('div','versions');
  chapter().versions.forEach((v,i)=>{
    const b=button(vname(v,i),()=>{setChapter(state.chapter,i);show(state.tab,false);},'version');
    b.setAttribute('aria-pressed',i===state.version);
    list.append(b);
  });
  root.append(list);
}
function details(v) {
  const line=el('div','meta');
  if(book.studio) {
    line.append(el('span','pill',v.tag));
    if(v.tag==='历史稿' && v.sample) line.append(el('span','','片段'));
    if(v.cloud) {
      line.append(el('span','','云端执笔 · '+(v.cloud.model||v.cloud.requested)));
      if(v.cloud.model && v.cloud.model!==v.cloud.requested) line.append(el('span','','所选模型 '+v.cloud.requested));
    }
    else if(v.by && v.by!==v.label && v.by!=='Agent') line.append(el('span','',v.by));
  }
  line.append(el('span','',v.words+' 字'));
  if(v.at) line.append(el('span','',date(v.at)));
  if(v.cloud?.usage?.total_tokens) line.append(el('span','',v.cloud.usage.total_tokens+' tokens'));
  root.append(line);
}
function readView() {
  const v=version();
  header(false);
  if(book.studio && chapter().versions.length>1) versionsBar();
  details(v);
  const text=el('article','prose');
  v.text.forEach((t,i)=>{
    const p=el('p','',t);
    p.id='para'+(i+1);
    if(book.studio) p.dataset.n=pad(i+1);
    text.append(p);
  });
  root.append(text,el('div','endmark','◆'));
  const nav=el('div','next');
  if(state.chapter>0) nav.append(button('← 上一章',()=>{setChapter(state.chapter-1);show('read');}));
  if(book.studio && chapter().versions.length>1) nav.append(button('对照本章版本',()=>show('diff'),'action'));
  if(state.chapter<chapters.length-1) nav.append(button('下一章 →',()=>{setChapter(state.chapter+1);show('read');}));
  root.append(nav);
}

// Align paragraphs on exact matches. Inside a changed pair, align Unicode code points.
// Bound memory for long chapters and extremely long single paragraphs.
function anchors(a,b) {
  const m=a.length,n=b.length;
  const matched=[];
  if(m*n>520000) {
    let i=0;
    while(i<Math.min(m,n) && a[i]===b[i]) {matched.push([i,i]);i++;}
    let j=0;
    while(j<Math.min(m,n)-i && a[m-1-j]===b[n-1-j]) j++;
    while(j>0) {matched.push([m-j,n-j]);j--;}
    return matched;
  }
  const table=Array.from({length:m+1},()=>new Uint32Array(n+1));
  for(let i=m-1;i>=0;i--) for(let j=n-1;j>=0;j--)
    table[i][j]=a[i]===b[j]?1+table[i+1][j+1]:Math.max(table[i+1][j],table[i][j+1]);
  let i=0,j=0;
  while(i<m && j<n) {
    if(a[i]===b[j]) {matched.push([i++,j++]);}
    else if(table[i+1][j]>=table[i][j+1]) i++;
    else j++;
  }
  return matched;
}
function aligned(a,b) {
  const rows=[];
  let i=0,j=0;
  for(const [x,y] of [...anchors(a,b),[a.length,b.length]]) {
    while(i<x || j<y) rows.push([i<x?i++:-1,j<y?j++:-1,false]);
    if(x<a.length) rows.push([i++,j++,true]);
  }
  return rows;
}
function inlineDiff(left,right,a,b) {
  const A=Array.from(a), B=Array.from(b);
  let i=0,j=0,common='';
  function flush(){
    if(common) {left.append(common);right.append(common);common='';}
  }
  for(const [x,y] of [...anchors(A,B),[A.length,B.length]]) {
    if(i<x || j<y) {
      flush();
      if(i<x) left.append(el('del','',A.slice(i,x).join('')));
      if(j<y) right.append(el('ins','',B.slice(j,y).join('')));
    }
    if(x<A.length) common+=A[x];
    i=x+1;j=y+1;
  }
  flush();
}
function diffView() {
  const c=chapter(), list=c.versions;
  header(true,'第 '+pad(c.n)+' 章  /  版本对照',c.title);
  if(list.length<2) {
    root.append(el('div','empty','本章目前只有一版。下一次试改后，可以在这里对照。'),
                button('回到正文',()=>show('read'),'action'));return;
  }
  const options=list.map((v,i)=>[i,vname(v,i)]);
  const picks=el('div','compare-controls');
  const swap=()=>{[state.other,state.version]=[state.version,state.other];show('diff',false);};
  picks.append(select(options,state.other,x=>{
    if(+x===state.version) return swap();
    state.other=+x; show('diff',false);
  },'左侧版本'),button('⇄',swap,'swap'),select(options,state.version,x=>{
    if(+x===state.other) return swap();
    state.version=+x;show('diff',false);
  },'右侧版本'));
  picks.querySelector('button').setAttribute('aria-label','交换版本');
  const left=list[state.other],right=list[state.version];
  const lines=aligned(left.text,right.text),num=lines.filter(x=>!x[2]).length;
  const bar=el('div','legend');
  const filter=button(state.changes?'显示全文':'只看改动',()=>{state.changes=!state.changes;show('diff',false);},'action');
  bar.append(el('span','del','左稿删改'),el('span','ins','右稿新增'),el('span','',num+' 处段落差异'),filter);
  root.append(picks,bar);
  if(right.source===left.id || left.source===right.id) {
    const v=right.source===left.id?right:left;
    root.append(el('p','assurance','已核对原稿 · 只改了第 '+[...new Set(v.changes.map(r=>r.paragraph))].join('、')+' 段的指定台词。'));
  }
  if(!num && state.changes) root.append(el('div','empty','两稿的正文段落相同。'));
  const table=el('div','compare-grid');
  for(const [i,j,same] of lines) {
    if(same && state.changes) continue;
    const row=el('div',same?'pair same':'pair');
    const a=el('div','cell'),b=el('div','cell');
    const leftText=el('p'),rightText=el('p');
    a.append(el('div','position',i<0?'左稿 · 无对应段':'左稿 · 第 '+(i+1)+' 段'),leftText);
    b.append(el('div','position',j<0?'右稿 · 无对应段':'右稿 · 第 '+(j+1)+' 段'),rightText);
    if(same) {leftText.textContent=left.text[i];rightText.textContent=right.text[j];}
    else inlineDiff(leftText,rightText,left.text[i]||'',right.text[j]||'');
    row.append(a,b);table.append(row);
  }
  root.append(table);
  const end=el('div','next');
  end.append(button('阅读左稿',()=>openDraft(left.id)),button('阅读右稿',()=>openDraft(right.id),'action'));
  root.append(end);
}
function noteCard(note) {
  const box=el('section','note');
  const line=el('div','note-title');
  line.append(el('strong','',note.axis),el('span','small',note.by || '本机提示'));
  const refs=note.paragraphs||[note.paragraph];
  for(const n of refs) line.append(button('第 '+n+' 段 ↗',()=>jump(n),'ref'));
  box.append(line,el('blockquote','',note.quote),el('p','',note.reading));
  if(note.suggestion) box.append(el('p','advice',note.suggestion));
  if(note.example) box.append(el('p','example',note.example));
  return box;
}
function reviewView() {
  const v=version();
  header(false,'第 '+pad(chapter().n)+' 章  /  审读',v.title);
  if(chapter().versions.length>1) versionsBar();
  if(v.notes.length) {
    root.append(el('h3','sub','审稿意见'));
    for(const note of v.notes) root.append(noteCard(note));
  }
  root.append(el('h3','sub','值得回读的地方'));
  if(!v.cues.length) root.append(el('p','empty','未检出明显的对白复用或常见句式。阅读感受还需要结合上下文判断。'));
  for(const cue of v.cues) root.append(noteCard(cue));
  if(!book.withTrail) root.append(el('div','small','此页没有附带私人审稿记录。'));
  root.append(button('回到正文',()=>show('read'),'action'));
}
function eventView(e) {
  const t=e.trace, row=el('article','event');
  row.id='event-'+e.id;
  const top=el('div','event-heading');
  top.append(el('span','pill',e.label),el('span','small',date(e.at)));
  if(e.chapter) {
    const c=chapters.find(ch=>ch.n===e.chapter);
    top.append(el('span','small','第 '+e.chapter+' 章'+(c?' · '+c.title:'')));
  } else if(e.range) top.append(el('span','small','第 '+e.range[0]+'–'+e.range[1]+' 章'));
  if(e.agent && e.agent!=='Agent') top.append(el('span','small',e.agent));
  if(e.from_revision && e.from_revision!==e.revision)
    top.append(el('span','small',e.from_revision+' → '+e.revision));
  row.append(top);
  if(t.topic) row.append(el('h3','',t.topic));
  if(e.idea_ref) {
    const flag=({candidate:'仍待选择',adopted:'曾经采纳',discarded:'已经放弃'})[e.idea_ref.status];
    row.append(el('p','small','想法 '+e.idea_ref.id+' · '+flag+'。可让 Agent 按此编号回看原提案。'));
  }
  if(e.private) row.append(el('p','small','按作者要求未记录交流内容。'));
  else if(e.omitted) row.append(el('p','small','此段交流未随交接包带入。'));
  else if(e.legacy) row.append(el('p','small','旧版操作，仅展示当时留存的信息。'));
  if(e.quote && !(t.turns||[]).some(u=>u.text===e.quote))
    row.append(el('blockquote','',e.quote));
  for(const u of t.turns||[]) {
    const turn=el('div','turn '+u.role);
    const who=u.by || ({author:'作者',agent:e.agent||'Agent',model:'云端模型'}[u.role]);
    turn.append(el('strong','',who+' · '+u.form),el('p','',u.text));
    row.append(turn);
  }
  if(t.before || t.after) {
    const shift=el('div','shift');
    const by=t.change_by || (t.reason_from==='Agent 判断'?'Agent':t.reason_from==='作者说明'?'作者':'');
    if(by) shift.append(el('span','small',by+' 的想法'));
    if(t.before) shift.append(el('span','',t.before));
    if(t.before && t.after) shift.append(el('span','arrow','→'));
    if(t.after) shift.append(el('strong','',t.after));
    row.append(shift);
  }
  for(const o of t.options||[]) {
    const opt=el('div','option');
    opt.append(el('strong','',o.name+' · '+o.state),el('p','',o.text));
    if(o.why) opt.append(el('p','small',o.why));
    row.append(opt);
  }
  if(t.reason) row.append(el('p','reason',t.reason_from+'　'+t.reason));
  if(t.decision || t.outcome) row.append(el('p','conclusion',[t.outcome,t.decision].filter(Boolean).join('　')));
  for(const hint of t.preference_hints||[]) row.append(el('p','small','待确认偏好　'+hint));
  const links=el('div','event-links');
  for(const key of e.drafts||[]) {
    const where=locate(key);
    if(!where) continue;
    const [i,j]=where, v=chapters[i].versions[j];
    links.append(button('读'+vname(v,j)+' ↗',()=>openDraft(key),'ref'));
  }
  if(t.review) links.append(button('看审读意见 ↗',()=>openDraft(t.draft,'review'),'ref'));
  for(const id of t.links||[]) {
    const prev=book.events.find(x=>x.id===id);
    if(!prev) continue;
    links.append(button('回看'+(prev.trace.topic||prev.label)+' ↗',()=>{
      state.scope='all';state.meaning='all';state.query='';show('trail');
      const node=$('event-'+id);node.classList.add('selected');node.scrollIntoView({block:'center'});
    },'ref'));
  }
  if(links.childElementCount) row.append(links);
  return row;
}
function trailView() {
  const c=chapter();
  header(false,'从提案到修改','创作轨迹');
  const filters=el('div','filters');
  const input=el('input');
  input.type='search';input.value=state.query;input.placeholder='搜索讨论、原话或稿件';
  input.setAttribute('aria-label','搜索创作轨迹');
  const results=el('div','events'),count=el('div','small result-count');
  count.setAttribute('aria-live','polite');
  function listing() {
    results.replaceChildren();
    const q=state.query.toLocaleLowerCase().trim();
    const relevant=book.events.filter(e=>{
      const here=!c||state.scope==='all'||e.chapter===c.n||e.range && e.range[0]<=c.n && c.n<=e.range[1]
        || (e.drafts||[]).some(k=>c.versions.some(v=>v.id===k));
      return here && (!q||JSON.stringify(e).toLocaleLowerCase().includes(q));
    });
    const creative=relevant.filter(e=>Object.keys(e.trace).length || e.kind==='draft' || e.kind==='finalize');
    let rows=state.meaning==='creative' && !q && creative.length ? creative : relevant;
    if(state.meaning==='changes') rows=relevant.filter(e=>['转向','撤回'].includes(e.trace.outcome)||['rollback','select'].includes(e.kind));
    if(state.meaning==='unused') rows=relevant.filter(e=>['idea','discard'].includes(e.kind)||
      (e.trace.options||[]).some(o=>['备选','搁置','放弃'].includes(o.state)));
    if(state.order==='new') rows.reverse();
    count.textContent=(q && state.meaning==='creative'?'已搜索全部类型 · ':'')+rows.length+' 条记录';
    if(!rows.length) results.append(el('p','empty','没有匹配的交流。可以改看全书，或换个词搜索。'));
    for(const e of rows) results.append(eventView(e));
  }
  input.addEventListener('input',()=>{state.query=input.value;listing();});
  if(c) filters.append(select([['chapter','第 '+c.n+' 章'],['all','全书']],state.scope,
      x=>{state.scope=x;listing();},'查看范围'));
  filters.append(select([['creative','创作交流'],['changes','想法转向'],['unused','曾经的备选'],['all','全部操作']],state.meaning,x=>{state.meaning=x;listing();},'记录类型'));
  filters.append(input,select([['new','最新在前'],['old','最早在前']],state.order,
      x=>{state.order=x;listing();},'时间顺序'));
  root.append(filters,count,results);listing();
}
function draw() {
  buildNav();
  root.replaceChildren();
  if(!chapter() && state.tab!=='trail') {
    header(false,'创作起点','还没有书稿');
    root.append(el('p','empty','在对话里说出第一个画面，Agent 可以从一段试读开始。'));
    return;
  }
  ({read:readView,diff:diffView,review:reviewView,trail:trailView})[state.tab]();
}
function fontSize(delta) {
  state.size=Math.max(16,Math.min(28,state.size+delta));
  document.documentElement.style.setProperty('--body-size',state.size+'px');
  $('smaller').disabled=state.size===16;
  $('larger').disabled=state.size===28;
}
$('smaller').onclick=()=>fontSize(-2);
$('larger').onclick=()=>fontSize(2);
$('theme').onclick=()=>{
  const dark=document.documentElement.classList.toggle('dark');
  $('theme').textContent=dark?'日读':'夜读';
};
const subtitle=book.title.match(/^(.+)（([^（）]{2,10})）$/u);
$('bookname').textContent=subtitle?subtitle[1]:book.title;
if(subtitle) $('bookname').append(el('span','subtitle',subtitle[2]));
$('edition').textContent=book.demo?'AI 生成 · 虚构演示':book.studio?'作者私用 · '+book.rev:'定稿阅读版';
$('chapcount').textContent='目 录　/　'+chapters.length+' 章';
$('privacy').textContent=book.demo?'演示中的作品、对话与时间均为虚构。试试上方的「版本对照」和「创作轨迹」。':book.studio?(book.withTrail?'本地快照 · 含私稿与交流记录':'本地快照 · 含未公开草稿'):'本地快照 · 仅含定稿';
setChapter(...(locate(book.initial)||[0]));
draw();
