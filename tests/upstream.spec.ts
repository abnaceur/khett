import {test,expect} from '@playwright/test';
import {readFileSync} from 'node:fs';
test('retained community GRC and MFA screens load under KHETT branding',async({page})=>{
 const errors:string[]=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto('/login');
 await page.locator('input[name="username"]').fill('abdeljalil@42abudhabi.ae');
 await page.locator('input[name="password"]').fill(readFileSync(new URL('../.secrets/admin_password',import.meta.url),'utf8').trim());
 await page.locator('button[type="submit"]').first().click();
 await page.waitForURL('**/workspace');
 for(const [path,words] of [['/my-profile/settings',/Multi.factor authentication|Authenticator app/i],['/libraries',/Libraries/i],['/risk-assessments',/Risk assessments/i],['/compliance-assessments',/Compliance assessments|Audits/i],['/applied-controls',/Applied controls|Controls/i]] as const){
  const response=await page.goto(path);expect(response?.status()).toBe(200);
  await expect(page.locator('body')).toContainText(words);
  await expect(page.locator('body')).not.toContainText('Internal Error');
 }
 expect(errors).toEqual([]);
});
