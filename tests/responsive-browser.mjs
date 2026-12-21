/** Real Docker UI checks. Uses a disposable demo administrator; never accesses
 * the real administrator password or changes an organization's Codex connection.
 * Run: node tests/responsive-browser.mjs (Chromium by default).
 * KHETT_BROWSER=firefox|webkit selects another installed Playwright engine.
 */
import { chromium, firefox, webkit, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";
import {baseURL,runtimeRoot,composeExecutable,composeArguments} from './environment.mjs';
process.chdir(fileURLToPath(new URL("..", import.meta.url)));
const engine = process.env.KHETT_BROWSER || "chromium";
const nonce = randomUUID().replaceAll("-", "");
const fixturePath = `${runtimeRoot}/db/responsive-${nonce}.json`;
const shell = (source) =>
  execFileSync(
    composeExecutable,
    [...composeArguments, "exec", "-T", "backend", "python", "manage.py", "shell"],
    { input: source, encoding: "utf8", maxBuffer: 4 * 1024 * 1024 },
  );
const results = { engine, passed: false, layouts: [], accessibility: [], workflows: [] };
const failures = [];
const titles = [
  "Overview",
  "Controls",
  "Evidence library",
  "Audit findings",
  "Corrective actions",
  "Reports",
  "Activity log",
  "Organization settings",
];
let browser;
mkdirSync(".runtime/ui", { recursive: true });
async function navigate(page, index) {
  if (page.viewportSize().width < 1024)
    await page.locator(".mobile-toggle").click();
  await page.locator("aside nav button").nth(index).click();
  await expect(page.locator("#page-title")).toBeVisible();
  await expect(page.locator(".loading-state")).toHaveCount(0);
  // End of dashboard/list request before checking the rendered table.
  await page.waitForLoadState("networkidle");
  await page.waitForFunction(()=>document.body.dataset.hydrated==='true');
}
async function layout(page, label) {
  const measures = await page.evaluate(() => ({
    width: innerWidth,
    document: document.documentElement.scrollWidth,
    body: document.body.scrollWidth,
    panels: [
      ...document.querySelectorAll(
        ".stats article,.domain-card,.report-card,.panel,.modal",
      ),
    ].map((el) => {
      const r = el.getBoundingClientRect();
      return { left: r.left, right: r.right };
    }),
  }));
  assert.ok(
    measures.document <= measures.width + 1 &&
      measures.body <= measures.width + 1,
    `${label}: horizontal page overflow (${measures.document}/${measures.width})`,
  );
  assert.ok(
    measures.panels.every((p) => p.left >= -1 && p.right <= measures.width + 1),
    `${label}: a card extends outside the viewport`,
  );
  results.layouts.push(label);
}
async function axe(page, label) {
  const result = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
    .analyze();
  const issues = result.violations.map((v) => ({
    id: v.id,
    impact: v.impact,
    targets: v.nodes.map((n) => n.target),
  }));
  results.accessibility.push({ label, issues });
  // Collect all failures so one scan does not hide the rest of the layout matrix.
  if (issues.length)
    failures.push(`${label}: ${issues.map((v) => v.id).join(", ")}`);
}
try {
  shell(
    `import json,os,secrets\nfrom pathlib import Path\nfrom iam.models import User\nfrom khett.models import Organization\nfrom khett.services import add_member\norg=Organization.objects.get(is_demo=True)\npassword=secrets.token_urlsafe(32)\nuser=User.objects.create_user(email='responsive-${nonce}@khett.test',password=password)\nadd_member(org,user,'admin')\nfd=os.open('/code/db/responsive-${nonce}.json',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)\nwith os.fdopen(fd,'w') as f: json.dump({'email':user.email,'password':password,'org':str(org.id)},f)\n`,
  );
  const fixture = JSON.parse(readFileSync(fixturePath, "utf8"));
  browser = await { chromium, firefox, webkit }[engine].launch({
    headless: true,
  });
  const context = await browser.newContext({
    ignoreHTTPSErrors: true,
    viewport: { width: 1440, height: 1000 },
    colorScheme: "light",
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(`${baseURL}/login`);
  await page.waitForLoadState("networkidle");
  await page.waitForFunction(()=>document.body.dataset.hydrated==='true');
  for (const size of [
    { width: 1440, height: 1000 },
    { width: 768, height: 1024 },
    { width: 320, height: 568 },
    { width: 844, height: 390 },
  ]) {
    await page.setViewportSize(size);
    await layout(page, `login ${size.width}x${size.height}`);
    await expect(page.locator("input[name=username]")).toBeVisible();
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await axe(page, "login phone");
  await page.screenshot({
    path: `.runtime/ui/${engine}-login-mobile.png`,
    fullPage: true,
  });
  await page.locator("input[name=username]").fill(fixture.email);
  await page.locator("input[name=password]").fill(fixture.password);
  await page.locator("button[type=submit]").first().click();
  await page.waitForURL("**/workspace");
  await page.waitForLoadState("networkidle");
  await page.waitForFunction(()=>document.body.dataset.hydrated==='true');
  await expect(page.locator(".domain-card")).toHaveCount(8);
  results.workflows.push("Real password login");
  const sizes =
    engine === "chromium" && !process.env.KHETT_UI_QUICK
      ? [
          { width: 320, height: 568 },
          { width: 360, height: 800 },
          { width: 390, height: 844 },
          { width: 480, height: 800 },
          { width: 768, height: 1024 },
          { width: 844, height: 390 },
          { width: 1024, height: 768 },
          { width: 1280, height: 800 },
          { width: 1440, height: 1000 },
          { width: 1920, height: 1080 },
        ]
      : [
          { width: 390, height: 844 },
          { width: 768, height: 1024 },
          { width: 1440, height: 1000 },
        ];
  for (const size of sizes) {
    await page.setViewportSize(size);
    for (let i = 0; i < 8; i++) {
      await navigate(page, i);
      await layout(page, `${titles[i]} en ${size.width}x${size.height}`);
      if (i === 0) await expect(page.locator(".domain-card")).toHaveCount(8);
      if (i === 5) await expect(page.locator(".report-card")).toHaveCount(12);
    }
    console.log(
      `PASS ${engine}: all eight views at ${size.width}x${size.height}`,
    );
  }
  for (const lang of ["ar", "fr"]) {
    await page.getByLabel("Language", { exact: true }).selectOption(lang);
    for (const width of [320, 768, 1440]) {
      await page.setViewportSize({ width, height: 900 });
      for (const index of [0, 1, 5, 7]) {
        await navigate(page, index);
        await layout(page, `${titles[index]} ${lang} ${width}`);
      }
    }
    await expect(page.locator(".khett")).toHaveAttribute(
      "dir",
      lang === "ar" ? "rtl" : "ltr",
    );
  }
  await page.getByLabel("Language", { exact: true }).selectOption("ar");
  await page.setViewportSize({ width: 390, height: 844 });
  await navigate(page, 5);
  await page.screenshot({
    path: `.runtime/ui/${engine}-arabic-mobile.png`,
    fullPage: true,
  });
  await axe(page, "Arabic reports phone");
  await page.getByLabel("Language", { exact: true }).selectOption("en");
  await navigate(page, 0);
  // Closed mobile navigation is inert, open navigation traps focus and locks scroll.
  await expect(page.locator("aside")).toHaveAttribute("inert", "");
  await page.locator(".mobile-toggle").click();
  await expect(page.locator(".drawer-close")).toBeFocused();
  await page.keyboard.press("Shift+Tab");
  assert.ok(
    await page.evaluate(() => !!document.activeElement.closest("aside")),
  );
  await page.keyboard.press("Escape");
  await expect(page.locator(".mobile-toggle")).toBeFocused().catch(() => failures.push("Drawer focus was not restored"));
  assert.equal(await page.evaluate(() => document.body.style.overflow), "");
  await page.locator(".mobile-toggle").click();
  await page.locator(".nav-backdrop").click({ position: { x: 380, y: 200 } });
  await expect(page.locator(".nav-backdrop")).toHaveCount(0);
  results.workflows.push(
    "Drawer focus trap, Escape, outside click, focus restoration",
  );
  // Modal remains usable at 320px and in phone landscape, including keyboard scrolling.
  await page.setViewportSize({ width: 320, height: 568 });
  const uploadButton = page
    .getByRole("button", { name: "Upload evidence", exact: false })
    .first();
  await uploadButton.click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await layout(page, "upload modal 320");
  await axe(page, "upload dialog phone");
  await page.keyboard.press("Escape");
  await expect(uploadButton).toBeFocused().catch(() => failures.push("Dialog focus was not restored"));
  await uploadButton.click();
  await page.setViewportSize({ width: 844, height: 390 });
  await layout(page, "upload modal landscape");
  const title = `Responsive verification ${nonce}`;
  await page.getByLabel("Title", { exact: true }).fill(title);
  await page.locator(".modal select").selectOption("iam");
  // Force a network error to verify the dialog surfaces the failure accessibly.
  await page.route("**/fe-api/khett/**/evidence**", (route) =>
    route.request().method() === "POST"
      ? route.fulfill({
          status: 503,
          contentType: "application/json",
          body: JSON.stringify({
            detail: "Temporary test upload failure. Please retry.",
          }),
        })
      : route.continue(),
  );
  await page
    .locator("input[type=file]")
    .setInputFiles({
      name: "responsive-check.txt",
      mimeType: "text/plain",
      buffer: Buffer.from(
        "Synthetic UI verification. Quarterly access review is assigned to the IT owner.",
      ),
    });
  await page.locator(".modal .primary").click();
  await expect(page.locator(".modal [role=alert]")).toContainText(
    "Temporary test upload failure",
  );
  await page.unroute("**/fe-api/khett/**/evidence**");
  await page.locator(".modal .primary").click();
  await expect(page.locator(".modal")).toHaveCount(0);
  await expect(page.getByRole("status")).toContainText("Evidence uploaded.");
  await page.setViewportSize({ width: 390, height: 844 });
  await navigate(page, 2);
  await page.getByRole("searchbox").fill(title);
  await expect(page.locator("tbody tr")).toHaveCount(1);
  await layout(page, "uploaded evidence phone card");
  const downloadPromise = page.waitForEvent("download");
  await page
    .locator("tbody")
    .getByRole("link", { name: /Download/ })
    .click();
  assert.equal(
    (await downloadPromise).suggestedFilename(),
    "responsive-check.txt",
  );
  await page.getByRole("searchbox").fill("no-match-" + nonce);
  await expect(
    page.getByRole("heading", { name: "No matching records." }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Clear filters" }).click();
  await expect(page.getByRole("searchbox")).toHaveValue("");
  results.workflows.push(
    "Mobile upload, retry after server failure, source download, search, clear filters",
  );
  await navigate(page, 4);
  await page.getByRole("button", { name: /Add corrective action/ }).click();
  await page.getByLabel("Action title", { exact: true }).fill(title);
  await page.getByLabel("Owner", { exact: true }).fill("UI verification owner");
  await page.getByLabel("Due date", { exact: true }).fill("2026-12-15");
  await page.locator(".modal .primary").click();
  await expect(page.locator(".modal")).toHaveCount(0);
  await page.getByRole("searchbox").fill(title);
  await expect(page.locator("tbody tr")).toHaveCount(1);
  await page.locator("tbody").getByRole("button", { name: /Edit/ }).click();
  await page.locator(".modal select").selectOption("in_progress");
  await page.locator(".modal .primary").click();
  await expect(page.locator("tbody .pill")).toHaveText("In progress");
  results.workflows.push("Create and edit a corrective action on a phone");
  await navigate(page, 5);
  const reportDownload = page.waitForEvent("download");
  await page
    .locator(".report-card")
    .first()
    .getByRole("link", { name: /^PDF/ })
    .click();
  assert.match((await reportDownload).suggestedFilename(), /\.pdf$/);
  results.workflows.push("PDF report download");
  for (const index of [0, 1, 3, 5, 7]) {
    await navigate(page, index);
    await axe(page, `${titles[index]} phone light`);
  }
  await navigate(page, 0);
  await page.screenshot({
    path: `.runtime/ui/${engine}-overview-mobile.png`,
    fullPage: true,
  });
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.screenshot({
    path: `.runtime/ui/${engine}-overview-desktop.png`,
    fullPage: true,
  });
  await axe(page, "Overview desktop light");
  await page.getByRole("button", { name: "Dark mode", exact: true }).click();
  await axe(page, "Overview desktop dark");
  await page.screenshot({
    path: `.runtime/ui/${engine}-overview-dark.png`,
    fullPage: true,
  });
  await page.reload();
  await page.waitForLoadState("networkidle");
  await page.waitForFunction(()=>document.body.dataset.hydrated==='true');
  await expect(page.locator(".khett")).toHaveClass(/night/);
  await page.goto(`${baseURL}/libraries`);
  await page.waitForLoadState('networkidle');
      await page.waitForFunction(()=>document.body.dataset.hydrated==='true');
  await expect(page.locator('html')).toHaveClass(/dark/);
  await page.goto(`${baseURL}/workspace`);
  await page.waitForLoadState('networkidle');
      await page.waitForFunction(()=>document.body.dataset.hydrated==='true');
  await expect(page.locator('.khett')).toHaveClass(/night/);
  results.workflows.push("Theme persistence across reload and GRC navigation");
  await page.getByRole("button", { name: "Light mode", exact: true }).click();
  await page.setViewportSize({ width: 320, height: 568 });
  await navigate(page, 1);
  await page.screenshot({
    path: `.runtime/ui/${engine}-controls-small-phone.png`,
    fullPage: true,
  });
  // Long unbroken external values must wrap rather than widen the screen.
  await page
    .locator("tbody td strong")
    .first()
    .evaluate(
      (el) => (el.textContent = "LongUnbrokenExternalRecord".repeat(12)),
    );
  await layout(page, "long control title 320");
  // Sidebar footer remains reachable on short laptop screens.
  await page.setViewportSize({ width: 1280, height: 600 });
  await page.locator(".bottom-links").scrollIntoViewIfNeeded();
  await expect(
    page.getByRole("link", { name: "Sign out", exact: true }),
  ).toBeInViewport();
  for (const width of [320, 390, 768, 1440]) {
    await page.setViewportSize({width,height:900});
    for (const route of ['/libraries','/risk-assessments','/compliance-assessments','/applied-controls','/my-profile/settings']) {
      const dataPath=route==='/libraries'?'/stored-libraries':route;
      const tableLoaded=route==='/my-profile/settings'?null:page.waitForResponse(response=>{
        const url=new URL(response.url());
        return url.pathname===dataPath&&url.searchParams.has('offset')&&response.request().method()==='GET';
      },{timeout:60000});
      const [,tableResponse]=await Promise.all([page.goto(baseURL+route),tableLoaded]);
      if(tableResponse)assert.equal(tableResponse.status(),200,`GRC data must finish loading: ${route}`);
      await page.waitForLoadState('networkidle');
      await page.waitForFunction(()=>document.body.dataset.hydrated==='true');
      await expect(page.getByTestId('row-skeleton')).toHaveCount(0);
      await layout(page, `GRC ${route} ${width}`);
      if(width<1024){
        const main=await page.locator('#core-main').boundingBox();
        assert.ok(main.width>=width-32&&main.x>=0,'GRC content must use the mobile viewport');
        await page.locator('.core-menu').click();
        await expect(page.locator('.core-close')).toBeFocused();
        await page.keyboard.press('Escape');
        await expect(page.locator('.core-menu')).toBeFocused();
        if(route==='/libraries'){
          const scroll=page.locator('.khett-data-scroll').first();
          await expect(scroll).toBeVisible();
          const dimensions=await scroll.evaluate(el=>({width:el.clientWidth,content:el.scrollWidth}));
          assert.ok(dimensions.content>dimensions.width,'Wide GRC tables must scroll instead of squeezing columns');
          const firstHeader=await scroll.locator('th').first().boundingBox();
          assert.ok(firstHeader.height<100,'GRC column headers must remain readable');
          const search=await page.getByTestId('search-input').first().boundingBox();
          assert.ok(search.width>200,'GRC search must use a readable row');
          await scroll.evaluate(el=>el.scrollLeft=el.scrollWidth);
          assert.ok(await scroll.evaluate(el=>el.scrollLeft>0),'GRC table must be horizontally scrollable');
          await scroll.evaluate(el=>el.scrollLeft=0);
        }
        if(width===390&&route==='/libraries')await page.screenshot({path:`.runtime/ui/${engine}-frameworks-mobile.png`});
      }
    }
  }
  results.workflows.push('Core GRC and account routes on phone and desktop');
  if(engine!=='firefox'){
    const mobileContext=await browser.newContext({ignoreHTTPSErrors:true,storageState:await context.storageState(),viewport:{width:390,height:844},isMobile:true,hasTouch:true,reducedMotion:'reduce'});
    const touchPage=await mobileContext.newPage();
    await touchPage.goto(`${baseURL}/workspace`);await touchPage.waitForLoadState('networkidle');
    await touchPage.locator('.mobile-toggle').tap();
    await touchPage.locator('aside nav button').nth(5).tap();
    await expect(touchPage.locator('.report-card')).toHaveCount(12);
    await layout(touchPage,'touch mobile reports');
    await mobileContext.close();
    results.workflows.push('Touch navigation in an emulated mobile browser');
  }
  assert.deepEqual(errors, [], "Browser JavaScript errors");
  assert.deepEqual(failures, [], "Accessibility violations");
  results.passed = true;
  console.log(
    `PASS ${engine}: ${results.layouts.length} layout checks, ${results.accessibility.length} accessibility scans, ${results.workflows.length} workflows.`,
  );
} finally {
  writeFileSync(
    `.runtime/ui/${engine}-results.json`,
    JSON.stringify(results, null, 2),
  );
  if (browser) await browser.close();
  shell(
    `from iam.models import User\nfrom khett.models import Evidence,Action\nfrom django.conf import settings\nfrom pathlib import Path\nfor item in Evidence.objects.filter(title='Responsive verification ${nonce}'):\n    (Path(settings.KHETT_STORAGE) / str(item.organization_id) / str(item.id)).unlink(missing_ok=True)\n    item.delete()\nAction.objects.filter(title='Responsive verification ${nonce}').delete()\nUser.objects.filter(email='responsive-${nonce}@khett.test').delete()\nPath('/code/db/responsive-${nonce}.json').unlink(missing_ok=True)\n`,
  );
}
