// 在指定 QQ 群里按关键词、时间和发送者搜索消息。
import { cli, Strategy } from '@jackwener/opencli/registry';
import { queryGroupRows } from './_messages.js';

cli({
  site: 'qq',
  name: 'search',
  access: 'read',
  description: 'Search QQ group messages by keyword, time range, or sender',
  example: 'opencli qq search <group_id> <keyword> --from-time 2026-07-19 -f json',
  domain: '127.0.0.1',
  strategy: Strategy.LOCAL,
  browser: false,
  args: [
    { name: 'group_id', type: 'int', required: true, positional: true, help: 'Target group_id' },
    { name: 'keyword', type: 'str', required: true, positional: true, help: 'Text or image-summary keyword' },
    { name: 'count', type: 'int', required: false, default: 50, help: 'Max messages to return' },
    { name: 'from-time', type: 'str', required: false, help: 'Start time: YYYY-MM-DD, datetime, ISO, or Unix timestamp' },
    { name: 'to-time', type: 'str', required: false, help: 'End time: YYYY-MM-DD, datetime, ISO, or Unix timestamp' },
    { name: 'sender-id', type: 'int', required: false, help: 'Only messages from this QQ user_id' },
    { name: 'scan-count', type: 'int', required: false, default: 500, help: 'How many recent messages to scan before filtering' },
  ],
  columns: ['time', 'message_id', 'sender_id', 'sender', 'text', 'image_count', 'image_urls'],
  func: async (args) => queryGroupRows(args.group_id, args),
});
