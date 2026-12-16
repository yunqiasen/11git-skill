// Show current QQ login info
import { cli, Strategy } from '@jackwener/opencli/registry';
import { napcatCall } from './_napcat.js';

cli({
  site: 'qq',
  name: 'me',
  access: 'read',
  description: 'Show the currently logged-in QQ account (via NapCat /get_login_info)',
  domain: '127.0.0.1',
  strategy: Strategy.LOCAL,
  browser: false,
  args: [],
  columns: ['user_id', 'nickname'],
  func: async () => {
    const data = await napcatCall('get_login_info');
    return [{ user_id: data.user_id, nickname: data.nickname }];
  },
});
