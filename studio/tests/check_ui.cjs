const fs=require('fs'),vm=require('vm'),assert=require('assert');
const data={},elements={},box={document:{querySelector:k=>elements[k]??={close(){},focus(){}},addEventListener(){}},sessionStorage:{getItem:k=>data[k],setItem:(k,v)=>data[k]=v},history:{replaceState(){}},location:{hash:''},scrollTo(){},window:{webkit:{messageHandlers:{save:{postMessage:x=>box.result=x}}}},fetch:async()=>({ok:true,json:async()=>({providers:{codex:{name:"Test",ready:true}},prefs:{routes:{plan:{provider:"codex"}}},books:[],task:{}})})};
const run=s=>vm.runInNewContext(s,box);
run(fs.readFileSync(require('path').join(__dirname,'../web/app.js'),'utf8'));
setImmediate(async()=>{
 let main=elements['#main'];assert.match(main.innerHTML,/生成大纲/);assert(!main.innerHTML.includes('样书'));
 Object.entries({wish:'A',genre:'B',count:'12',size:'2300',like:'',avoid:'',guidance:''}).forEach(([k,v])=>elements['#'+k]={value:v,dataset:{keys:'1'},checked:false,focus(){}});
 run('begin=(kind,params)=>({kind,params})');
 let a=await run("act('generate')");assert(a.params.spec.keywords&&a.kind==='plan'&&!a.params.first);
 let b=await run("act('compare')");assert(b.kind==='paths');
 run("choices={spec:form,options:[{title:'1',story:'2',draw:'3',risk:'4'}]};showPaths()");
 assert(main.innerHTML.includes('按此生成大纲'));assert.equal((await run("act('selectpath',0)")).params.selected.title,'1');
 run("book={name:'T',plan:{intro:'I',outline:'TEST',volumes:[],cast:[],clues:[],chapters:[{title:'1'}]},pages:[{body:'EXCLUDED'}]};exportFile('outline')");
 assert(box.result.output.includes('TEST')&&!box.result.output.includes('EXCLUDED'));console.log('UI plan, compare, select and outline-only export OK');
 for(const k of ["plan","review","draft"])elements["#p"+k]={value:"codex"};
 run("state.prefs.routes.review=state.prefs.routes.draft=state.prefs.routes.plan;state.prefs.learn=true;state.books=[];models()");
 assert.match(main.innerHTML,/公开样本盲评/);assert.match(main.innerHTML,/测试连接/);
 run("book={id:'test',rev:1,plan:{genre:'G',chapters:[]},spec:{count:1,size:2000},pages:[]};api=async()=>({report:null,trends:[],log:[],pins:[]});tab='审美';draw()");
 assert.match(main.innerHTML,/开始两遍评审/);assert.match(main.innerHTML,/盲选两个版本/);
 await run("api=async()=>({report:{reviewer:'R',scope:['X'],first:{keep:[],drift:[],response:'H'},second:{preserve:'V',findings:[{lens:'L',observation:'O',option:'Z',tradeoff:'T',evidence:[{source:'A',quote:'<Y>'}]}]}},trends:[],log:[],pins:[]});loadInsights()");
 assert.match(elements['#insights'].innerHTML,/有道理/);assert.match(elements['#insights'].innerHTML,/&lt;Y&gt;/);
 run("api=async(c)=>c==='notes'?[]:{pins:[]};tab='本书记忆';draw()");
 assert.match(main.innerHTML,/固定事实与别名/);
 console.log('UI probe, calibration, blind comparison, evidence, feedback and pins OK')
})
