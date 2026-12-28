'use strict';
const $=s=>document.querySelector(s), all=s=>[...document.querySelectorAll(s)];
const main=$('#main'),modal=$('#modal');
const token=location.hash.slice(1)||sessionStorage.getItem('key')||'';
sessionStorage.setItem('key',token);history.replaceState(null,'','/');
let state,book,tab='概览',page=0,view='home',form,toastTimer,timer,previous=[],currentJob=0;
const esc=s=>String(s??'').replace(/[&<>"']/g,k=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[k]));
const icons={
 pen:'M15 5l4 4M4 20l5-1L21 7l-4-4L5 15zM4 20l2-4',
 books:'M4 4v16M8 4v16M13 4v16M16 5l4 14',
 pref:'M3 6h10m4 0h4M3 12h4m4 0h10M3 18h10m4 0h4M13 4v4M7 10v4m6 2v4',
 model:'M12 3l9 5-9 5-9-5zM3 12l9 5 9-5M3 16l9 5 9-5',
 book:'M12 6Q9 3 3 4v14q6-1 9 2 3-3 9-2V4q-6-1-9 2v14',
 arrow:'M4 12h16m-6-6 6 6-6 6',refresh:'M20 10a8 8 0 1 0-1 7M20 4v6h-6',
 spark:'M12 4Q13 12 21 13Q13 14 12 22Q11 14 3 13Q11 12 12 4ZM5 2v5M2.5 4.5h5',
 down:'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4',close:'M5 5l14 14M5 19L19 5',
 clock:'M12 7v5l3 2M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0',plus:'M4 12h16M12 4v16'};
function icon(k){return '<svg aria-hidden="true" viewBox="0 0 24 24"><path d="'+icons[k]+'"/></svg>'}
function btn(a,t,cls='',idx='',ic=''){return '<button type="button" class="'+cls+'" data-a="'+a+'" data-i="'+esc(idx)+'">'+(ic?icon(ic):'')+t+'</button>'}
function options(items,val){return items.map(s=>'<option '+(val===s?'selected':'')+'>'+esc(s)+'</option>').join('')}
const small=s=>'<p class="small">'+s+'</p>';
const h=s=>'<h2>'+s+'</h2>';
const text=s=>'<p class="pre">'+esc(s)+'</p>';
const field=(id,label,value='',ph='',n=3)=>'<label>'+label+'<textarea id="'+id+'" rows="'+n+'" placeholder="'+esc(ph)+'">'+esc(value)+'</textarea></label>';
const id=()=>({id:book.id,rev:book.rev});
const val=s=>$('#'+s).value.trim();
async function api(cmd,data={}){
 const result=await fetch('/'+cmd,{method:'POST',headers:{'X-Studio':token,'Content-Type':'application/json'},body:JSON.stringify(data)});
 if(result.status===403)throw Error('本次连接已失效，请重新打开拾页。');
 const body=await result.json();if(!result.ok)throw Error(body.error);return body;
}
function warn(s){clearTimeout(toastTimer);const el=$('#alert');el.textContent=s;el.className='show';toastTimer=setTimeout(()=>el.className='',5000)}
function dialog(title,body){modal.innerHTML='<div class="row">'+h(title)+btn('close','关闭','quiet')+'</div>'+body;if(!modal.open)modal.showModal()}
function close(){modal.close()}
function nav(){
 const r=state.prefs.routes.plan, engine=state.providers[r.provider];
 $('#side').innerHTML='<div class="logo"><img src="/mark.svg" alt=""><b>拾页</b><span>小说工坊</span></div><nav>'+
 [['home','灵感开书','pen'],['shelf','我的书架','books'],['prefs','阅读偏好','pref'],['models','模型设置','model']].map(([a,t,k])=>btn(a,t,view===a?'active':'','',k)).join('')+
 '</nav><div class="recent"><div class="label">最近打开</div>'+state.books.slice().sort((a,b)=>previous.indexOf(a.id)<0?1:previous.indexOf(b.id)<0?-1:previous.indexOf(a.id)-previous.indexOf(b.id)).slice(0,6).map(b=>btn('open',esc(b.name),'recentlink '+(book?.id===b.id?'sel':''),b.id,'book')).join('')+
 (state.unavailable?.length?small('有书库未能读取，请查看我的书架。'):!state.books.length?small('你的新书会出现在这里。'):'')+'</div><div class="bottom">'+btn('models','<i class="dot '+(engine.ready?'':'off')+'"></i>'+esc(engine.name.split(' · ')[0]),'quiet')+small('书稿保存在本机')+'</div>';
}
const genres=['自由题材','悬疑推理','恐怖灵异','都市生活','科幻未来','古代言情','玄幻仙侠','现实情感','历史架空','奇幻冒险'];
let choices=null;
const tags=['群像','慢热','轻喜剧','黑色幽默','日常','双视角','无感情线','开放结局'];
function readForm(){
 if(!$('#wish'))return;
 form={wish:val('wish'),genre:val('genre'),count:Number(val('count')),size:Number(val('size')),like:val('like'),avoid:val('avoid'),keywords:!!$('#wish').dataset.keys,guidance:$('#guidance').checked};
 sessionStorage.setItem('form',JSON.stringify(form));
}
function home(){
 view='home';book=null;nav();
 let f={...state.prefs,count:30,size:2400,keywords:true,guidance:false,...form};
 const ph=f.keywords?'输入关键词，空格、逗号或换行分隔。可以填人物关系、地点、情绪或题材。':'说说你想看的故事，或者喜欢某本书的哪些地方。';
 main.innerHTML='<div class="hero"><div class="eyebrow"><em></em> 私人创作室</div><h1>今天想读什么<span>？</span></h1><p>从关键词或一句话开始，构思书名和大纲。</p></div>'+
 '<section class="composer"><div class="modes">'+btn('mode','关键词',f.keywords?'on':'','keys')+btn('mode','一句话构思',!f.keywords?'on':'','wish')+'</div>'+
 '<textarea id="wish" aria-label="构思内容" data-keys="'+(f.keywords?'1':'')+'" rows="3" maxlength="5000" placeholder="'+ph+'">'+esc(f.wish)+'</textarea>'+
 (f.keywords?'<div class="tags">'+tags.map(t=>btn('tag',t,'quiet',t)).join('')+'</div>':'')+
 '<div class="fields"><label>题材<select id="genre">'+options(genres,f.genre)+'</select></label><label>篇幅<input id="count" type="number" min="1" max="1500" value="'+esc(f.count)+'">章</label><label>每章约<input id="size" type="number" min="500" max="6000" step="100" value="'+esc(f.size)+'">字</label></div>'+
 '<details '+(f.like||f.avoid?'open':'')+'><summary>喜欢的作品与不想看的套路</summary><div class="pair">'+field('like','希望保留的感觉',f.like,'比如喜欢群像戏，配角有自己的日子',2)+field('avoid','明确避开',f.avoid,'比如不靠误会拖剧情，不用梦醒结局',2)+'</div></details>'+
 '<div class="row foot"><div class="checks"><label><input type="checkbox" id="guidance" '+(f.guidance?'checked':'')+'>参考内置技法</label></div><div class="tools">'+btn('compare','先看 3 个方向','line')+btn('generate','生成大纲','primary large','','spark')+'</div></div></section>'+
 '<div class="row hint">'+small('只生成策划，不写正文。提交时会将资料发送给所选模型。')+(choices?btn('showpaths','回看上次方向','quiet'):'')+'</div>';
}
let reviewIndex=-1, insights=null, comparison=null, pendingChange='', insightRun=0;
function evidence(rows){
 return rows.map(e=>'<blockquote>'+small(esc(e.source))+esc(e.quote)+'</blockquote>').join('');
}
function judgment(x,i,interactive){
 const controls=interactive?'<div class="tools">'+(state.prefs.learn?btn('endorse','有道理','line',i)+btn('reject','不适合我','quiet',i):'')+
  (reviewIndex===-1||reviewIndex===book.pages.length-1&&reviewIndex>=(book.sealed||0)?btn('useOption','放入修改框','quiet',i):'')+'</div>':'';
 return '<div class="finding"><b>'+esc(x.lens)+'</b>'+text(x.observation)+evidence(x.evidence)+text('可以试试 · '+x.option)+small('可能的损失 · '+esc(x.tradeoff))+controls+'</div>';
}
function reviewArea(){
 const list=book.pages.map((p,i)=>'<option value="'+i+'" '+(reviewIndex===i?'selected':'')+'>第 '+(i+1)+' 章</option>').join('');
 const cfg=state.prefs.routes.review;
 return '<section class="box"><div class="row">'+h('读者视角')+'<select aria-label="评审范围" id="target"><option value="-1" '+(reviewIndex<0?'selected':'')+'>全书策划</option>'+list+'</select></div>'+
 text(reviewIndex<0?'先读简介、总纲、人物和抽样章纲，看看哪里想追，哪里容易猜中。':'阅读所选章和相邻前章，看看人物说话、选择与关系是否可信。')+
 small('第一遍不附作者要求，第二遍再对照口味。两次调用 '+esc(cfg.provider+' / '+(cfg.model||'默认'))+'，会提交所选材料，可能计费。评审不改稿。')+
 '<div class="tools">'+btn('assess','开始两遍评审','primary')+btn('blind','盲选两个版本','line')+'</div></section><div id="insights"></div>';
}
async function loadInsights(cmd='insight',payload={}){
 const run=++insightRun, target=$('#insights');
 if(!target||!book)return;
 const data=await api(cmd,{...id(),i:reviewIndex,...payload});
 if(run!==insightRun||target!==$('#insights'))return;
 insights=data;
 const r=data.report;
 let html='';
 if(r){
  html='<section class="box">'+h('第一遍 · 阅读感受')+small('评审模型 '+esc(r.reviewer)+' · '+(r.reviewer===r.author?'与生成模型相同，可能有共同偏好':'单独会话')+' · '+esc(r.scope.join('、')))+text(r.first.response)+
   (r.first.keep.length?'<b>想保留的地方</b>'+evidence(r.first.keep):'')+(r.first.drift.length?'<b>容易走神的地方</b>'+evidence(r.first.drift):'')+'</section>';
  if(r.second)html+='<section class="box">'+h('第二遍 · 看法与取舍')+text(r.second.preserve)+(state.prefs.learn?field('why','你的理由（选填）','','写一句下次想保留的感觉，点击下方意见记录。最多 240 字。',2):'')+r.second.findings.map((x,i)=>judgment(x,i,true)).join('')+'</section>';
  else html+='<section class="box">'+text('第一遍已保存。第二遍暂无可核对结果。')+'</section>';
 }
 html+='<section class="box">'+h('本书的偏好变化')+
 small(state.prefs.learn?'同一模型、同一岗位、不同材料的反馈才会累计。最近六次里，赞同多出至少两次才参考。一次反对就先停下来。可撤回或停用。':'偏好学习已关闭。可在阅读偏好里开启。')+
 data.trends.map(x=>'<div class="finding"><div class="row"><b>'+esc(x.lens)+' · '+esc(x.state)+'</b>'+btn('muteTrend',x.state==='停用'?'恢复':'停用','quiet',x.id)+'</div>'+
 small(esc(stages[x.stage])+' · '+esc(x.model)+' · 赞同 '+x.yes+' · 反对 '+x.no+(x.trials?' · 试用后盲选新版 '+x.wins+'/'+x.trials:''))+text(x.hint)+'</div>').join('')+
 (data.log.length?'<details><summary>最近的反馈与撤回</summary>'+data.log.slice().reverse().map(x=>'<div class="row">'+small(esc(x.origin+' · '+x.lens+' · '+x.model+(x.reason?' · '+x.reason:''))+(x.value>0?' · 赞同':' · 反对'))+btn('undoVote','撤回','quiet',x.id)+'</div>').join('')+'</details>':small('还没有偏好记录。评审意见不会自动算作你的选择。'))+'</section>';
 target.innerHTML=html;
}
function pinList(rows){
 return rows.map(x=>'<div class="finding"><div class="row"><b>'+esc(x.name)+'</b>'+btn('switchPin',x.active?'停用':'恢复','quiet',x.id)+'</div>'+small(esc(x.aliases.join(' / '))+(x.source?' · 来源第 '+x.source+' 章':' · 作者设定')+(x.end?' · 至第 '+x.end+' 章':''))+text(x.fact)+'</div>').join('');
}
function pinArea(){
 return '<section class="box">'+h('固定事实与别名')+small('只用于本书。来源章之后才带入写作，0 表示作者设定。截止章填 0 表示长期有效。')+
 '<div class="pair">'+field('pinName','主题','','人物、地点或关键物件',1)+field('aliases','其他叫法','','逗号分开',1)+'</div>'+field('pinFact','已确认的事实','','最多 300 字',2)+
 '<div class="fields"><label>来源章<input type="number" min="0" max="'+(book.sealed||0)+'" id="sourceCh" value="0"></label><label>截止章<input type="number" min="0" id="endCh" value="0"></label>'+btn('pin','固定到本书','line')+'</div><div id="pins"></div></section>';
}
async function readPins(){
 const el=$('#pins'),data=await api('insight',{...id(),i:-1});
 if(el&&el===$('#pins'))el.innerHTML=pinList(data.pins);
}

function showPaths(){
 view='home';book=null;nav();
 main.innerHTML='<div class="row top"><h1>比较方向</h1>'+btn('home','返回修改','line')+'</div>'+text(choices.spec.wish)+
 (choices.warnings||[]).map(x=>small(esc(x))).join('')+
 choices.options.map((x,i)=>'<section class="box"><div class="row">'+h('方向 '+(i+1)+' · '+esc(x.title))+btn('selectpath','按此生成大纲','primary',i)+'</div>'+text(x.story)+text(x.draw)+small('容易写俗的地方 · '+esc(x.risk))+'</section>').join('')+
 '<section class="box"><div class="row">'+h('三个方向有多不同？')+btn('contrast','对比人物和情节','line')+'</div>'+small('可选，调用一次审稿模型。只发送三个方向和本次口味。')+(choices.comparison?text(choices.comparison.difference)+choices.comparison.findings.map((x,i)=>judgment(x,i,false)).join(''):'')+'</section>'+
 field('change','再想一组',pendingChange, '可选，告诉我哪些地方没意思，哪些想保留。',2)+btn('again','换三个方向','line','','refresh');
 scrollTo(0,0);
}
function shelf(){
 view='shelf';book=null;nav();
 main.innerHTML='<div class="row top"><h1>我的书架</h1>'+btn('home','新书','primary','','plus')+'</div>'+
 (state.unavailable?.length?'<section class="box">'+h('部分书库暂时无法读取')+text(state.unavailable.join('、'))+small('文件已保留。请检查磁盘或在备份副本中核对数据库。')+'</section>':'')+
 '<input type="search" placeholder="按书名或题材查找" id="search" aria-label="查找作品">'+
 '<div class="shelf">'+state.books.map((b,i)=>btn('open','<div class="cover t'+(i%3)+'">'+esc(b.name)+'</div><div><b>'+esc(b.name)+'</b><p>'+esc(b.intro)+'</p>'+small((b.demo?'样书 · ':'')+esc(b.genre)+' · 正文 '+b.pages+' / '+b.count+' 章')+'</div>','shelfitem',b.id)).join('')+'</div>'+
 (!state.books.length&&!state.unavailable?.length?'<section class="box">'+h('书架还是空的')+text('写下你想看的故事。')+btn('home','开始构思','primary')+'</section>':'');
}
function ruleList(rows){return rows.map(m=>'<div class="rule"><div><b>'+(m.auto&&!m.active?'手改候选 · ':'')+esc(m.model==='all'?'所有模型':m.model)+' · '+m.count+' 次</b>'+text(m.rule)+'</div>'+btn(m.scope==='all'?'toggle':'toggleBook',m.active?'停用':'启用','line',m.id)+'</div>').join('')||small('还没有记录。')}
function prefs(){
 view='prefs';book=null;nav();let p=state.prefs;
 main.innerHTML='<h1 class="top">阅读偏好</h1><section class="box">'+h('新书默认口味')+small('只作为新书的默认值，每本书都能单独调整。')+field('plike','喜欢的书、人物或感觉',p.like)+field('pavoid','不想看到的内容',p.avoid)+
 '<label><input type="checkbox" id="learn" '+(p.learn?'checked':'')+'>学习本书评审反馈和盲选结果。手改对照先存为候选，手动启用后才传给执笔模型</label><br>'+btn('saveprefs','保存偏好','primary')+'</section>'+
 '<section class="box">'+h('跨书写作习惯')+small('只有你在这里明确添加的习惯才会跨书使用。不要填写具体剧情。')+field('global','通用要求','','例如：对话里不直说彼此已经知道的事。',2)+btn('global','添加要求','line')+ruleList(state.memory)+'</section>';
}
const stages={plan:'构思与大纲',draft:'正文与改写',review:'审美与技术审稿'};
function scoreCard(x){
 return '<section class="box">'+h(esc(x.model))+small(new Date(x.time).toLocaleString()+' · '+x.seconds+' 秒')+text('与仓库参考选项相同 '+x.match+'/12 · 交换顺序后判断一致 '+x.stable+'/6')+small('只反映这六组样本和模型的偏好，不能代表整本书的质量。')+x.cases.map(y=>'<details><summary>'+esc(y.name)+'</summary>'+y.results.map((z,i)=>text('第 '+(i+1)+' 遍 · '+z.pick+' · '+z.reason)).join('')+'</details>').join('')+'</section>';
}
function models(){
 view='models';book=null;nav();
 main.innerHTML='<h1 class="top">模型设置</h1>'+small('连接测试仅发固定字段，可能计费。创作时模型会收到相应资料。API 可能按量收费。默认使用本机已登录的 Codex。')+
 Object.entries(stages).map(([k,t])=>{let c=state.prefs.routes[k];return '<section class="box"><div class="row">'+h(t)+'<div class="tools">'+btn('probe','测试连接','line',k)+btn('calibrate','公开样本盲评','quiet',k)+'</div>'+'</div><div class="pair"><label>服务<select id="p'+k+'" data-stage="'+k+'">'+Object.entries(state.providers).map(([v,p])=>'<option value="'+v+'" '+(v===c.provider?'selected':'')+'>'+esc(p.name)+'</option>').join('')+'</select></label><label>模型 ID<input id="m'+k+'" value="'+esc(c.model)+'" placeholder="Codex 可留空"></label></div><div id="tip'+k+'"></div>'+field('t'+k,'给这个岗位的额外提示',c.tip,'可选',2)+'</section>'}).join('')+
 btn('savemodel','保存模型设置','primary')+btn('calHistory','盲评记录','line')+small('服务密钥从本机环境变量读取，不写进书稿。兼容接口另需 SHIYE_CHAT_URL。');
 Object.keys(stages).forEach(route);
}
function route(k){const p=state.providers[val('p'+k)];$('#tip'+k).innerHTML=small('可选提示 · '+esc(k==='plan'?p.planning:p.tip)) + small((p.ready?'配置已找到，实际连接以生成为准':'尚未配置')+(p.env?' · '+esc(p.env):''))}
const tabs=['概览','全书大纲','人物与世界','章节细纲','审美','正文','审稿','本书记忆'];
function edit(k,label,v,i=0){return '<div class="row">'+h(label)+btn('edit','编辑','quiet',k+','+i,'pen')+'</div>'+text(v)}
function draw(){
 view='book';nav();
 const p=book.plan,ps=book.pages,c=book.spec,n=ps.length,s=book.sealed||0;
 let html='<div class="row mini">'+btn('shelf','← 我的书架','quiet')+'<div class="tools">'+btn('history','版本 '+book.rev,'quiet','','clock')+btn('export','导出','line','','down')+'</div></div>'+
 '<div class="row title"><h1>'+esc(book.name)+'</h1>'+btn('edit','改书名','quiet','name,0','pen')+'</div>'+
 small((book.demo?'样书 · ':'')+esc(p.genre)+'　计划 '+c.count+' 章　·　每章约 '+c.size+' 字　·　定稿 '+s+' 章')+
 '<div class="tabs">'+tabs.map(t=>btn('tab',t,t===tab?'chosen':'',t)).join('')+'</div>';
 let block=x=>'<section class="box">'+x+'</section>';
 if(tab==='概览'){
  html+=block('<div class="row">'+h('一句话故事')+'<div class="tools">'+btn('readPlan','审美评审','line')+btn('tab','查看大纲','primary','全书大纲','book')+'</div>'+'</div><p class="lead">'+esc(p.hook)+'</p>'+edit('intro','作品简介',p.intro)+edit('theme','主题',p.theme));
  html+=block('<div class="row">'+h('候选书名')+btn('titles','换一组','quiet','','refresh')+'</div>'+p.titles.map((v,i)=>btn('choose','<b>'+esc(v.name)+(book.name===v.name?'　✓':'')+'</b><span>'+esc(v.angle)+'</span>','choice '+(book.name===v.name?'picked':''),i)).join(''));
  html+=block('<div class="row">'+h(c.keywords?'开书关键词':'你的阅读愿望')+btn('toggleGuide',c.guidance?'停用内置技法':'启用内置技法','quiet')+'</div>'+text(c.wish)+(c.feedback||[]).map(x=>text('补充 · '+x)).join('')+p.match.map(x=>text('· '+x)).join('')+field('replan','另开一版，原书保留','','告诉我想保留什么，改变什么。',2)+'<div class="tools">'+btn('replan','按反馈生成新版','line')+btn('repitch','没意思，换个方向','quiet','','refresh')+'</div>');
 }else if(tab==='全书大纲'){
  html+=block(edit('outline','故事总纲',p.outline))+p.volumes.map((v,i)=>block(small('卷 '+(i+1)+'　/　第 '+v.start+' – '+v.end+' 章')+h(esc(v.title))+text(v.plot)+text('变化 · '+v.turn))).join('')+
  block('<details><summary>展开结局与伏笔回收（剧透）</summary>'+edit('ending','结局',p.ending)+p.clues.map(x=>text(x.setup+' → '+x.answer)).join('')+'</details>');
 }else if(tab==='人物与世界'){
  html+=block(edit('world','世界规则',p.world))+p.cast.map(x=>block(h(esc(x.name))+small(esc(x.role))+text(x.desire)+text(x.arc))).join('');
 }else if(tab==='章节细纲'){
  html+='<div class="row">'+h('已展开 '+p.chapters.length+' / '+c.count+' 章')+(p.chapters.length<c.count?'<div class="tools">'+btn('more','续排 10 章','line')+btn('all','自动排到结局','primary')+'</div>':'')+'</div>'+
   p.chapters.map((v,i)=>block('<div class="row">'+h('第 '+(i+1)+' 章　'+esc(v.title))+(i>=s?btn('edit','改章名','quiet','title,'+i):'')+'</div>'+(i>=s?edit('event','剧情',v.event,i):text(v.event))+small('看点 · '+esc(v.payoff)))).join('');
 }else if(tab==='审美'){
  html+=reviewArea();
 }else if(tab==='正文'){
  page=Math.max(0,Math.min(page,n-1));
  let x=ps[page];
  if(n<c.count)html+='<div class="row write"><div class="checks"><label>连写 <select id="amount">'+Array.from({length:Math.min(c.count-n,10)},(_,i)=>'<option>'+(i+1)+'</option>').join('')+'</select> 章</label><label><input type="checkbox" id="polish"> 审稿并修订</label></div>'+btn('draft','写第 '+(n+1)+' 章','primary','','pen')+'</div>';
  if(x){
   html+='<div class="row write"><select aria-label="选择章节" id="chapter">'+ps.map((_,i)=>'<option value="'+i+'" '+(page===i?'selected':'')+'>第 '+(i+1)+' 章　'+esc(p.chapters[i].title)+'</option>').join('')+'</select>'+btn('readPage','读者视角','line')+btn('read','沉浸阅读','line')+'</div>';
   html+=block('<div class="row">'+small((page<s?'已定稿':'候选')+' · '+x.body.replace(/\s/g,'').length+' 字 · '+esc(x.model))+(page>=s?btn('edit','编辑正文','quiet','body,'+page,'pen'):'')+'</div>'+(x.length_note?small(esc(x.length_note)):'')+'<article>'+esc(x.body)+'</article>');
   html+=block((x.pending?text('正文已改，请核实并保存章末状态后再续写。'):'')+(page>=s?edit('state','章末状态',x.state,page):text(x.state))+(page===s?btn('seal','确认这章定稿','line'):'')+(page===n-1?btn('tab','查看审稿','quiet','审稿'):''));
  }else html+=block(h(esc(p.chapters[0].title))+text(p.chapters[0].event)+small('每章先存候选。开启审稿后若有问题会自动修订一次，再次审读。'));
 }else if(tab==='审稿'){
  const x=ps[n-1];
  if(!x)html+=block(h('先写一章，再看反馈')+btn('tab','前往正文','primary','正文'));
  else{
   const r=x.review,a=x.radar||{},flags=[...(a.red_flags||[]),...(a.yellow_flags||[])];
   html+=block('<div class="row">'+h('第 '+n+' 章 · 语言与套路')+btn('review','审读末章','line')+'</div>'+small('脚本只能提示可疑写法，不能判断作者身份。')+(x.signals.map(v=>text('第 '+v.line+' 段 · '+v.problem+'　'+v.quote)).join('')+flags.map(v=>text(typeof v==='string'?v:JSON.stringify(v))).join('')||text('本地扫描未命中已知模式。')));
   if(r)html+=block(h('审稿意见')+small(esc(x.editor))+text(r.strength)+text(r.fit)+r.issues.map(v=>'<blockquote>'+esc(v.quote)+'</blockquote>'+text(v.problem)+text(v.fix)).join(''));
   if(r&&r.issues.length)html+=block(h('记住修改意见')+small('只对这本书和该章执笔模型生效，可在本书记忆里停用。')+r.issues.map((v,i)=>btn('accept','记住 · '+esc(v.fix),'choice',i)).join(''));
   if(n>s)html+=block(field('rewrite','修改要求','','保留人物的嘴硬，删掉段尾的总结。',3)+btn('revise','精修末章','primary')+small('会保留修改前的版本。'));
  }
 }else{
  html+=block(h('独立记忆库')+small(esc(book.id)+'/data/novel_memory.db')+text('已定稿 '+s+' 章。候选正文保存在版本里，正式索引只收定稿。')+'<div class="row"><input id="q" placeholder="查定稿原文或有效事实" aria-label="查记忆">'+btn('lookup','检索','line')+'</div><div id="results"></div>');
  html+=pinArea();
  html+=block(field('rule','希望下次记住的要求','','例如：她越生气，对陌生人越客气。',2)+'<label><input id="only" type="checkbox"> 只用于当前执笔模型</label><br>'+btn('learn','记住这条','primary')+'<div id="rules"></div>');
  api('notes',id()).then(rows=>{if($('#rules'))$('#rules').innerHTML=ruleList(rows)}).catch(e=>warn(e.message));
 }
 main.innerHTML=html;
 if(tab==='审美'){insights=null;loadInsights().catch(e=>warn(e.message))}
 if(tab==='本书记忆')readPins().catch(e=>warn(e.message));
}
async function openBook(key,t='概览'){if(book?.id!==key)reviewIndex=-1;book=await api('open',{id:key});previous=[key,...previous.filter(x=>x!==key)];tab=t;page=book.pages.length-1;if(reviewIndex>page)reviewIndex=-1;draw();scrollTo(0,0)}
async function save(field,value,i=0){
 book=await api('edit',{...id(),field,value,i});close();state=await api('state');draw();warn('已保存到新版本');
}
async function begin(kind,extra={}){
 const t=await api('start',{...(book?id():{}),kind,...extra});currentJob=t.serial;close();poll(t)
}
async function poll(t){
 clearTimeout(timer);
 const el=$('#progress');
 try{
 t=t||await api('poll');
 if(t.serial!==currentJob){el.innerHTML='';warn('任务已切换，请到书架查看已保存结果。');return}
 if(t.status==='running'){
   el.innerHTML='<span class="spin"></span><div>'+esc(t.message)+small(esc(t.model)+' · '+Math.floor((Date.now()-t.time)/1000)+' 秒 · 已保存 '+t.done+' 步')+'</div>'+btn('cancel','停止','line');
   timer=setTimeout(()=>poll(),1600);
 }else{
   el.innerHTML='';state=await api('state');
   if(t.kind==='calibrate'&&t.status==='done')return dialog('公开样本盲评',scoreCard(t.calibration));
   if(t.kind==='probe'&&t.status==='done')return dialog('结构化连接通过',text(t.model+' · '+t.elapsed+' 秒')+small('只验证固定字段返回，不评价创作水平。')+btn('close','知道了','primary'));
   if(['paths','contrast'].includes(t.kind)&&t.status==='done'){choices=t;return showPaths()}
   if(t.kind==='assess'&&t.done){reviewIndex=t.index;await openBook(t.book,'审美');if(reviewIndex!==t.index){reviewIndex=t.index;draw()}if(t.status==='done')return warn('两遍评审已保存，原稿未修改。')}
   else if(t.book&&t.done)await openBook(t.book,({more:'章节细纲',draft:'正文',review:'审稿',revise:'正文'})[t.kind]||'概览');
   if(t.status==='error')dialog('任务已暂停',text(t.message)+small('已完成的结果保留在书架中。可以调整设置后继续。')+btn('close','知道了','primary'));
   else warn('已保存到书架');
 }
 }catch(e){el.textContent='暂时无法连接，正在重试…';timer=setTimeout(()=>poll(),4000)}
}
function exportFile(type){
 const b=book,p=b.plan;
 const output=type==='json'?JSON.stringify(b,null,2):
 [b.name,p.intro,...(['md','outline'].includes(type)?[p.hook,p.theme,p.world,p.outline,...p.volumes.map(v=>v.title+'（第'+v.start+'–'+v.end+'章）\n'+v.plot+'\n'+v.turn),...p.cast.map(c=>Object.values(c).join(' · ')),p.ending,...p.clues.map(c=>c.setup+' → '+c.answer),...p.chapters.map((c,i)=>'第'+(i+1)+'章 '+c.title+'\n'+c.event+'\n'+c.payoff)]:[]),...(type==='outline'?[]:b.pages).map((x,i)=>'第'+(i+1)+'章 '+p.chapters[i].title+'\n\n'+x.body)].join('\n\n');
 const filename=b.name.replace(/[\\/:*?"<>|]/g,'_').slice(0,64)+(type==='outline'?'－大纲.md':'.'+type);
 if(window.webkit?.messageHandlers?.save)window.webkit.messageHandlers.save.postMessage({filename,output});
 else{const link=document.createElement('a');link.download=filename;link.href=URL.createObjectURL(new Blob([output],{type:'text/plain;charset=utf-8'}));link.click();setTimeout(()=>URL.revokeObjectURL(link.href),2000)}
 close();
}
function reader(){
 dialog('第 '+(page+1)+' 章　'+esc(book.plan.chapters[page].title),'<article>'+esc(book.pages[page].body)+'</article><div class="row">'+(page?btn('prev','上一章','line'):'')+(page+1<book.pages.length?btn('next','下一章','primary'):btn('end','回到正文','line'))+'</div>');
 modal.scrollTop=0;
}
async function act(a,i){
 if(['home','shelf','prefs','models'].includes(a)){readForm();({home,shelf,prefs,models})[a]();scrollTo(0,0);return}
 switch(a){
 case 'readPlan':case 'readPage':reviewIndex=a==='readPlan'?-1:page;tab='审美';draw();scrollTo(0,0);break;
 case 'assess':return begin('assess',{i:reviewIndex});
 case 'contrast':pendingChange=val('change');return begin('contrast',{spec:choices.spec,options:choices.options});
 case 'calHistory':{
  const rows=await api('calibrations');
  dialog('最近十次公开样本盲评',rows.map(scoreCard).join('')||text('暂无记录。'));break}
 case 'confirmCal':return begin('calibrate',{stage:i});
 case 'calibrate':case 'probe':{const c=state.prefs.routes[i];if(c.provider!==val('p'+i)||c.model!==val('m'+i))throw Error('请先保存岗位设置，确保测试的是所选模型。');if(a==='calibrate')return dialog('评读六组公开样本',text('将向 '+c.provider+' / '+(c.model||'默认')+' 发送仓库的六组公开片段，交换位置再测，共调用两次，可能计费。不会发送书稿和个人偏好。')+btn('confirmCal','开始盲评','primary',i));return begin('probe',{stage:i})}
 case 'endorse':case 'reject':await loadInsights('respond',{token:insights.report.token,row:Number(i),value:a==='endorse'?1:-1,reason:val('why')});warn('已记录。相同材料、同一维度只计一次。');break;
 case 'undoVote':case 'muteTrend':await loadInsights(a==='undoVote'?'undo':'mute',{uid:i});break;
 case 'useOption':{
  const x=insights.report.second.findings[i],note=x.option+'（注意保留原有长处。'+x.tradeoff+'）';
  tab=reviewIndex<0?'概览':'审稿';draw();const target=$(reviewIndex<0?'#replan':'#rewrite');target.value=note;target.focus();target.scrollIntoView({block:'center'});break}
 case 'blind':{
  if(!insights)throw Error('请稍后重试。');
  comparison=await api('pair',{...id(),i:reviewIndex});
  dialog('盲选 · 先看内容再看版本','<div class="pair compare">'+comparison.texts.map((v,k)=>'<section>'+h(k?'B':'A')+text(v)+'</section>').join('')+'</div>'+
   (state.prefs.learn?'<label>选择的原因<select id="reason">'+options(['请选择',...insights.lenses],'请选择')+'</select></label>'+field('whyPair','具体喜欢什么（选填）','','仅用于本书当前岗位和模型',2)+'<div class="tools">'+btn('votePair','偏好 A','line','0')+btn('votePair','偏好 B','line','1')+'</div>':small('学习关闭，只对照内容。'))+btn('reveal','只看版本，不学习','quiet'));break}
 case 'votePair':case 'reveal':{
  let detail='';if(a==='votePair'){
    if(val('reason')==='请选择')throw Error('请指出你更喜欢哪一点。');
    const out=await api('choosePair',{...id(),i:reviewIndex,versions:comparison.versions,choice:Number(i),lens:val('reason'),reason:val('whyPair')});
    detail=out.recorded?'已记录偏好，保留两个版本。':'旧版更合意。没有试用过对应建议，不据此推断原因。';await loadInsights()}
  dialog('对照结果',text('A 为版本 '+comparison.versions[0]+'，B 为版本 '+comparison.versions[1]+'。'+detail)+btn('close','完成','primary'));break}
 case 'pin':case 'switchPin':{
  const extra=a==='pin'?{name:val('pinName'),aliases:val('aliases'),fact:val('pinFact'),source:Number(val('sourceCh')),end:Number(val('endCh'))}:{pin:i};
  const pins=await api('pin',{...id(),...extra});$('#pins').innerHTML=pinList(pins);if(a==='pin')for(const k of ['pinName','aliases','pinFact'])$('#'+k).value='';warn('固定事实已更新');break}
 case 'mode':readForm();form.keywords=i==='keys';home();readForm();$('#wish').focus();break;
 case 'tag':{
  const parts=val('wish').split(/[，、,；;\s|]+/).filter(Boolean);
  $('#wish').value=(parts.includes(i)?parts.filter(x=>x!==i):[...parts,i]).join('，');readForm();break}
 case 'showpaths':readForm();return showPaths();
 case 'selectpath':return begin('plan',{spec:choices.spec,selected:choices.options[i]});
 case 'again':pendingChange='';return begin('paths',{spec:choices.spec,previous:choices.options,note:val('change')});
 case 'generate':case 'compare':pendingChange='';readForm();if(!form.wish){$('#wish').focus();throw Error('请先输入关键词或想法。')}return begin(a==='compare'?'paths':'plan',{spec:form});
 case 'toggleGuide':return save('guidance',book.spec.guidance?'off':'on');
 case 'repitch':return begin('plan',{repitch:true,note:val('replan')});
 case 'cancel':return api('cancel',{serial:currentJob});
 case 'open':return openBook(i);
 case 'tab':tab=i;draw();scrollTo(0,0);break;
 case 'close':close();break;
 case 'read':reader();break;
 case 'prev':page--;reader();break;
 case 'next':page++;reader();break;
 case 'end':close();draw();break;
 case 'titles':return begin('titles');
 case 'more':return begin('more');
 case 'all':dialog('展开剩余全部章纲',text('将按每批最多 10 章，连续调用约 '+Math.ceil((book.spec.count-book.plan.chapters.length)/10)+' 次策划模型。每批完成后保存，可随时停止。')+btn('confirmAll','开始','primary'));break;
 case 'confirmAll':return begin('more',{all:true});
 case 'draft':return begin('draft',{amount:Number(val('amount')),polish:$('#polish').checked});
 case 'review':return begin('review');
 case 'revise':return begin('revise',{note:val('rewrite')});
 case 'replan':if(!val('replan'))throw Error('请填写新方向。');return begin('plan',{note:val('replan')});
 case 'choose':return save('name',book.plan.titles[i].name);
 case 'seal':dialog('将第 '+(page+1)+' 章定稿？',text('确认后这章会写入正式记忆索引并锁定，不能在工作台改写。请先核对正文和章末状态。')+btn('confirmSeal','确认定稿','primary'));break;
 case 'confirmSeal':book=await api('seal',{...id(),i:page});close();state=await api('state');draw();break;
 case 'edit':{
  let [k,j]=i.split(','),value=k==='name'?book.name:['body','state'].includes(k)?book.pages[j][k]:['title','event','payoff'].includes(k)?book.plan.chapters[j][k]:book.plan[k];
  dialog('编辑内容',field('edited','修改后会保留旧版本',value,'',k==='body'?17:6)+btn('save','保存修改','primary',i));break}
 case 'save':{let [k,j]=i.split(',');return save(k,val('edited'),Number(j))}
 case 'history':dialog('历史版本',small('仅能恢复与当前定稿范围相同的版本。恢复会再创建一个版本。')+(book.rev===1?text('目前只有初版。'):Array.from({length:book.rev-1},(_,j)=>btn('peek','查看版本 '+(book.rev-j-1),'line',book.rev-j-1)).join('')));break;
 case 'peek':{
  let b=await api('open',{...id(),version:Number(i)});
  dialog('版本 '+i+' · '+esc(b.name),text(b.plan.intro)+text(b.plan.outline)+text(b.pages.at(-1)?.body)+btn('restore','恢复此版本','primary',i));break}
 case 'restore':book=await api('restore',{...id(),version:Number(i)});state=await api('state');close();draw();break;
 case 'saveprefs':state=await api('prefs',{...state.prefs,like:val('plike'),avoid:val('pavoid'),learn:$('#learn').checked});form={...form,like:val('plike'),avoid:val('pavoid')};sessionStorage.setItem('form',JSON.stringify(form));warn('已保存');break;
 case 'savemodel':{
 const routes={};for(const k in stages)routes[k]={provider:val('p'+k),model:val('m'+k),tip:val('t'+k)};
 state=await api('prefs',{...state.prefs,routes});models();warn('已保存岗位设置');break}
 case 'accept':{
 const p=book.pages.at(-1);const rule=p.review.issues[i].fix;
 state=await api('memory',{scope:book.id,model:p.model,rule});warn('已记入本书的模型反馈');break}
 case 'learn':case 'global':{
 const cfg=state.prefs.routes.draft,rule=val(a==='global'?'global':'rule');
 if(!rule)throw Error('请填写要记住的要求。');
 state=await api('memory',{scope:a==='global'?'all':book.id,rule,model:a==='learn'&&$('#only').checked?cfg.provider+'/'+(cfg.model||'默认'):'all'});a==='learn'?draw():prefs();break}
 case 'toggle':case 'toggleBook':state=await api('memory',{id:i,scope:a==='toggle'?'all':book.id});a==='toggle'?prefs():draw();break;
 case 'lookup':$('#results').innerHTML=text((await api('search',{...id(),query:val('q')})).result||'没有找到匹配的定稿原文或有效事实。');break;
 case 'export':dialog('导出当前版本',text('文件保存在你选择的位置，可能含剧透和未定稿内容。')+btn('file','仅大纲 .md','primary','outline')+btn('file','大纲与正文 .md','line','md')+btn('file','阅读文本 .txt','line','txt')+btn('file','结构化数据 .json','line','json'));break;
 case 'file':exportFile(i);break;
 }}
document.addEventListener('click',async e=>{const b=e.target.closest('button[data-a]');if(!b)return;b.disabled=true;try{await act(b.dataset.a,b.dataset.i)}catch(err){if(modal.open){modal.querySelector('.problem')?.remove();const msg=document.createElement('p');msg.className='problem';msg.textContent=err.message;modal.append(msg)}else warn(err.message)}finally{b.disabled=false}});
document.addEventListener('change',e=>{if(e.target.id==='target'){reviewIndex=Number(e.target.value);draw();return}if(e.target.dataset.stage){$('#m'+e.target.dataset.stage).value='';route(e.target.dataset.stage)}if(e.target.id==='chapter'){page=Number(e.target.value);draw()}readForm()});
document.addEventListener('input',e=>{if(e.target.id==='search')all('.shelfitem').forEach(t=>t.hidden=!t.textContent.includes(e.target.value.trim()));else readForm()});
(async()=>{try{state=await api('state');form=JSON.parse(sessionStorage.getItem('form')||'null');home();if(state.task.status==='running'){currentJob=state.task.serial;poll(state.task)}}catch(e){main.textContent=e.message}})();
