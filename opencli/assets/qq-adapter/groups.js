// List QQ groups
import { cli, Strategy } from '@jackwener/opencli/registry';
import { napcatCall } from './_napcat.js';

cli({
  site: 'qq',
  name: 'groups',
  access: 'read',
  description: 'List all QQ groups the logged-in account belongs to',
  domain: '127.0.0.1',
  strategy: Strategy.LOCAL,
  browser: false,
  args: [
    { name: 'keyword', type: 'str', required: false, help: 'Filter by group name substring' },
    { name: 'limit', type: 'int', required: false, default: 50, help: 'Max rows (default 50, 0 = no limit)' },
  ],
  columns: ['group_id', 'group_name', 'group_remark', 'member_count', 'max_member_count'],
  func: async (args) => {
    const data = await napcatCall('get_group_list');
    const kw = (args.keyword || '').toLowerCase();
    let rows = (data || []).map((g) => ({
      group_id: g.group_id,
      group_name: g.group_name || '',
      group_remark: g.group_remark || '',
      member_count: g.member_count || 0,
      max_member_count: g.max_member_count || 0,
    }));
    if (kw) rows = rows.filter((r) => `${r.group_name} ${r.group_remark}`.toLowerCase().includes(kw));
    const lim = Number(args.limit ?? 50);
    if (lim > 0) rows = rows.slice(0, lim);
    return rows;
  },
});
