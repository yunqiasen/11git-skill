import { cli, Strategy } from '@jackwener/opencli/registry';
import { runPython } from './_shared/python.js';

cli({
  site: 'douyin', name: 'user-info', access: 'read', strategy: Strategy.LOCAL, browser: false,
  description: '读取指定用户资料，不下载媒体',
  args: [{ name: 'user', type: 'str', required: true, positional: true, help: '用户 sec_uid 或官方主页链接' }],
  columns: ['sec_uid', 'nickname', 'signature', 'follower_count', 'following_count', 'aweme_count', 'url', 'source'],
  func: async (kwargs) => runPython('user-info', kwargs),
});
