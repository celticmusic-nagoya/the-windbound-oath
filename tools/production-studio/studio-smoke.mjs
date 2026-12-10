import {chromium} from 'playwright';
import {spawn} from 'node:child_process';
import {mkdir,mkdtemp,open,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {createReadStream} from 'node:fs';
import {execFileSync} from 'node:child_process';
await mkdir('qa-output',{recursive:true});
const server=spawn('python3',['-m','http.server','8765','--bind','127.0.0.1'],{stdio:'ignore'});
let browser;
try {
 for(let i=0;i<40;i++){try{if((await fetch('http://127.0.0.1:8765')).ok)break;}catch{}await new Promise(r=>setTimeout(r,250));}
 browser=await chromium.launch({args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
 // Deterministic navigation: avoid smooth-scroll movement during Playwright's hit testing.
 const page=await browser.newPage({viewport:{width:390,height:844},deviceScaleFactor:1,reducedMotion:'reduce'});
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 const fixtureBranch='feature/fixture',fixtureHead='a'.repeat(40),previousHead='b'.repeat(40);
 const mockRun=(id,sha,status,conclusion,branch=fixtureBranch)=>({id,name:'fixture run '+id,head_sha:sha,head_branch:branch,status,conclusion,updated_at:'2026-11-25T00:00:00Z'});
 let bulkFail=false;let artifactMode='valid';let evidenceFixture=[];const liveHead='c'.repeat(40);
 await page.route('https://api.github.com/**',route=>{
  const url=new URL(route.request().url());
  if(url.pathname.endsWith('/contents/docs/production/region_master'))return route.fulfill({json:evidenceFixture});
  if(url.pathname.endsWith('/pulls')&&url.searchParams.get('sort')==='updated')return bulkFail?route.fulfill({status:403}):route.fulfill({json:[427,421,364,468,485,484,493].map(number=>({number,state:'open',draft:true,head:{sha:liveHead,ref:fixtureBranch},updated_at:'2026-11-26'}))});
  if(url.pathname.includes('/pulls/'))return route.fulfill({json:{state:'open',draft:true,head:{sha:fixtureHead,ref:fixtureBranch},updated_at:'2026-11-22'}});
  if(url.pathname.endsWith('/actions/artifacts'))return route.fulfill({json:{artifacts:['two-hero-tree-v55-island-source','two-forest-v52-native-virtual-qa','two-sanctuary-v58-native-scenery','two-v59-ruin-2d-references'].map((name,i)=>({id:15000000+i,name,expired:false,size_in_bytes:100,created_at:'2026-11-26T00:00:00Z',workflow_run:{id:200+i,head_branch:'docs/ireland-world-source-grounded-plan-20261123',head_sha:fixtureHead,repository_id:1408120919,head_repository_id:1408120919}}))}});
  if(url.pathname.endsWith('/artifacts')){
   const a={id:123,name:'fixture artifact',expired:false,expires_at:new Date(Date.now()+86400000).toISOString(),size_in_bytes:1048576};
   if(artifactMode==='invalid')return route.fulfill({json:{total_count:2,artifacts:[a,a]}});
   if(artifactMode==='mismatch')return route.fulfill({json:{total_count:1,artifacts:[{...a,workflow_run:{id:999,head_sha:previousHead}}]}});
   if(artifactMode==='unknown')return route.fulfill({json:{total_count:1,artifacts:[{...a,expires_at:null}]}});
   if(artifactMode==='expired')return route.fulfill({json:{total_count:1,artifacts:[{...a,expires_at:'2000-01-01T00:00:00Z'}]}});
   return route.fulfill({json:{total_count:1,artifacts:[a]}});
  }
  return route.fulfill({json:{workflow_runs:url.searchParams.has('branch')?[mockRun(5,fixtureHead,'in_progress',null),mockRun(4,fixtureHead,'completed','failure'),mockRun(3,previousHead,'completed','success'),mockRun(2,previousHead,'completed','failure'),mockRun(9,fixtureHead,'completed','success','other-branch')]:[mockRun(21,fixtureHead,'completed','failure'),mockRun(22,previousHead,'completed','success'),mockRun(23,fixtureHead,'completed','success','other-branch'),mockRun(24,liveHead,'in_progress',null)]}});
 });
 await page.route('https://raw.githubusercontent.com/**',route=>route.fulfill({status:200,contentType:'image/svg+xml',body:'<svg xmlns="http://www.w3.org/2000/svg" width="1420" height="360" viewBox="0 0 1420 360"><rect width="1420" height="360" fill="white"/></svg>'}));
 await page.goto('http://127.0.0.1:8765/index.html#all');
 await page.waitForFunction(()=>document.querySelector('#status').textContent.includes('取得完了'));
 // Integrated dashboard: reuse global Actions snapshot, no separate polling.
 await page.waitForFunction(()=>document.querySelectorAll('#handoff-cards .handoff-card').length===7&&document.querySelectorAll('#handoff-cards .handoff-run-evidence a[href$="/actions/runs/21"]').length===7);
 const handoffCards=page.locator('#handoff-cards .handoff-card');
 assert.equal(await page.locator('#handoff-cards a[href$="/actions/runs/22"],#handoff-cards a[href$="/actions/runs/23"]').count(),0);
 assert.equal(await page.locator('#handoff-cards a[href$="/actions/runs/21"]').count(),7);
 assert.match(await page.locator('#handoff-cards .handoff-run-evidence').first().innerText(),/failure/);
 const handoffSearch=page.locator('#handoff-search');
 await handoffSearch.fill('493');
 assert.equal(await handoffCards.filter({visible:true}).count(),1);
 assert.match(await page.locator('#handoff-filter-status').innerText(),/1 \/ 7/);
 assert.match(await handoffCards.filter({visible:true}).innerText(),/環境再利用/);
 await handoffSearch.fill(fixtureHead);assert.equal(await handoffCards.filter({visible:true}).count(),7);
 await handoffSearch.fill('');assert.equal(await handoffCards.filter({visible:true}).count(),7);
 for(const width of [390,1280]){await page.setViewportSize({width,height:844});assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'integrated dashboard overflow');}
 await page.setViewportSize({width:390,height:844});
 // Exact revision separation, active/failed runs, and the prior successful artifact path.
 const project=page.locator('#projects > article').first();
 await project.locator('[data-revision="current"]').first().waitFor();
 assert.deepEqual(await project.locator('[data-revision="current"]').evaluateAll(es=>es.map(e=>e.dataset.runId)),['5','4']);
 assert.equal(await project.locator('[data-revision="prior"]').getAttribute('data-run-id'),'3');
 assert.ok((await project.locator('[data-revision="current"]').nth(1).innerText()).includes('failure'));
 const prior=project.locator('.project-prior-run');
 await prior.locator(':scope > summary').focus();await prior.locator(':scope > summary').press('Enter');
 await page.waitForFunction(()=>document.querySelector('.project-prior-run').open);
 await prior.getByRole('button',{name:'このrunの成果物一覧',exact:true}).click();
 await prior.locator('.artifact-results').getByText('fixture artifact',{exact:true}).waitFor();
 assert.ok((await prior.locator('.artifact-results').innerText()).includes(previousHead));
 assert.equal(await prior.locator('.artifact-results a').getAttribute('href'),'https://github.com/celticmusic-nagoya/the-windbound-oath/actions/runs/3/artifacts/123');
 const reloadArtifact=prior.getByRole('button',{name:'成果物一覧を再取得',exact:true});
 for(const [mode,expected] of [['invalid','成果物ID・名称不正'],['mismatch','成果物のrun・HEAD不一致'],['unknown','期限情報未確認'],['expired','期限切れ']]){
  artifactMode=mode;await reloadArtifact.click();
  await prior.locator('.artifact-results').getByText(expected,{exact:false}).waitFor();
  assert.equal(await prior.locator('.artifact-results a').count(),0);
 }
 artifactMode='valid';await reloadArtifact.click();
 await prior.locator('.artifact-results a').waitFor();
 assert.ok((await prior.locator('.artifact-results').innerText()).includes('1.00 MiB'));
 await prior.locator(':scope > summary').press('Enter');
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'project runs mobile overflow');
 // Pointer check before the long inspection. Test the summary label rather than its blank right-hand area.
 const localSummary=page.locator('#local-title > summary');
 await localSummary.click({position:{x:24,y:22}});
 await page.waitForFunction(()=>document.querySelector('#local-title').open===true);
 await localSummary.click({position:{x:24,y:22}});
 await page.waitForFunction(()=>document.querySelector('#local-title').open===false);
 // Source-pinned Ireland blueprint preview must stay within the mobile viewport.
 const blueprint=page.locator('#area-blueprints .blueprint-preview img');
 await blueprint.waitFor({state:'attached'});
 await blueprint.scrollIntoViewIfNeeded();
 await blueprint.waitFor({state:'visible'});
 await page.waitForFunction(()=>{const image=document.querySelector("#area-blueprints .blueprint-preview img");return image?.complete&&image.naturalWidth===1420;});
 await blueprint.evaluate(e=>e.decode());
 assert.ok(await blueprint.evaluate(e=>e.naturalWidth===1420));
 assert.ok(await blueprint.evaluate(e=>e.getBoundingClientRect().right<=innerWidth+1));
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 // Eight areas: coarse evidence estimate, no fake full-area completion, source links and stale HEAD.
 const progress=page.locator('#area-progress');
 assert.equal(await progress.locator('.area-progress-card').count(),8);
 assert.deepEqual(await progress.locator('progress').evaluateAll(es=>es.map(e=>e.value)),[45,45,45,45,35,45,45,10]);
 const river=progress.locator('[data-area-id="RIVER_CORRIDOR"]');
 await river.locator('summary').first().click();
 assert.match(await river.innerText(),/ゲーム統合： 未確認/);
 assert.match(await river.getByRole('link',{name:'下流メッシュ V28'}).getAttribute('href'),/3440af1b22a9c87c55237bab25921aa20aa80d34.*V28.json$/);
 assert.equal(await progress.locator('.area-module').count(),29);
 await river.locator('.area-modules > summary').click();
 evidenceFixture=await page.evaluate(()=>Object.entries(AREA_BASELINE_FILES).map(([name,sha])=>({name,sha,type:"file"})));
 evidenceFixture.push({name:"RILDE_C03_NEW_RECEIPT_V99.json",sha:"e".repeat(40),type:"file"});
 evidenceFixture.find(x=>x.name==="RILDE_C03_DEPTH_WATER_RECEIPT_V34.json").sha="f".repeat(40);
 await page.evaluate(()=>window.dispatchEvent(new CustomEvent('studio-live-pulls',{detail:[{number:482,head:{sha:'d'.repeat(40)}}]})));
 await page.waitForFunction(()=>document.querySelector('#area-new-evidence summary').textContent.includes('2件'));
 assert.match(await river.locator('.area-current-score').innerText(),/約 35%/);
 assert.match(await river.locator('[data-source="RILDE_C03_DEPTH_WATER_RECEIPT_V34.json"] .module-evidence-status').innerText(),/前回評価を保持/);
 assert.equal(await page.locator('#area-new-evidence a').count(),2);
 assert.match(await page.locator('#area-new-evidence a').last().getAttribute('href'),/d{40}/);
 await page.evaluate(()=>window.dispatchEvent(new CustomEvent('studio-live-pulls',{detail:[{number:482,head:{sha:AREA_SNAPSHOT.heads[482]}}]})));
 assert.match(await river.locator('.area-current-score').innerText(),/約 45%/);
 await page.evaluate(()=>window.dispatchEvent(new CustomEvent('studio-live-pulls',{detail:[{number:482,head:{sha:'d'.repeat(40)}}]})));

 assert.match(await river.locator('.area-progress-freshness').innerText(),/再評価要/);
 assert.equal(await river.locator('progress').evaluate(e=>e.value),45);
 await page.evaluate(()=>window.dispatchEvent(new CustomEvent('studio-live-pulls',{detail:[]})));
 assert.match(await river.locator('.area-current-score').innerText(),/未照合/);
 assert.equal(await river.locator('.area-module[data-source][data-verified="yes"]').count(),0);
 assert.match(await page.locator('#area-new-evidence summary').innerText(),/未照合/);
 assert.equal(await river.locator('progress').evaluate(e=>e.value),45);
 await page.evaluate(()=>window.dispatchEvent(new CustomEvent('studio-live-pulls',{detail:[{number:482,head:{sha:AREA_SNAPSHOT.heads[482]}}]})));
 assert.match(await river.locator('.area-current-score').innerText(),/約 45%/);
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'area progress overflow');
 await progress.screenshot({path:'qa-output/area-progress-mobile.png'});
 // Local audit fixture tests the presentation contract, not asset QA.
 const audit={schema:'two.cliff.image_space_geometry_audit.v01',checks:{point_count:8,feature_count:1},comparison_ready:false,reason:'fixture',qa:{G1:'BLOCKED',G2:'NOT_RUN',G3:'NOT_RUN',G4:'NOT_RUN'},required_render_contract:{tolerance_px:null,uncertainty_px:null},derived:[{id:'fixture_rim',point_count:8,polyline_length_px:608.628,world_metric:null}]};
 const auditInput=page.locator('#blueprint-audit-file'),auditResult=page.locator('#blueprint-audit-result');
 await auditInput.setInputFiles({name:'audit.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(audit))});
 await page.waitForFunction(()=>document.querySelector('#blueprint-audit-result').textContent.includes('608.628 px'));
 assert.ok((await auditResult.innerText()).includes('G1: BLOCKED'));
 assert.ok((await auditResult.innerText()).includes('許容誤差(px): 未記録'));
 assert.ok((await auditResult.innerText()).includes('実寸未確定'));
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 await auditInput.setInputFiles({name:'invalid.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify({...audit,derived:[{...audit.derived[0],world_metric:42}]}))});
 await page.waitForFunction(()=>document.querySelector('#blueprint-audit-result').textContent.includes('計測JSON検査失敗'));
 assert.ok(!(await auditResult.innerText()).includes('608.628 px'));
 // Provisional placement export/import; no invented default coordinates.
 const placement=page.locator('#placement-editor'),placementStatus=page.locator('#placement-status');
 const east=placement.getByRole('spinbutton',{name:'X 東 (m)',exact:true});
 assert.equal(await east.inputValue(),'');
 await east.fill('125.25');
 await placement.getByRole('button',{name:'配置案に反映',exact:true}).click();
 assert.ok((await placementStatus.innerText()).includes('revision 1'));
 await placement.getByRole('combobox',{name:'配置エリア'}).selectOption('1');
 assert.equal(await east.inputValue(),'');
 await placement.getByRole('combobox',{name:'配置エリア'}).selectOption('0');
 assert.equal(await east.inputValue(),'125.25');
 const downloadPromise=page.waitForEvent('download');
 await placement.getByRole('button',{name:'配置案JSONを書き出す'}).click();
 const download=await downloadPromise;
 const saved=JSON.parse(await (await import('node:fs/promises')).readFile(await download.path(),'utf8'));
 assert.equal(saved.status,'PROVISIONAL');assert.equal(saved.coordinate_contract.origin,null);assert.equal(saved.areas.length,8);assert.equal(saved.areas[0].x_m,125.25);assert.equal(saved.areas[0].y_m,null);
 saved.areas[0].x_m=250; saved.revision=2;
 const input=page.locator('#placement-import');
 await input.setInputFiles({name:'placement.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(saved))});
 await page.waitForFunction(()=>document.querySelector('#placement-status').textContent.includes('revision 2'));
 assert.equal(await east.inputValue(),'250');
 await input.setInputFiles({name:'invalid-placement.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify({...saved,status:'ADOPTED'}))});
 await page.waitForFunction(()=>document.querySelector('#placement-status').textContent.includes('配置案読込失敗'));
 assert.equal(await east.inputValue(),'250');
 // Overview uses only entered XY, equal scale, north-up and CCW yaw.
 const plot=page.locator('#placement-overview'),plotNote=page.locator('#placement-overview-note');
 assert.equal(await plot.locator('[data-area-id]').count(),0);
 assert.ok((await plotNote.innerText()).includes('0/8'));
 saved.revision=3;
 Object.assign(saved.areas[0],{x_m:0,y_m:0,yaw_deg:90});
 Object.assign(saved.areas[1],{x_m:100,y_m:100,yaw_deg:0});
 Object.assign(saved.areas[2],{x_m:100,y_m:100});
 await input.setInputFiles({name:'overview.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(saved))});
 await page.waitForFunction(()=>document.querySelector('#placement-status').textContent.includes('revision 3'));
 assert.equal(await plot.locator('[data-area-id]').count(),3);
 const pointA=plot.locator('[data-area-id="RILDE_VILLAGE"]'),pointB=plot.locator('[data-area-id="WINDWAITING_CLIFF"]');
 const dx=Number(await pointB.getAttribute('cx'))-Number(await pointA.getAttribute('cx'));
 const dy=Number(await pointA.getAttribute('cy'))-Number(await pointB.getAttribute('cy'));
 assert.ok(dx>0&&Math.abs(dx-dy)<1e-6,'equal-scale north-up');
 const yaw=plot.locator('[data-yaw-area="RILDE_VILLAGE"]');
 assert.ok(Number(await yaw.getAttribute('y2'))<Number(await yaw.getAttribute('y1')));
 assert.ok((await plotNote.innerText()).includes('同一点 1'));
 assert.equal(await plot.locator('[data-yaw-area]').count(),2);
 await placement.screenshot({path:'qa-output/placement-overview-mobile.png'});
 // Anchor pair: incomplete data blocked, 90-degree rotation, vertical residual and conservative verdicts.
 const anchor=page.locator('#placement-anchor-check'),result=page.locator('#anchor-result');
 await anchor.locator(':scope > summary').click();
 assert.ok((await result.innerText()).includes('BLOCKED'));
 saved.revision=4;
 Object.assign(saved.areas[0],{x_m:0,y_m:0,z_m:0,yaw_deg:90});
 Object.assign(saved.areas[1],{x_m:0,y_m:10,z_m:3,yaw_deg:0});
 await input.setInputFiles({name:'anchors.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(saved))});
 await page.waitForFunction(()=>document.querySelector('#placement-status').textContent.includes('revision 4'));
 for(const [name,value] of [['A local X (m)','10'],['A local Y (m)','0'],['A local Z (m)','0'],['B local X (m)','0'],['B local Y (m)','0'],['B local Z (m)','0']])await anchor.getByRole('spinbutton',{name,exact:true}).fill(value);
 assert.ok((await result.innerText()).includes('3D残差 r: 3 m'));
 assert.ok((await result.innerText()).includes('BLOCKED'));
 await anchor.getByRole('spinbutton',{name:'合成不確かさ u (m)',exact:true}).fill('0.2');
 const tol=anchor.getByRole('spinbutton',{name:'許容誤差 t (m)',exact:true});
 for(const [value,verdict] of [['4','PASS'],['2','OUTSIDE'],['3','HOLD']]){await tol.fill(value);assert.equal(await result.getAttribute('data-verdict'),verdict);}
 await anchor.getByRole('combobox',{name:'アンカー B エリア'}).selectOption('0');
 assert.equal(await result.getAttribute('data-verdict'),null);
 assert.ok((await result.innerText()).includes('別の2エリア'));
 await anchor.getByRole('combobox',{name:'アンカー B エリア'}).selectOption('1');
 assert.equal(await result.getAttribute('data-verdict'),'HOLD');
 // Export the full calculation context; re-import inputs only, never trust a saved verdict.
 const receiptButton=anchor.getByRole('button',{name:'検査結果JSONを書き出す',exact:true});
 const receiptDownloadPromise=page.waitForEvent('download');
 await receiptButton.click();
 const receiptDownload=await receiptDownloadPromise;
 const receipt=JSON.parse(await (await import('node:fs/promises')).readFile(await receiptDownload.path(),'utf8'));
 assert.equal(receipt.schema,'two.studio.anchor_residual_receipt.v1');
 assert.equal(receipt.status,'PROVISIONAL');assert.equal(receipt.independent_qa,'NOT_RUN');
 assert.equal(receipt.placement_revision,4);assert.equal(receipt.verdict,'HOLD');
 assert.equal(receipt.residual_m,3);assert.equal(receipt.anchors[0].placement.yaw_deg,90);
 assert.equal(receipt.anchors[0].local_xyz_m[0],10);assert.equal(receipt.uncertainty_m,0.2);
 await tol.fill('4');assert.equal(await result.getAttribute('data-verdict'),'PASS');
 const receiptInput=page.locator('#anchor-receipt-import');
 await receiptInput.setInputFiles({name:'receipt.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify({...receipt,verdict:'PASS',residual_m:0}))});
 await page.waitForFunction(()=>document.querySelector('#anchor-receipt-status').textContent.includes('再計算完了'));
 assert.equal(await tol.inputValue(),'3');assert.equal(await result.getAttribute('data-verdict'),'HOLD');
 const mismatch=structuredClone(receipt);mismatch.anchors[0].placement.x_m=999;
 await receiptInput.setInputFiles({name:'mismatch.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(mismatch))});
 await page.waitForFunction(()=>document.querySelector('#anchor-receipt-status').textContent.includes('読込失敗'));
 assert.equal(await tol.inputValue(),'3');assert.equal(await result.getAttribute('data-verdict'),'HOLD');
 await tol.fill('');assert.equal(await receiptButton.isDisabled(),true);
 await tol.fill('3');
 // Batch uses the same solver and validates exact transforms/revision. Never trust claimed verdicts.
 const batch=page.locator('#anchor-batch'),batchStatus=page.locator('#anchor-batch-status'),batchResults=page.locator('#anchor-batch-results');
 await batch.locator('summary').focus();
 await batch.locator('summary').press('Enter');
 await page.waitForFunction(()=>document.querySelector('#anchor-batch').open);
 const batchFile=page.locator('#anchor-batch-import');
 const jsonFile=(name,data)=>({name,mimeType:'application/json',buffer:Buffer.from(JSON.stringify(data))});
 await batchFile.setInputFiles([jsonFile('hold.json',{...receipt,verdict:'PASS'}),jsonFile('pass.json',{...receipt,tolerance_m:4,verdict:'OUTSIDE'}),jsonFile('outside.json',{...receipt,tolerance_m:2}),jsonFile('duplicate.json',receipt),jsonFile('wrong-placement.json',mismatch)]);
 await page.waitForFunction(()=>document.querySelector('#anchor-batch-status').textContent.includes('REJECTED 2'));
 assert.equal(await batchResults.locator('[data-verdict="PASS"]').count(),1);
 assert.equal(await batchResults.locator('[data-verdict="HOLD"]').count(),1);
 assert.equal(await batchResults.locator('[data-verdict="OUTSIDE"]').count(),1);
 assert.equal(await batchResults.locator('[data-verdict="REJECTED"]').count(),2);
 assert.equal(await batchResults.locator('article').first().getAttribute('data-verdict'),'OUTSIDE');
 assert.ok((await batchResults.innerText()).includes('同一入力の重複'));
 assert.ok((await batchResults.innerText()).includes('配置スナップショット不一致'));
 const handoffButton=batch.getByRole('button',{name:'一括検査・修正候補JSONを書き出す',exact:true});
 const handoffDownloadPromise=page.waitForEvent('download');
 await handoffButton.click();
 const handoffDownload=await handoffDownloadPromise;
 const handoff=JSON.parse(await (await import('node:fs/promises')).readFile(await handoffDownload.path(),'utf8'));
 assert.equal(handoff.schema,'two.studio.anchor_batch_handoff.v1');
 assert.equal(handoff.status,'PROVISIONAL');assert.equal(handoff.assignment,'UNASSIGNED');
 assert.equal(handoff.independent_qa,'NOT_RUN');assert.equal(handoff.placement_revision,4);
 assert.deepEqual(handoff.counts,{PASS:1,HOLD:1,OUTSIDE:1,REJECTED:2});
 assert.equal(handoff.items[0].action,'REVIEW_PLACEMENT');
 assert.equal(handoff.items[0].priority,1);
 assert.ok(Math.abs(handoff.items[0].upper_margin_m-1.2)<1e-9);
 assert.equal(handoff.items[0].result.r,3);
 assert.equal(handoff.items[1].action,'REMEASURE');
 assert.equal(handoff.items[2].action,'NO_POSITION_ACTION');
 assert.equal(handoff.items[3].action,'REVIEW_INPUT');
 assert.equal(handoff.items[0].area_ids[0],'RILDE_VILLAGE');
// The existing Python engine contract consumes the actual browser export read-only.
 const handoffBytes=await (await import('node:fs/promises')).readFile(await handoffDownload.path());
 const check=JSON.parse(execFileSync('python3',['anchor-handoff-preflight.py',await handoffDownload.path()],{encoding:'utf8'}));
 assert.equal(check.input_sha256,createHash('sha256').update(handoffBytes).digest('hex'));
 assert.equal(check.factory_ready,false);assert.equal(check.native_observation,false);
 assert.equal(check.items[0].evidence_class,'PROVISIONAL_DESIGN');
 assert.equal(check.items[0].result.verdict,'OUTSIDE');
 assert.equal(check.items[0].claimed_result_matches,true);
 assert.equal(check.items[1].result.verdict,'HOLD');
 assert.equal(check.items[2].result.verdict,'PASS');
 assert.equal(check.items[3].verdict,'REJECTED');
 const altered=structuredClone(handoff);altered.items[0].result.r=0;altered.items[0].result.verdict='PASS';
 altered.items[1].placement[0].x_m=999;
 const alteredPath='qa-output/altered-handoff-fixture.json';
 await (await import('node:fs/promises')).writeFile(alteredPath,JSON.stringify(altered));
 const checkedAltered=JSON.parse(execFileSync('python3',['anchor-handoff-preflight.py',alteredPath],{encoding:'utf8'}));
 assert.equal(checkedAltered.items[0].claimed_result_matches,false);
 assert.equal(checkedAltered.items[0].result.verdict,'OUTSIDE');
 assert.equal(checkedAltered.items[0].action,'REVIEW_INPUT');
 assert.equal(checkedAltered.items[1].verdict,'REJECTED');
 assert.equal(checkedAltered.factory_ready,false);
// Read-only report pairing: use actual CLI output, then reject mismatched bytes and promoted execution flags.
 const enginePanel=page.locator('#anchor-engine-preflight');
 await enginePanel.locator(':scope > summary').focus();
 await enginePanel.locator(':scope > summary').press('Enter');
 await page.waitForFunction(()=>document.querySelector('#anchor-engine-preflight').open);
 const originalInput=page.locator('#engine-handoff-original'),reportInput=page.locator('#engine-preflight-report');
 const engineStatus=page.locator('#engine-preflight-status'),engineResults=page.locator('#engine-preflight-results');
 await originalInput.setInputFiles({name:'handoff.json',mimeType:'application/json',buffer:handoffBytes});
 await reportInput.setInputFiles({name:'preflight.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(check))});
 await page.waitForFunction(()=>document.querySelector('#engine-preflight-status').textContent.includes('入力SHA-256一致'));
 assert.equal(await engineResults.locator('article').count(),5);
 assert.ok((await engineStatus.innerText()).includes('実行来歴は未認証'));
 assert.ok((await engineStatus.innerText()).includes('Factory BLOCKED'));
 await reportInput.setInputFiles({name:'invalid.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify({...check,factory_ready:true}))});
 await page.waitForFunction(()=>document.querySelector('#engine-preflight-status').textContent.includes('照合失敗'));
 assert.equal(await engineResults.locator('article').count(),0);
 await reportInput.setInputFiles({name:'preflight.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(check))});
 await page.waitForFunction(()=>document.querySelector('#engine-preflight-status').textContent.includes('入力SHA-256一致'));
 await originalInput.setInputFiles({name:'modified.json',mimeType:'application/json',buffer:Buffer.concat([handoffBytes,Buffer.from(' ')])});
 await page.waitForFunction(()=>document.querySelector('#engine-preflight-status').textContent.includes('照合失敗'));
 assert.equal(await engineResults.locator('article').count(),0);
 await originalInput.setInputFiles([]);
 assert.equal(await engineResults.locator('article').count(),0);


 await east.fill('2');assert.ok((await batchStatus.innerText()).includes('未反映'));assert.equal(await batchResults.locator('article').count(),0);
 assert.equal(await handoffButton.isDisabled(),true);
 await east.fill('0');assert.ok((await batchStatus.innerText()).includes('REJECTED 2'));
 saved.revision=5;
 await input.setInputFiles(jsonFile('new-revision.json',saved));
 await page.waitForFunction(()=>document.querySelector('#anchor-batch-status').textContent.includes('REJECTED 5'));
 assert.equal(await batchResults.locator('[data-verdict="PASS"]').count(),0);
 // Explicit comparison allows an older baseline only in comparison mode.
 const compareMode=page.locator('#anchor-batch-compare');
 await compareMode.check();
 await page.waitForFunction(()=>document.querySelector('#anchor-batch-status').textContent.includes('基準→現在の比較'));
 const invalidBaseline=structuredClone(receipt);invalidBaseline.anchors[0].placement.yaw_deg=999;
 await batchFile.setInputFiles([jsonFile('baseline.json',{...receipt,residual_m:999,verdict:'PASS'}),jsonFile('invalid-baseline.json',invalidBaseline)]);
 await page.waitForFunction(()=>document.querySelector('#anchor-batch-status').textContent.includes('REJECTED 1'));
 assert.ok((await batchResults.innerText()).includes('基準 r4: HOLD / 3 m → 現在 r5: HOLD / 3 m'));
 assert.equal(await batchResults.locator('[data-trend="差を確定できない"]').count(),1);
 const height=placement.getByRole('spinbutton',{name:'Z 上 (m)',exact:true});
 await height.fill('2');
 assert.equal(await batchResults.locator('article').count(),0);
 await placement.getByRole('button',{name:'配置案に反映',exact:true}).click();
 assert.ok((await batchResults.innerText()).includes('基準 r4: HOLD / 3 m → 現在 r6: PASS / 1 m'));
 assert.equal(await batchResults.locator('[data-trend="減少"]').count(),1);
 const comparisonDownloadPromise=page.waitForEvent('download');
 await handoffButton.click();
 const comparisonDownload=await comparisonDownloadPromise;
 const comparison=JSON.parse(await (await import('node:fs/promises')).readFile(await comparisonDownload.path(),'utf8'));
 assert.equal(comparison.mode,'BASELINE_COMPARE');
 assert.equal(comparison.placement_revision,6);
 assert.equal(comparison.items[0].baseline_revision,4);
 assert.equal(comparison.items[0].baseline_result.r,3);
 assert.equal(comparison.items[0].result.r,1);
 assert.equal(comparison.items[0].placement[0].z_m,2);
 assert.equal(comparison.items[0].baseline_placement[0].z_m,0);
 const checkComparison=JSON.parse(execFileSync('python3',['anchor-handoff-preflight.py',await comparisonDownload.path()],{encoding:'utf8'}));
 assert.equal(checkComparison.items[0].baseline_result.r,3);
 assert.equal(checkComparison.items[0].result.r,1);
 assert.equal(checkComparison.items[0].claimed_result_matches,true);
 assert.equal(checkComparison.factory_ready,false);

 await height.fill('');await placement.getByRole('button',{name:'配置案に反映',exact:true}).click();
 assert.ok((await batchResults.innerText()).includes('現在配置のXYZ・回転が未設定'));
 await compareMode.uncheck();
 assert.equal(await batchResults.locator('[data-verdict="REJECTED"]').count(),2);
 await batchFile.setInputFiles([]);assert.equal(await batchResults.locator('article').count(),0);
 await placement.screenshot({path:'qa-output/anchor-residual-mobile.png'});
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'placement mobile overflow');
 // Count project cards only: nested artifact cards are intentional.
 assert.equal(await page.locator('#projects > article').count(),3);
 assert.equal(await page.locator('#projects .artifact-results article').count(),1);
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
 assert.equal(await page.locator('#local-title').evaluate(e=>e.open),false);
 assert.ok(await page.locator('#published-title').evaluate(e=>e.getBoundingClientRect().top)<await page.locator('#projects-title').evaluate(e=>e.getBoundingClientRect().top));
 // After the long anchor workflow use the native keyboard disclosure action.
 // Record hit test / focus diagnostics; no scripted assignment to details.open.
 await localSummary.scrollIntoViewIfNeeded();
 console.log('local disclosure diagnostics',await localSummary.evaluate(el=>{const b=el.getBoundingClientRect();return {rect:{x:b.x,y:b.y,w:b.width,h:b.height},hit:document.elementFromPoint(b.x+24,b.y+22)?.outerHTML.slice(0,180),active:document.activeElement?.tagName,open:el.parentElement.open};}));
 await localSummary.focus();
 await localSummary.press('Enter');
 await page.waitForFunction(()=>document.querySelector('#local-title').open===true);
 assert.equal(await page.locator('#local-title').evaluate(e=>e.open),true);
 const fixture=Buffer.from('diagnostic only');
 await page.locator('#artifact-zip').setInputFiles({name:'diagnostic.zip',mimeType:'application/zip',buffer:fixture});
 await page.locator('#artifact-digest').fill(createHash('sha256').update(fixture).digest('hex'));
 await page.locator('#verify-artifact').click();
 await page.waitForFunction(()=>document.querySelector('#verify-result').textContent.startsWith('PASS:'));
 await page.locator('#artifact-digest').fill('0'.repeat(64));
 await page.locator('#verify-artifact').click();
 await page.waitForFunction(()=>document.querySelector('#verify-result').textContent.startsWith('FAIL:'));
 const zip=execFileSync('python3',['-c',"import io,zipfile,base64,sys; b=io.BytesIO(); z=zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED); z.writestr('diagnostic.png',base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jR1sAAAAASUVORK5CYII=')); z.close(); sys.stdout.buffer.write(b.getvalue())"]);
 await page.locator('#artifact-zip').setInputFiles({name:'diagnostic.zip',mimeType:'application/zip',buffer:zip});
 await page.locator('#preview-zip').click();
 await page.waitForFunction(()=>document.querySelector('#zip-status').textContent.includes('1 件表示'));
 assert.equal(await page.locator('#zip-gallery img').count(),1);
 await page.locator('#artifact-zip').setInputFiles({name:'invalid.zip',mimeType:'application/zip',buffer:Buffer.from('invalid')});
 await page.locator('#preview-zip').click();
 await page.waitForFunction(()=>document.querySelector('#zip-status').textContent.includes('ZIP検査失敗'));
 assert.equal(await page.locator('#zip-gallery img').count(),0);
 // Recovery locator round trip, expired source, strict identity, no fallback after malformed input.
 const rec={schema:'two.studio.artifact-locator.v1',repository:'celticmusic-nagoya/the-windbound-oath',artifact_id:123,run_id:3,head_sha:previousHead,head_branch:'feature/fixture',name:'diagnostic archive',archive_bytes:zip.length,archive_digest:'sha256:'+createHash('sha256').update(zip).digest('hex'),created_at:'2026-11-20T00:00:00Z',expires_at:'2026-11-21T00:00:00Z',metadata_observed_at:'2026-11-20T12:00:00Z',original_artifact_url:'https://github.com/celticmusic-nagoya/the-windbound-oath/actions/runs/3/artifacts/123',preservation_status:'UNVERIFIED',byte_verification:'NOT_RUN',adoption:'UNDETERMINED'};
 const locatorInput=page.locator('#artifact-locator'),locatorStatus=page.locator('#artifact-locator-status'),locatorCheck=page.locator('#verify-artifact'),zipField=page.locator('#artifact-zip'),digestField=page.locator('#artifact-digest'),checkResult=page.locator('#verify-result');
 const loadLocator=async(x)=>locatorInput.setInputFiles({name:'locator.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(x))});
 await loadLocator(rec);await page.waitForFunction(()=>document.querySelector('#artifact-locator-status').textContent.includes('復元情報読込:'));
 assert.match(await locatorStatus.innerText(),/期限経過/);
 assert.equal(await digestField.isDisabled(),true);assert.equal(await digestField.inputValue(),rec.archive_digest.slice(7));
 assert.equal(await page.locator('#artifact-locator-source').getAttribute('href'),rec.original_artifact_url);
 await locatorCheck.click();assert.match(await checkResult.innerText(),/FAIL: 復元情報の容量と不一致/);
 const corrupt=Buffer.from(zip);corrupt[0]^=1;
 await zipField.setInputFiles({name:'wrong.zip',mimeType:'application/zip',buffer:corrupt});
 await locatorCheck.click();await page.waitForFunction(()=>document.querySelector('#verify-result').textContent.startsWith('FAIL: 復元情報のSHA不一致'));
 await zipField.setInputFiles({name:'saved.zip',mimeType:'application/zip',buffer:zip});
 await locatorCheck.click();await page.waitForFunction(()=>document.querySelector('#verify-result').textContent.startsWith('PASS: 復元情報の容量・SHA一致'));
 assert.match(await checkResult.innerText(),/保全／原本再読込／品質は未確認/);
 await page.screenshot({path:'qa-output/artifact-locator-verify.png'});
 for(const change of [{repository:'other/repo'},{original_artifact_url:'https://example.org/'},{head_sha:'bad'},{preservation_status:'PASS'},{archive_bytes:0},{archive_digest:'bad'}]){
  await loadLocator({...rec,...change});await page.waitForFunction(()=>document.querySelector('#artifact-locator-status').textContent.includes('復元情報読込失敗'));
  assert.equal(await locatorCheck.isDisabled(),true);assert.equal(await digestField.inputValue(),'');assert.equal(await page.locator('#artifact-locator-source').isVisible(),false);
 }
 await loadLocator({...rec,archive_digest:null});await page.waitForFunction(()=>document.querySelector('#artifact-locator-status').textContent.includes('SHAなし'));
 assert.equal(await locatorCheck.isDisabled(),true);
 await loadLocator({...rec,archive_bytes:1024**3+1});await page.waitForFunction(()=>document.querySelector('#artifact-locator-status').textContent.includes('1 GiB上限超過'));
 assert.equal(await locatorCheck.isDisabled(),true);
 await locatorInput.setInputFiles({name:'oversize.json',mimeType:'application/json',buffer:Buffer.alloc(16385,32)});
 await page.waitForFunction(()=>document.querySelector('#artifact-locator-status').textContent.includes('16 KiB以内'));assert.equal(await locatorCheck.isDisabled(),true);
 await page.locator('#artifact-locator-clear').click();
 assert.equal(await digestField.isDisabled(),false);assert.equal(await locatorCheck.isDisabled(),false);assert.equal(await checkResult.innerText(),'未照合');
 await digestField.fill(rec.archive_digest.slice(7));await locatorCheck.click();await page.waitForFunction(()=>document.querySelector('#verify-result').textContent.startsWith('PASS: 指定digestと一致'));
 // Existing recent-card handoff must explicitly reset locator mode and prior selected file.
 await loadLocator(rec);await page.waitForFunction(()=>document.querySelector('#artifact-locator-status').textContent.includes('復元情報読込:'));
 await page.locator('#recent-review-artifacts article').first().getByRole('button',{name:'取得したZIPを端末内で見る'}).click();
 assert.equal(await digestField.isDisabled(),false);assert.equal(await zipField.evaluate(x=>x.files.length),0);assert.equal(await checkResult.innerText(),'未照合');
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 console.log('PASS: locator import, exact size/SHA, expired source local restore, wrong bytes/repo/URL/state, missing digest, size bounds, manual and card reset');
 const vertices=Buffer.alloc(36);[0,0,0,1,0,0,0,1,0].forEach((v,i)=>vertices.writeFloatLE(v,i*4));
 const doc={asset:{version:'2.0'},scene:0,scenes:[{nodes:[0]}],nodes:[{mesh:0}],meshes:[{primitives:[{attributes:{POSITION:0}}]}],buffers:[{byteLength:36}],bufferViews:[{buffer:0,byteLength:36,target:34962}],accessors:[{bufferView:0,componentType:5126,count:3,type:'VEC3',min:[0,0,0],max:[1,1,0]}]};
 const raw=Buffer.from(JSON.stringify(doc)),n=Math.ceil(raw.length/4)*4,b=Buffer.alloc(28+n+36);b.writeUInt32LE(0x46546c67,0);b.writeUInt32LE(2,4);b.writeUInt32LE(b.length,8);b.writeUInt32LE(n,12);b.writeUInt32LE(0x4e4f534a,16);b.fill(32,20,20+n);raw.copy(b,20);b.writeUInt32LE(36,20+n);b.writeUInt32LE(0x004e4942,24+n);vertices.copy(b,28+n);
 await page.locator('#model-file').setInputFiles({name:'diagnostic.glb',mimeType:'model/gltf-binary',buffer:b});
 await page.waitForFunction(()=>document.querySelector('#render-status').textContent.includes('基本glTF描画'));
 assert.equal(await page.locator('#model-view canvas').count(),1);
 // Virtual large GLB: inspect headers and JSON only, never read BIN.
 const total=125487140;
 const bigDoc={...doc,buffers:[{byteLength:total}]};
 let rawBig=Buffer.from(JSON.stringify(bigDoc)),nb=Math.ceil(rawBig.length/4)*4;
 bigDoc.buffers[0].byteLength=total-28-nb;
 rawBig=Buffer.from(JSON.stringify(bigDoc));
 assert.equal(Math.ceil(rawBig.length/4)*4,nb);
 const bigHeader=Buffer.alloc(28+nb);
 bigHeader.writeUInt32LE(0x46546c67,0);bigHeader.writeUInt32LE(2,4);bigHeader.writeUInt32LE(total,8);
 bigHeader.writeUInt32LE(nb,12);bigHeader.writeUInt32LE(0x4e4f534a,16);bigHeader.fill(32,20,20+nb);rawBig.copy(bigHeader,20);
 bigHeader.writeUInt32LE(total-bigHeader.length,20+nb);bigHeader.writeUInt32LE(0x004e4942,24+nb);
 const metadataChecks=await page.evaluate(async({bytes,header,total})=>{
  const src=Uint8Array.from(bytes),head=Uint8Array.from(header),binHeader=head.length-8;
  const calls=[];
  const virtual={size:total,arrayBuffer(){throw Error('full read forbidden');},slice(a,b){calls.push([a,b]);if(b>head.length)throw Error('BIN read forbidden');return new Blob([head.slice(a,b)]);}};
  const m=await inspectGlbFile(virtual),legacy=inspectGlb(src.buffer);
  const initialCalls=calls.slice(),bytesRead=initialCalls.reduce((sum,[a,b])=>sum+b-a,0);
  const fail=async f=>{try{await inspectGlbFile(f);return false;}catch{return true;}};
  const truncated={size:total-4,slice:virtual.slice};
  const badHead=head.slice();new DataView(badHead.buffer).setUint32(binHeader,total,true);
  const overflow={size:total,slice(a,b){return new Blob([badHead.slice(a,b)]);}};
  return {same:JSON.stringify(m)===JSON.stringify(legacy),calls:initialCalls,bytesRead,headerBytes:head.length,invalidHeader:await fail(truncated),invalidChunk:await fail(overflow),limit:await fail({size:1024**3+1})};
 },{bytes:Array.from(b),header:Array.from(bigHeader),total});
 assert.equal(metadataChecks.same,true);
 assert.equal(metadataChecks.bytesRead,metadataChecks.headerBytes);
 assert.equal(metadataChecks.calls.length,4);
 assert.equal(metadataChecks.invalidHeader,true);
 assert.equal(metadataChecks.invalidChunk,true);
 assert.equal(metadataChecks.limit,true);
 console.log('PASS: bounded GLB metadata reads '+metadataChecks.bytesRead+' bytes of virtual '+total+'-byte file');
 // Actual local file selection with a generated sparse synthetic fixture, not an asset.
 const sparseDir=await mkdtemp(join(tmpdir(),'two-large-glb-')),sparsePath=join(sparseDir,'large.glb');
 try{
  const fd=await open(sparsePath,'wx');
  try{await fd.writeFile(bigHeader);await fd.truncate(total);}finally{await fd.close();}
  await page.locator('#model-file').setInputFiles(sparsePath);
  await page.waitForFunction(()=>document.querySelector('#model-status').textContent.includes('100 MiB超のため描画なし'));
  assert.match(await page.locator('#model-status').innerText(),/メッシュ 1/);
  assert.match(await page.locator('#render-status').innerText(),/描画せず構造概要のみ検査/);
  await page.locator('#model-file').setInputFiles({name:'diagnostic.glb',mimeType:'model/gltf-binary',buffer:b});
  await page.waitForFunction(()=>document.querySelector('#render-status').textContent.includes('基本glTF描画'));
 }finally{await rm(sparseDir,{recursive:true,force:true});}
 const nativeInput=page.locator('#native-sha-file'),nativeExpected=page.locator('#native-sha-expected'),nativeResult=page.locator('#native-sha-result');
 for(const name of ['diagnostic.glb','diagnostic.vrm','diagnostic.vroid','diagnostic.blend']){
  await nativeInput.setInputFiles({name,mimeType:'application/octet-stream',buffer:b});
  await nativeExpected.fill(createHash('sha256').update(b).digest('hex'));
  await page.locator('#native-sha-verify').click();
  await page.waitForFunction(()=>document.querySelector('#native-sha-result').textContent.startsWith('PASS:'));
  assert.ok((await nativeResult.innerText()).includes('バイト照合のみ・再読込未検証'));
 }
 await nativeExpected.fill('0'.repeat(64));assert.equal(await nativeResult.innerText(),'未照合');
 await page.locator('#native-sha-verify').click();
 await page.waitForFunction(()=>document.querySelector('#native-sha-result').textContent.startsWith('FAIL:'));
 await nativeInput.setInputFiles({name:'invalid.txt',mimeType:'text/plain',buffer:b});
 await page.locator('#native-sha-verify').click();
 assert.ok((await nativeResult.innerText()).includes('対象形式'));
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'native SHA mobile overflow');

 // Real file above both former caps; synthetic bytes, not a valid native asset.
 const largeDir=await mkdtemp(join(tmpdir(),'two-large-sha-')),largePath=join(largeDir,'large.blend');
 try{
  const size=1024**3;
  const fd=await open(largePath,'wx');
  try{await fd.writeFile(Buffer.from('TWO synthetic SHA fixture'));await fd.truncate(size);}finally{await fd.close();}
  const hash=createHash('sha256');for await(const chunk of createReadStream(largePath))hash.update(chunk);
  const digest=hash.digest('hex');
  // Actual Blob slice instrumentation proves bounded read size, not browser RSS.
  await page.evaluate(()=>{window.__shaSlices=[];window.__shaWholeReads=0;const slice=Blob.prototype.slice,read=Blob.prototype.arrayBuffer;Blob.prototype.slice=function(a,b,...args){if(this.size>128*1024*1024)window.__shaSlices.push([a,b]);return slice.call(this,a,b,...args);};Blob.prototype.arrayBuffer=function(){if(this.size>128*1024*1024){window.__shaWholeReads++;throw Error('full large file read forbidden');}return read.call(this);};});
  await nativeInput.setInputFiles(largePath);await nativeExpected.fill(digest);await page.locator('#native-sha-verify').click();
  await page.waitForFunction(()=>document.querySelector('#native-sha-result').textContent.startsWith('PASS:'),null,{timeout:120000});
  const before=await page.evaluate(()=>window.__shaSlices.length);
  assert.equal(before,1024);
  await zipField.setInputFiles(largePath);await loadLocator({...rec,archive_bytes:size,archive_digest:'sha256:'+digest});
  await page.waitForFunction(()=>document.querySelector('#artifact-locator-status').textContent.includes('復元情報読込:'));
  await locatorCheck.click();await page.waitForFunction(()=>document.querySelector('#verify-result').textContent.startsWith('PASS: 復元情報の容量・SHA一致'),null,{timeout:120000});
  const reads=await page.evaluate(()=>({slices:window.__shaSlices,whole:window.__shaWholeReads}));
  assert.equal(reads.slices.length,2048);assert.equal(reads.whole,0);
  for(let j=0;j<2;j++){let pos=0;for(const [a,b] of reads.slices.slice(j*1024,(j+1)*1024)){assert.equal(a,pos);assert.ok(b>a&&b-a<=1048576);pos=b;}assert.equal(pos,size);}
  // Preview remains limited and does not read the large input.
  await page.locator('#preview-zip').click();assert.match(await page.locator('#zip-status').innerText(),/128 MiB以内/);
  assert.equal(await page.evaluate(()=>window.__shaWholeReads),0);
  console.log('PASS: real '+size+'-byte synthetic file, native and locator SHA match Node crypto; 2048 slices <=1 MiB, zero whole-file reads; preview cap unchanged');
  // Delay the first slice, then cancel through the real UI before it resolves.
  // No partial digest may be reported as PASS; all controls must recover.
  await page.evaluate(()=>{const read=Blob.prototype.arrayBuffer;window.__shaGate=null;window.__shaHoldNext=true;Blob.prototype.arrayBuffer=async function(){if(window.__shaHoldNext&&this.size===1048576){window.__shaHoldNext=false;await new Promise(resolve=>{window.__shaGate=resolve;});}return read.call(this);};});
  const cancelCase=async(start,stop,out)=>{
   await start.click();
   await page.waitForFunction(()=>typeof window.__shaGate==='function');
   await stop.click();
   await page.evaluate(()=>{const release=window.__shaGate;window.__shaGate=null;release();});
   await page.waitForFunction(id=>document.getElementById(id).textContent==='照合中止・未検証',await out.getAttribute('id'));
   assert.equal(await stop.isDisabled(),true);assert.equal(await start.isDisabled(),false);
  };
  await cancelCase(locatorCheck,page.locator('#artifact-sha-cancel'),checkResult);
  assert.equal(await zipField.isDisabled(),false);assert.equal(await page.locator('#preview-zip').isDisabled(),false);
  await page.evaluate(()=>{window.__shaHoldNext=true;});
  await cancelCase(page.locator('#native-sha-verify'),page.locator('#native-sha-cancel'),nativeResult);
  assert.equal(await nativeInput.isDisabled(),false);assert.equal(await nativeExpected.isDisabled(),false);
  console.log('PASS: cancel during pending slice in both UI paths; no partial digest, controls recovered');
  await page.locator('#artifact-locator-clear').click();await zipField.setInputFiles([]);await nativeInput.setInputFiles([]);
 }finally{await rm(largeDir,{recursive:true,force:true});}
 await page.screenshot({path:'qa-output/mobile-diagnostic.png',fullPage:true});
 await page.waitForFunction(()=>!document.querySelector('#refresh').disabled&&!document.querySelector('#handoff-refresh').disabled);
 await page.evaluate(()=>refreshOverview(true));
 assert.match(await page.locator('#projects').innerText(),new RegExp(liveHead.slice(0,12)));
 assert.match(await page.locator('#handoff-status').innerText(),/自動PR取得 7\/7/);
 assert.match(await page.locator('#handoff-cards').innerText(),new RegExp(liveHead));
 assert.equal(await page.locator('#handoff-cards a[href$="/actions/runs/24"]').count(),7);
 assert.equal(await page.locator('#handoff-cards a[href$="/actions/runs/21"]').count(),0);
 bulkFail=true;
 await page.evaluate(()=>refreshOverview(true));
 assert.match(await page.locator('#status').innerText(),/前回表示を保持/);
 assert.equal(await page.locator('#handoff-cards .handoff-run-evidence a').count(),0);
 assert.match(await page.locator('#handoff-cards .handoff-run-evidence').first().innerText(),/一覧未取得/);
 assert.match(await page.locator('#projects').innerText(),new RegExp(liveHead.slice(0,12)));
 await page.waitForFunction(()=>document.querySelectorAll('#recent-review-artifacts [data-artifact-id]').length===4);
 const recentGrid=page.locator('#recent-category-grid');
 for(const label of ['世界・樹木','世界・森林','世界・聖域','世界・遺跡']){
  const button=recentGrid.locator('button').filter({hasText:label});
  assert.match(await button.innerText(),/1件/);
  await button.click();
  assert.equal(await page.locator('#recent-review-artifacts article').count(),1);
  assert.equal(await page.locator('#recent-review-artifacts article h3').innerText(),label);
  assert.equal(await button.getAttribute('aria-pressed'),'true');
 }
 await recentGrid.locator('button[data-category=""]').click();
 await page.locator('#recent-review-search').fill('v59');
 assert.equal(await page.locator('#recent-review-artifacts article').count(),1);
 assert.match(await page.locator('#recent-review-artifacts article').innerText(),/two-v59-ruin-2d-references/);
 await page.locator('#recent-review-search').fill('');
 assert.equal(await page.locator('#recent-review-artifacts article').count(),4);
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'recent category controls overflow');
 assert.deepEqual(errors,[]);
 console.log('PASS: mocked API, mobile width, SHA-256 match/mismatch, diagnostic GLB loader. Not actual asset QA.');
}finally{await browser?.close();server.kill();}
