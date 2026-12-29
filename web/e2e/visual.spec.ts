import {openWorkspace} from './workspace';
import {test,expect} from 'playwright/test';
import path from 'node:path';
test('demo remains readable at desktop and phone sizes with keyboard dialogs',async({page}, testInfo)=>{
 const screenshotPath = (filename: string) => process.env.SELFDIFF_UPDATE_DEMOS === '1'
   ? path.resolve('../docs/images', filename)
   : testInfo.outputPath(filename);
 await page.setViewportSize({width:1440,height:1000});
 await openWorkspace(page);await page.getByRole('button',{name:'体验示例',exact:true}).click();
 await expect(page.getByRole('heading',{name:'你正在形成怎样的自己'})).toBeVisible();
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth)).toBe(true);
 await page.screenshot({path:screenshotPath('demo.png'),fullPage:true});
 await page.setViewportSize({width:375,height:812});
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth)).toBe(true);
 await page.screenshot({path:screenshotPath('demo-mobile.png'),fullPage:true});
 await page.getByRole('button',{name:'有时，比较方案占用了动手的时间',exact:true}).click();
 await expect(page.getByRole('dialog')).toBeVisible();
 await page.keyboard.press('Escape');await expect(page.getByRole('dialog')).toHaveCount(0);
});
