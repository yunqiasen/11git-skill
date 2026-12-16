// List members of a QQ group
import { cli, Strategy } from '@jackwener/opencli/registry';
import { napcatCall, fmtTime } from './_napcat.js';

cli({
  site: 'qq',
  name: 'group-members',
  access: 'read',
  description: 'List members of a QQ group',
  domain: '127.0.0.1',
  strategy: Strategy.LOCAL,
  browser: false,
  args: [
    { name: 'group_id', type: 'int', required: true, positional: true, help: 'Target group_id' },
    { name: 'limit', type: 'int', required: false, default: 100, help: 'Max rows (default 100, 0 = no limit)' },
  ],
  columns: ['user_id', 'nickname', 'card', 'role', 'level', 'last_sent'],
  func: async (args) => {
    const data = await napcatCall('get_group_member_list', { group_id: Number(args.group_id) });
    let rows = (data || []).map((m) => ({
      user_id: m.user_id,
      nickname: m.nickname || '',
      card: m.card || '',
      role: m.role || 'member',
      level: m.level || 0,
      last_sent: fmtTime(m.last_sent_time),
    }));
    const lim = Number(args.limit ?? 100);
    if (lim > 0) rows = rows.slice(0, lim);
    return rows;
  },
});
