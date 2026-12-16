import { cli, Strategy } from '@jackwener/opencli/registry';
import { runPython } from './_shared/python.js';
import { rangeArgs } from './_shared/range.js';

cli({
  site: 'douyin', name: 'user-works', access: 'read', strategy: Strategy.LOCAL, browser: false,
  description: '分页遍历指定用户作品并按范围生成固定清单',
  args: [
    { name: 'user', type: 'str', required: true, positional: true, help: '用户sec_uid或官方主页链接' },
    ...rangeArgs,
    { name: 'resume', type: 'str', help: '恢复上次作品清单回执' },
  ],
  columns: ['task_id', 'status', 'items', 'completeness', 'statistics', 'receipt'],
  func: async (kwargs) => runPython('user-works', kwargs),
});
