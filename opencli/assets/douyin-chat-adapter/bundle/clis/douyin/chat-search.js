import { cli, Strategy } from '@jackwener/opencli/registry';
import { filterMessages, getDataDir, readJsonl } from './_shared/chat-storage.js';

cli({
  site: 'douyin',
  name: 'chat-search',
  access: 'read',
  description: '搜索已保存的抖音群聊消息',
  domain: '127.0.0.1',
  strategy: Strategy.LOCAL,
  browser: false,
  args: [
    { name: 'keyword', type: 'str', required: true, positional: true, help: '关键词' },
    { name: 'group', type: 'str', default: '', help: '群聊名称过滤' },
    { name: 'hours', type: 'int', default: 0, help: '只看最近 N 小时' },
    { name: 'limit', type: 'int', default: 100, help: '最多返回条数' },
  ],
  columns: ['chat_name', 'sender', 'timestamp', 'message_type', 'content'],
  func: async (kwargs) => filterMessages(readJsonl(`${getDataDir()}/messages.jsonl`), {
    keyword: kwargs.keyword,
    chat: kwargs.group,
    hours: kwargs.hours,
    limit: kwargs.limit,
  }),
});
