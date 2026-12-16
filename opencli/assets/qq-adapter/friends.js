// List QQ friends
import { cli, Strategy } from '@jackwener/opencli/registry';
import { napcatCall } from './_napcat.js';

cli({
  site: 'qq',
  name: 'friends',
  access: 'read',
  description: 'List all QQ friends of the logged-in account',
  domain: '127.0.0.1',
  strategy: Strategy.LOCAL,
  browser: false,
  args: [
    { name: 'keyword', type: 'str', required: false, help: 'Filter by nickname/remark substring (case-insensitive)' },
    { name: 'limit', type: 'int', required: false, default: 50, help: 'Max rows to return (default 50, 0 = no limit)' },
  ],
  columns: ['user_id', 'nickname', 'remark', 'sex', 'level'],
  func: async (args) => {
    const data = await napcatCall('get_friend_list');
    const kw = (args.keyword || '').toLowerCase();
    let rows = (data || []).map((f) => ({
      user_id: f.user_id,
      nickname: f.nickname || '',
      remark: f.remark || '',
      sex: f.sex || '',
      level: f.level || 0,
    }));
    if (kw) {
      rows = rows.filter(
        (r) => r.nickname.toLowerCase().includes(kw) || r.remark.toLowerCase().includes(kw)
      );
    }
    const lim = Number(args.limit ?? 50);
    if (lim > 0) rows = rows.slice(0, lim);
    return rows;
  },
});
