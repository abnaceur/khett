import {test,expect} from '@playwright/test';
import {readFileSync} from 'node:fs';
// Explicit opt-in: uses the organization's connected account and its inference quota.
test('live Codex evidence assessment returns verifiable draft findings',async({page})=>{
 test.skip(process.env.KHETT_LIVE_CODEX!=='1','Requires account-holder device authentication.');
 test.setTimeout(1000000);
 await page.goto('/login');
 await page.locator('input[name="username"]').fill('abdeljalil@42abudhabi.ae');
 await page.locator('input[name="password"]').fill(readFileSync(new URL('../.secrets/admin_password',import.meta.url),'utf8').trim());
 await page.locator('button[type="submit"]').first().click();await page.waitForURL('**/workspace');
 const org=await page.getByLabel('Organization',{exact:true}).locator('option').filter({hasText:'Al Noor'}).getAttribute('value');
 expect(org).toBeTruthy();
 const connected=await page.evaluate(async id=>(await(await fetch(`/fe-api/khett/${id}/codex/`)).json()).connected,org);
 expect(connected,'Connect Codex for Al Noor Group · Demo before the live test.').toBe(true);
 const job=await page.evaluate(async id=>{
  const form=new FormData();form.set('domain','iam');form.set('title','Live Codex verification — synthetic access review');
  form.set('file',new Blob(['SYNTHETIC VERIFICATION DOCUMENT. Access Governance Office approved this access policy on 1 October 2026. All accounts require named owners and MFA. Joiners need manager approval. Leaver access must be revoked on termination. Quarterly privileged access reviews are required. This policy alone does not prove the reviews took place; the last review record has not been provided.']), 'codex-verification.txt');
  const uploaded=await fetch(`/fe-api/khett/${id}/evidence/`,{method:'POST',body:form});
  if(uploaded.status!==201)throw new Error('Verification evidence upload failed.');
  const queued=await fetch(`/fe-api/khett/${id}/jobs/`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({domain:'iam'})});
  if(queued.status!==202)throw new Error('Verification analysis could not be queued.');
  return await queued.json();
 },org);
 let result:any;
 await expect.poll(async()=>{
  result=await page.evaluate(async ({org,id})=>(await(await fetch(`/fe-api/khett/${org}/jobs/`)).json()).find((j:any)=>j.id===id),{org,id:job.id});
  return ['completed','failed'].includes(result?.status);
 },{timeout:900000,intervals:[3000,5000]}).toBe(true);
 expect(result.status,result.error||'Job did not complete.').toBe('completed');
 expect(result.mode).toBe('codex');
 const findings=await page.evaluate(async ({org,id})=>(await(await fetch(`/fe-api/khett/${org}/findings/`)).json()).filter((f:any)=>f.job===id),{org,id:job.id});
 expect(findings.length).toBe(3);
 expect(findings.every((f:any)=>f.status==='draft')).toBe(true);
 expect(findings.some((f:any)=>f.citations.length>0)).toBe(true);
 for(const finding of findings){
  for(const citation of finding.citations){
   const source=await page.evaluate(async ({org,id})=>(await fetch(`/fe-api/khett/${org}/evidence/${id}/download/`)).text(),{org,id:citation.evidence_id});
   expect(source.includes(citation.quote)).toBe(true);
  }
 }
});
