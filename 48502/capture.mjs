// Run through the tested checkout's playwright-core; do not reuse a browser profile.
import { createRequire } from 'node:module';
import { join } from 'node:path';
const [wt, url, out, side] = process.argv.slice(2);
if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(url)) throw Error('Expected the fixture frontend');
const {chromium} = createRequire(join(wt, 'apps/server/package.json'))('playwright-core');
const browser = await chromium.launch({executablePath:process.env.CHROME, headless:true});
try {
  console.log(`Chromium ${browser.version()}`);
  const context = await browser.newContext({viewport:{width:1280,height:850}, timezoneId:'UTC', locale:'en-US', colorScheme:'light'});
  await context.route('**/*', route => {
    const u = new URL(route.request().url());
    return ['http:', 'https:'].includes(u.protocol) && u.origin !== url ? route.abort() : route.continue();
  });
  const session = await context.request.post(`${url}/api/auth/browser-session`, {data:{credential:process.env.T3CODE_DEV_AUTH_TOKEN}});
  if (!session.ok()) throw Error(`Browser session ${session.status()}`);
  const page = await context.newPage();
  page.setDefaultTimeout(75000);
  for (const [name,path] of [['tasks','/settings/scheduled-tasks'],['workflows','/workflows']]) {
    await page.goto(url+path, {waitUntil:'domcontentloaded',timeout:75000});
    try {
      if (name === 'tasks') {
        await page.getByText('Next run', {exact:false}).first().waitFor();
        await page.getByText('Interrupted check', {exact:true}).last().waitFor();
      } else {
        const run = page.locator('button[data-workflow-run-row]').filter({hasText:'record-tick'});
        await run.or(page.getByText(/No workflow runs yet|No runs yet/i)).first().waitFor();
        if (await run.count()) {
          await run.first().click();
          await page.getByRole('heading', {name:/record-tick/i}).first().waitFor({timeout:8000}).catch(()=>{});
        }
      }
      await page.evaluate(()=>document.fonts.ready);
      console.log(name, (await page.locator('body').innerText()).split('\n').filter(s=>/check|never|success|failed|missed|interrupted|next|completed|no workflow runs|record-tick|Dec 5/i.test(s)).slice(-30).join(' | '));
      await page.screenshot({path:join(out,`${side}-${name}.png`),animations:'disabled'});
    } catch (e) {
      console.error('Page text:', (await page.locator('body').innerText()).slice(-1000)); throw e;
    }
  }
} finally { await browser.close(); }
