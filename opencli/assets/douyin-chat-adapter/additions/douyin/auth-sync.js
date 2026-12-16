import { cli, Strategy } from '@jackwener/opencli/registry';
import { runPython } from './_shared/python.js';

cli({
  site: 'douyin', name: 'auth-sync', access: 'write', strategy: Strategy.COOKIE,
  browser: true, domain: 'www.douyin.com', siteSession: 'persistent',
  description: '经用户授权，将当前抖音浏览器会话同步到适配器私有凭据文件',
  args: [], columns: ['authentication', 'cookie_count', 'credentials_file'],
  func: async (page) => {
    const cookies = await page.getCookies({ url: 'https://www.douyin.com/' });
    return runPython('auth-save', { cookies, profile: page.contextId || page.preferredContextId || '' });
  },
});
