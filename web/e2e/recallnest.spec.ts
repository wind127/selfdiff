import {openWorkspace} from './workspace';
import {readFile} from 'node:fs/promises';
import {randomUUID} from 'node:crypto';
import {expect,test} from 'playwright/test';

test('review selected excerpts and download only the current revision',async({page})=>{
  await openWorkspace(page);
  await page.getByRole('button',{name:'导入我的会话',exact:true}).click();
  await page.getByRole('combobox',{name:'来源',exact:true}).selectOption('recallnest');
  await expect(page.getByText('从本机目录读取')).toHaveCount(0);
  const messages=['01','09'].map(month=>({
    conversation_id:randomUUID(),message_id:randomUUID(),version:4,role:'user',
    timestamp:'2026-'+month+'-05T00:00:00+00:00',text:'我在'+month+'月做了小版本。'
  }));
  await page.getByLabel('选择会话文件').setInputFiles({
    name:'selection.json',mimeType:'application/json',
    buffer:Buffer.from(JSON.stringify({format:'recallnest.selection.v1',messages}))
  });
  await page.getByRole('button',{name:'确认导入',exact:true}).click();
  await page.getByRole('button',{name:'模型设置',exact:true}).click();
  await page.getByLabel('接口地址').fill('http://127.0.0.1:8771/v1');
  await page.getByLabel('模型名称').fill('synthetic-test-only');
  await page.getByRole('button',{name:'保存并测试连接'}).click();
  await expect(page.getByText('连接成功。连接测试没有发送任何会话。')).toBeVisible();
  await page.getByRole('button',{name:'时间比较',exact:true}).click();
  const approval=page.getByRole('checkbox');
  await approval.check();
  await page.getByRole('combobox',{name:'分析来源',exact:true}).selectOption('recallnest');
  await expect(approval).not.toBeChecked();
  await approval.check();
  const request=page.waitForRequest(req=>req.url().endsWith('/api/comparisons'));
  await page.getByRole('button',{name:'比较两个时期',exact:true}).click();
  expect((await request).postDataJSON().scope.source_ids).toEqual(['recallnest']);
  await expect(page.getByText('分析完成',{exact:true})).toBeVisible({timeout:15000});
  await page.getByRole('button',{name:'个人档案',exact:true}).click();
  await page.getByRole('button',{name:'两个时期的选择需要结合情境',exact:true}).click();
  const dialog=page.getByRole('dialog');
  const downloadButton=dialog.getByRole('button',{name:'下载待复核 JSON'});
  await expect(downloadButton).toHaveCount(0);
  const text='这两次我都先验证了小场景。';
  await dialog.getByLabel('你的表述').fill(text);
  await dialog.getByRole('button',{name:'保存我的修订'}).click();
  await expect(downloadButton).toBeEnabled();
  const download=page.waitForEvent('download');
  await downloadButton.click();
  const raw=await readFile((await (await download).path())!,'utf8');
  expect(JSON.parse(raw)).toMatchObject({format:'selfdiff.memory-review.v1',text,revision:1,verdict:'confirmed'});
  expect(JSON.parse(raw).sources.map((item:{message_id:string})=>item.message_id)).toEqual(messages.map(item=>item.message_id));
  expect(raw).not.toContain('做了小版本');
  await dialog.getByLabel('你的表述').fill('还没保存');
  await expect(downloadButton).toBeDisabled();
});
