// Check NapCat connectivity, login account, OneBot status, and the endpoint selected at runtime.
import { cli, Strategy } from '@jackwener/opencli/registry';
import { getActiveBase, napcatCall } from './_napcat.js';

cli({
  site: 'qq',
  name: 'status',
  access: 'read',
  description: 'Check NapCat connection, selected endpoint, online state, and version',
  domain: '127.0.0.1',
  strategy: Strategy.LOCAL,
  browser: false,
  args: [],
  columns: ['base', 'connected', 'online', 'good', 'user_id', 'nickname', 'app_name', 'app_version'],
  func: async () => {
    try {
      const [login, status] = await Promise.all([
        napcatCall('get_login_info'),
        napcatCall('get_status').catch(() => ({})),
      ]);
      const version = await napcatCall('get_version_info').catch(() => ({}));
      return [{
        base: getActiveBase(),
        connected: true,
        online: status.online ?? '',
        good: status.good ?? '',
        user_id: login.user_id,
        nickname: login.nickname,
        app_name: version.app_name || '',
        app_version: version.app_version || '',
      }];
    } catch (error) {
      return [{
        base: getActiveBase(),
        connected: false,
        online: false,
        good: false,
        user_id: '',
        nickname: '',
        app_name: '',
        app_version: `ERROR: ${error.message}`,
      }];
    }
  },
});
