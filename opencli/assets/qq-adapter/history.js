// 查询 QQ 群历史消息：支持数量、时间、关键词和发送者筛选。
import { cli, Strategy } from '@jackwener/opencli/registry';
import { queryGroupRows } from './_messages.js';

cli({
  site: 'qq',
  name: 'history',
  access: 'read',
  description: 'Fetch QQ group history with optional time/keyword/sender filters',
  example: 'opencli qq history <group_id> --count 100 --from-time 2026-07-19 -f json',
  domain: '127.0.0.1',
  strategy: Strategy.LOCAL,
  browser: false,
  args: [
    { name: 'group_id', type: 'int', required: true, positional: true, help: 'Target group_id' },
    { name: 'count', type: 'int', required: false, default: 20, help: 'Max messages to return; 0 = all scanned messages' },
    { name: 'from-time', type: 'str', required: false, help: 'Start time: YYYY-MM-DD, datetime, ISO, or Unix timestamp' },
    { name: 'to-time', type: 'str', required: false, help: 'End time: YYYY-MM-DD, datetime, ISO, or Unix timestamp' },
    { name: 'keyword', type: 'str', required: false, help: 'Case-insensitive text/image-summary filter' },
    { name: 'sender-id', type: 'int', required: false, help: 'Only messages from this QQ user_id' },
    { name: 'scan-count', type: 'int', required: false, default: 100, help: 'How many recent messages to scan before filtering' },
  ],
  columns: ['time', 'message_id', 'sender_id', 'sender', 'text', 'image_count', 'image_urls'],
  func: async (args) => queryGroupRows(args.group_id, args),
});
