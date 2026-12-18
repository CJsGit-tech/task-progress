const { chromium } = require('playwright');
const {spawn,spawnSync}=require('node:child_process');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const assert=require('node:assert/strict');
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'task-panel-'));
const env={...process.env,CODEX_HOME:tmp,CODEX_THREAD_ID:'qa-chat'};
let child,lines,id=0,browser;
function start(){
  child=spawn('python3',['-B','plugins/task-progress/server.py'],{env,stdio:['pipe','pipe','inherit']});
  lines=require('node:readline').createInterface({input:child.stdout})[Symbol.asyncIterator]();
}
async function rpc(method,params){
  child.stdin.write(JSON.stringify({jsonrpc:'2.0',id:++id,method,params})+'\n');
  let r=JSON.parse((await lines.next()).value).result;
  if(r.isError)throw Error(r.content[0].text);
  return r;
}
async function call(action,payload={}){
  return JSON.parse((await rpc('tools/call',{name:'progress',arguments:{action,payload}})).content[0].text)
}
async function stop(){
 const closed=new Promise(resolve=>child.once('exit',resolve));child.stdin.end();await closed;
}
const ids={plan:'meal',step:'pickup',test:'test_wrong_meal'};
function test(ok){
  fs.writeFileSync(path.join(tmp,'test_meal.py'),"import unittest\nclass Pickup(unittest.TestCase):\n    def test_wrong_meal(self): self.assertFalse(accepts(42, 17))\ndef accepts(order, pickup): return "+ (ok?'order == pickup':'True') +"\n");
  let r=spawnSync('python3',['-B','-m','unittest','-v'],{cwd:tmp,encoding:'utf8'});
  assert.equal(r.status,ok?0:1);
  return r.stderr.split('\n')[0]
}
// Optional recording uses the real loopback service in a disposable home.
async function record(url,steps){
 const size={width:430,height:780};
 const context=await browser.newContext({
   locale:'en-US',colorScheme:'light',viewport:size,
   recordVideo:{dir:tmp,size}
 });
 const page=await context.newPage(),video=page.video();
 const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms));
 const banner=label=>page.locator('#activity').getByText(label).first().waitFor({timeout:7000});
 fs.mkdirSync('assets/screenshots',{recursive:true});
 fs.mkdirSync('assets/demo',{recursive:true});
 await call('planning',{title:'Restaurant pickup checks'});
 await page.goto(url);
 await banner('Planning');
 await pause(3000);
 await call('create',{id:ids.plan,title:'Restaurant pickup checks',steps});
 await call('step',{plan:ids.plan,step:'setup',status:'running'});
 await banner('Prepare the order');
 await pause(3000);
 await call('step',{plan:ids.plan,step:'setup',status:'passed',evidence:'Order fixture ready'});
 await call('step',{...ids,status:'running'});
 await banner('Verify restaurant pickup');
 await pause(3500);
 await call('result',{...ids,revision:1,run:'fixture-before',status:'failed',evidence:test(false)});
 await banner('Needs attention');
 await pause(1800);
 await page.getByText('Rerun',{exact:true}).waitFor();
 await pause(3000);
 await page.screenshot({path:'assets/screenshots/panel-light.png',fullPage:true});
 await page.emulateMedia({colorScheme:'dark'});
 await page.locator('#locale').click();
 await banner('需要處理');
 await pause(3000);
 await page.screenshot({path:'assets/screenshots/panel-dark-zh.png',fullPage:true});
 await page.locator('#locale').click();
 await page.getByText('Rerun',{exact:true}).click();
 await page.getByText(/Queued for/).first().waitFor();
 assert.deepEqual((await call('state')).requests,[{...ids,check:ids.test}]);
 await pause(3000);
 const output=test(true);
 await call('result',{...ids,revision:1,run:'fixture-after',status:'passed',evidence:output});
 await page.getByText('1/1 checks passed').waitFor();
 await page.getByText('Reject an incorrect meal').click();
 await page.getByText('Check history · 2').click();
 await pause(4000);
 await call('step',{...ids,status:'passed',evidence:output});
 await call('step',{plan:ids.plan,step:'verify',status:'running'});
 await banner('Review the delivery');
 await pause(2500);
 await call('step',{plan:ids.plan,step:'verify',status:'passed',evidence:'Checked delivery fixture'});
 await banner('Plan complete');
 await pause(3000);
 await context.close();
 await video.saveAs('assets/demo/task-progress.webm');
}
async function checkMatrix(page){
 const kinds=['unit','integration','e2e','regression','visual','performance','security','review','validation','research','manual'];
 const names=['單元','整合','端到端','回歸','視覺','效能','安全','審查','驗證','研究','人工'];
 const checks=kinds.map((kind,i)=>({
   id:kind,kind,title:'Inspect '+kind,expected:'A verified outcome',
   ...(i<4?{command:'python3 -B -m unittest -v'}:{})
 }));
 const target={plan:'checks',step:'sources',check:'research'};
 await call('create',{id:target.plan,title:'Check matrix',steps:[
   {id:'suite',title:'Automated tests',checks:checks.slice(0,4)},
   {id:'sources',title:'Evidence checks',checks:checks.slice(4,-1)},
   {id:'signoff',title:'Confirm delivery',checks:checks.slice(-1)}
 ]});
 await call('step',{plan:'checks',step:'suite',status:'running'});
 const reference='report/2026 <img src=x>';
 await call('result',{...target,revision:1,run:'review',status:'passed',evidence:'Totals match',reference});
 await call('result',{...target,check:'visual',revision:1,run:'viewport',status:'blocked',evidence:'Device unavailable'});
 const current=page.locator('main>section');
 const row=kind=>current.locator('details:has(>summary >[data-kind="'+kind+'"])');
 await current.getByText('1/11 checks passed').waitFor();
 assert.equal(await current.locator(':scope > details[open]').count(),3);
 assert.equal(await row('visual').getAttribute('open'),'');
 assert.equal(await row('manual').getAttribute('open'),'');
 await row('manual').getByText('Awaiting confirmation').waitFor();
 await row('manual').getByText('python3 -I -B scripts/confirm.py --help').waitFor();
 assert.equal(await row('manual').locator('button').count(),0);
 await row('unit').locator(':scope > summary').click();
 await row('unit').getByText('Copy command').waitFor();
 await row('unit').getByText('Rerun',{exact:true}).waitFor();
 const research=row('research');
 await research.locator(':scope > summary').click();
 await research.getByText('Totals match',{exact:true}).first().waitFor();
 await research.getByText(reference,{exact:true}).first().waitFor();
 assert.equal(await research.locator('img, code').count(),0);
 await research.getByText('Check history · 1').click();
 assert.equal(await research.getByText(reference,{exact:true}).count(),2);
 await row('visual').locator(':scope > summary').click();
 console.log('PASS CK-16 and CK-17 mixed evidence, waiting, blocked, running and preserved disclosure state');
 for(const colorScheme of ['light','dark']){
   await page.emulateMedia({colorScheme});
   for(const chinese of [false,true]){
     const labels=await current.locator('.kind').allTextContents();
     assert.deepEqual(labels,chinese?names:kinds);
     await research.getByText(chinese?'重新查核':'Recheck',{exact:true}).waitFor();
     await current.getByText(chinese?'1/11 項檢查通過':'1/11 checks passed').waitFor();
     assert.equal(await row('visual').getAttribute('open'),null);
     assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
     await page.locator('#locale').click();
   }
 }
 console.log('PASS CK-19 11 labels in English and Traditional Chinese in light and dark');
 await research.getByText('Recheck',{exact:true}).click();
 await research.getByText('Queued for the next Codex sync.').waitFor();
 const queued=(await call('state')).requests;
 assert.equal(queued.length,1);
 assert.deepEqual([queued[0].plan,queued[0].step,queued[0].test],['checks','sources','research']);
 assert.equal(await research.getByText('Recheck',{exact:true}).isDisabled(),true);
 console.log('PASS CK-18 rerun, evidence recheck and human-only confirmation');
}
(async()=>{
 start();
 await rpc('initialize',{protocolVersion:'2025-06-18'});
 assert.ok((await rpc('tools/list',{})).tools.some(t=>t.name==='show_progress'));
 const steps=[{id:'setup',title:'Prepare the order'},{id:'pickup',title:'Verify restaurant pickup',tests:[{id:ids.test,title:'Reject an incorrect meal',kind:'unit',safe:true,expected:'Wrong meal is rejected',command:'python3 -B -m unittest -v'}]},{id:'verify',title:'Review the delivery'}];
 const planning=await call('planning',{title:'Prepare the first order'});
 assert.equal(planning.tabAction,'inspect');
 assert.equal(planning.openInCodex,null);
 const first=await call('panel',{tabs:[]});
 assert.equal(first.tabAction,'open');
 await call('cancel_planning');
 const {url}=first;
 assert.equal(first.recentRender,false);
 assert.equal((await call('panel')).recentRender,false);
 assert.equal((await fetch(url+'state',{headers:{origin:'https://example.com'}})).status,403);
 browser=await chromium.launch({channel:'chrome',headless:true});
 if(process.argv[2]==='--demo')return await record(url,steps);
 const context=await browser.newContext({locale:'en-US',colorScheme:'light',viewport:{width:365,height:670}});
 const preview=await context.newPage();
 await preview.setContent('<h1>Existing preview</h1>');
 const page=await context.newPage();
 page.setDefaultTimeout(9000);
 await page.goto(first.openInCodex.target.url);
 const activity=page.locator('#activity');
 const waitActivity=text=>activity.getByText(text).first().waitFor();
 await page.getByText('Waiting for a multi-step task in this chat.').waitFor();
 const startView=await call('planning',{title:'Plan the next change'});
 assert.deepEqual(first.openInCodex,{placement:'right',target:{type:'browser',url}});
 assert.equal(startView.url,url);
 const resolved=await call('panel',{tabs:[{providerTabId:'tracker',url:page.url()}]});
 assert.equal(resolved.tabAction,'reuse');
 assert.deepEqual(resolved.openInCodex.target,{type:'browser',tabId:'tracker'});
 assert.ok(startView.next.includes('open_in_codex'));
 await waitActivity('Planning');
 await waitActivity('Plan the next change');
 await activity.locator('time').waitFor();
 const saved=await call('create',{id:'old',title:'Furniture placement',steps});
 assert.equal(saved.openInCodex,null);
 assert.equal(saved.tabAction,'update');
 const again=await call('planning',{title:'Same chat'});
 assert.equal(again.tabAction,'inspect');
 const reused=await call('panel',{tabs:[{providerTabId:'tracker',url:page.url()}]});
 assert.equal(reused.tabAction,'reuse');
 assert.equal(reused.openInCodex.target.tabId,'tracker');
 assert.equal(again.openInCodex,null);
 await call('cancel_planning');
 assert.equal(saved.recentRender,true);
 assert.equal(await preview.locator('h1').innerText(),'Existing preview');
 assert.equal(context.pages().length,2);
 await waitActivity('Up next');
 await call('create',{id:'meal',title:'Food delivery',steps});
 await call('step',{...ids,step:'setup',status:'passed',evidence:'Reviewed the order fixture'});
 await call('step',{...ids,status:'running'});
 await waitActivity('In progress');
 await waitActivity('Next · Review the delivery');
 await call('result',{...ids,run:'first',revision:1,status:'failed',evidence:test(false)});
 await waitActivity('Needs attention');
 await page.getByText('Rerun',{exact:true}).first().waitFor();
 await page.getByText('Not verified · failed').waitFor();
 assert.equal(await page.locator('body').evaluate(n=>getComputedStyle(n).backgroundColor),'rgb(255, 255, 255)');
 await page.locator('#locale').click();
 await page.getByText('尚未驗收 · 失敗').waitFor();
 await waitActivity('需要處理');
 await page.getByText('重新執行',{exact:true}).first().waitFor();
 await page.emulateMedia({colorScheme:'dark'});
 assert.equal(await page.locator('body').evaluate(n=>getComputedStyle(n).backgroundColor),'rgb(23, 24, 25)');
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
 await page.locator('#locale').click();
 assert.ok(await page.locator('.archive:not([open])').count());
 if(process.argv[2] && process.argv[2]!=="--demo")await page.screenshot({path:process.argv[2],fullPage:true});
 await page.getByText('Rerun',{exact:true}).first().click();
 await page.getByText(/Queued for/).first().waitFor();
 assert.deepEqual((await call('state')).requests,[{...ids,check:ids.test}]);
 await assert.rejects(call('step',{...ids,status:'passed',evidence:'premature'}));
 await stop();
 await page.getByText('Offline',{exact:true}).waitFor();
 assert.equal(await activity.innerText(),'');
 await page.locator('#locale').click();
 await page.getByText('離線',{exact:true}).waitFor();
 assert.equal(await activity.innerText(),'');
 await page.locator('#locale').click();
 const pass={...ids,run:'second',revision:1,status:'passed',evidence:test(true)};
 start();
 assert.equal((await call('state')).plans.length,2);
 await call('result',pass);await call('result',pass);
 let state=await call('state');
 assert.equal(state.plans[0].steps[1].tests[0].history.length,2);
 assert.equal(state.requests.length,0);
 const restored=await call('panel',{tabs:[{providerTabId:'tracker',url:page.url()}]});
 assert.equal(restored.tabAction,'reconnect');
 assert.equal(restored.openInCodex.target.tabId,'tracker');
 assert.equal(restored.tabPath,first.tabPath);
 assert.notEqual(restored.url,url);
 await page.goto(restored.url);
 const same=await call('panel',{tabs:[{providerTabId:'old',url},{providerTabId:'tracker',url:page.url()}]});
 assert.equal(same.tabAction,'reuse');
 assert.equal(same.openInCodex.target.tabId,'tracker');
 assert.deepEqual(context.pages(),[preview,page]);
 assert.equal(await preview.locator('h1').innerText(),'Existing preview');
 await page.getByText('1/1 checks passed').first().waitFor();
 await call('step',{...ids,status:'passed',evidence:pass.evidence});
 await page.getByText('2/3 steps complete').waitFor();
 assert.equal(await page.locator('main>section>details[open]').count(),0);
 await call('step',{plan:'meal',step:'verify',status:'passed',evidence:'Checked the delivery'});
 await waitActivity('Plan complete');
 await call('planning',{title:'Add a delivery check'});
 await waitActivity('Add a delivery check');
 assert.equal(await page.locator('.archive').count(),2);
 await call('revise',{plan:'meal',step:'verify',title:'Check delivery time'});
 await waitActivity('Plan updated');
 await waitActivity('Check delivery time');
 await call('step',{plan:'meal',step:'verify',status:'passed',evidence:'Checked the time'});
 await waitActivity('Plan complete');
 await call('create',{id:'next',title:'Next task',steps});
 await page.getByRole('heading',{name:'Next task'}).waitFor();
 assert.equal(await page.locator('.archive').count(),2);
 assert.match(await page.locator('.archive>summary').first().innerText(),/Food delivery[\s\S]*3\/3/);
 for(let n=1;n<=5;n++){
   const title='Follow-up '+n;
   await call('planning',{title});
   const lookup=await call('panel',{tabs:[{providerTabId:'tracker',url:page.url()}]});
   assert.equal(lookup.tabAction,'reuse');
   assert.equal(lookup.openInCodex.target.tabId,'tracker');
   await call('create',{id:'follow'+n,title,steps});
   await page.getByRole('heading',{name:title,exact:true}).waitFor({timeout:6000});
   assert.deepEqual(context.pages(),[preview,page]);
 }
 await page.close();
 const dismissed=await call('panel',{tabs:[]});
 assert.equal(dismissed.tabAction,'update');
 assert.equal(dismissed.openInCodex,null);
 assert.equal((await call('panel',{tabs:[],reopen:true})).tabAction,'open');
 assert.deepEqual(context.pages(),[preview]);
 const fresh=await call('planning',{title:'New ordinary task'});
 assert.equal(fresh.tabAction,'inspect');
 assert.equal(fresh.openInCodex,null);
 const missing=await call('panel',{tabs:[]});
 assert.equal(missing.tabAction,'open');
 assert.equal((await call('panel',{tabs:[],pending:true})).tabAction,'update');
 const replacement=await context.newPage();
 await replacement.goto(missing.openInCodex.target.url);
 await replacement.getByText('New ordinary task',{exact:true}).first().waitFor();
 assert.deepEqual(context.pages(),[preview,replacement]);
 console.log('PASS CK-23 real browser tab creation, restart, five follow-ups in one tab and fresh task after dismissal');
 await checkMatrix(replacement);
 console.log('PASS browser live update, real unittest fail/pass, queue, restart, offline state, dedupe, smart expansion, isolation');
})().catch(e=>{console.error(e);process.exitCode=1}).finally(async()=>{
 if(browser)await browser.close();
 if(child&&child.exitCode===null)await stop();
 fs.rmSync(tmp,{recursive:true,force:true})
});
