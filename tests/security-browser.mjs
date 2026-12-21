/** Real browser tenant/role checks and TOTP enrollment/sign-in with a disposable user.
 * Never touches the bootstrap administrator's MFA or any Codex account connection.
 */
import {chromium} from 'playwright-core';
import {createHmac,randomUUID} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {readFileSync,writeFileSync,unlinkSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';
import {baseURL,runtimeRoot,composeExecutable,composeArguments} from './environment.mjs';
process.chdir(fileURLToPath(new URL('..',import.meta.url)));
const nonce=randomUUID().replaceAll('-','');
const fixturePath=`${runtimeRoot}/db/security-${nonce}.json`;
const shell=source=>execFileSync(composeExecutable,[...composeArguments,'exec','-T','backend','python','manage.py','shell'],{input:source,encoding:'utf8',maxBuffer:4*1024*1024});
let browser;
function totp(secret,step=Math.floor(Date.now()/30000)){
 const alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';let bits=0,value=0;const bytes=[];
 for(const ch of secret.replace(/[=\s]/g,'').toUpperCase()){value=(value<<5)|alphabet.indexOf(ch);bits+=5;if(bits>=8){bytes.push((value>>>(bits-8))&255);bits-=8;}}
 const counter=Buffer.alloc(8);counter.writeBigUInt64BE(BigInt(step));const hash=createHmac('sha1',Buffer.from(bytes)).update(counter).digest();const offset=hash[19]&15;
 return String((hash.readUInt32BE(offset)&0x7fffffff)%1000000).padStart(6,'0');
}
async function fillOTP(page,code){const inputs=page.locator('.modal-example-form input');assert.equal(await inputs.count(),6);for(let i=0;i<6;i++)await inputs.nth(i).fill(code[i]);}
async function login(page,fixture){await page.goto(`${baseURL}/login`);await page.locator('input[name=username]').fill(fixture.email);await page.locator('input[name=password]').fill(fixture.password);await page.locator('button[type=submit]').first().click();}
try{
 const created=shell(`import json,os,secrets\nfrom pathlib import Path\nfrom iam.models import User\nfrom khett.models import Organization\nfrom khett.services import add_member\norg=Organization.objects.get(is_demo=True)\nother=Organization.objects.filter(is_demo=False).first()\npassword=secrets.token_urlsafe(32)\nuser=User.objects.create_user(email='verify-${nonce}@khett.test',password=password)\nadd_member(org,user,'viewer')\np=Path('/code/db/security-${nonce}.json')\nfd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)\nwith os.fdopen(fd,'w') as stream: json.dump({'email':user.email,'password':password,'user':str(user.id),'org':str(org.id),'other':str(other.id)},stream)\nprint('Disposable security fixture created.')\n`);
 writeFileSync('.runtime/security-fixture.log',created,{mode:0o600});
 const fixture=JSON.parse(readFileSync(fixturePath,'utf8'));
 browser=await chromium.launch({headless:true});let context=await browser.newContext({ignoreHTTPSErrors:true});let page=await context.newPage();
 await login(page,fixture);await page.waitForURL('**/workspace');await page.waitForLoadState('networkidle');
 assert.equal(await page.getByLabel('Organization',{exact:true}).locator('option').count(),1);
 assert.equal(await page.getByRole('button',{name:'Upload evidence',exact:false}).count(),0);
 const scoped=await page.evaluate(async ({org,other})=>({
  other:(await fetch(`/fe-api/khett/${other}/dashboard/`)).status,
  codex:(await fetch(`/fe-api/khett/${org}/codex/`)).status,
  job:(await fetch(`/fe-api/khett/${org}/jobs/`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({domain:'iam'})})).status
 }),fixture);
 assert.deepEqual(scoped,{other:404,codex:403,job:403});
 const csrf=await page.request.post(`${baseURL}/fe-api/khett/${fixture.org}/jobs`,{headers:{Origin:'https://untrusted.example'},data:{domain:'iam'}});assert.equal(csrf.status(),403);
 console.log('PASS: browser organization isolation, viewer restrictions and cross-origin write rejection.');
 await page.goto(`${baseURL}/my-profile/settings`);await page.getByRole('button',{name:'Enable MFA',exact:true}).click();
 const secret=(await page.locator('.modal-example-form p.font-mono').textContent()).trim();assert.ok(/^[A-Z2-7\s]+$/.test(secret),'Expected a base32 TOTP secret.');
 await fillOTP(page,totp(secret));await page.getByRole('button',{name:'Disable MFA',exact:true}).waitFor({timeout:15000});
 console.log('PASS: disposable user enrolled a TOTP authenticator through the UI.');
 await context.close();context=await browser.newContext({ignoreHTTPSErrors:true});page=await context.newPage();await login(page,fixture);
 await page.getByTestId('mfa-authenticate-confirm-button').waitFor();
 assert.equal((await context.cookies()).filter(c=>c.name==='token').length,0);
 // Enrollment and authentication must use different windows to avoid replay rejection.
 await new Promise(resolve=>setTimeout(resolve,31000-Date.now()%30000));
 await fillOTP(page,totp(secret));await page.waitForURL('**/workspace',{timeout:20000});
 assert.equal((await context.cookies()).filter(c=>c.name==='token').length,1);
 console.log('PASS: password-only login required MFA; valid TOTP completed authentication.');
 writeFileSync('.runtime/security-browser-result.json',JSON.stringify({tenantIsolation:true,viewerPermissions:true,csrf:true,totpEnrollment:true,totpLogin:true}),{mode:0o600});
}finally{
 if(browser)await browser.close();
 const cleaned=shell(`from iam.models import User\nfrom pathlib import Path\nUser.objects.filter(email='verify-${nonce}@khett.test').delete()\nPath('/code/db/security-${nonce}.json').unlink(missing_ok=True)\nprint('Disposable security identity and authenticator removed.')\n`);
 writeFileSync('.runtime/security-cleanup.log',cleaned,{mode:0o600});
}
