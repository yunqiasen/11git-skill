import { cli, Strategy } from '@jackwener/opencli/registry';
import { filterMessages, getDataDir, readJsonl, writeExport } from './_shared/chat-storage.js';

cli({
  site: 'douyin',
  name: 'chat-export',
  access: 'read',
  description: '导出已保存的抖音群聊消息',
  domain: '127.0.0.1',
  strategy: Strategy.LOCAL,
  browser: false,
  args: [
    { name: 'output', type: 'str', required: true, positional: true, help: '输出文件路径' },
    { name: 'group', type: 'str', default: '', help: '群聊名称过滤' },
    { name: 'keyword', type: 'str', default: '', help: '关键词过滤' },
    { name: 'hours', type: 'int', default: 0, help: '只导出最近 N 小时' },
    { name: 'file-format', type: 'str', default: 'md', choices: ['md', 'json', 'jsonl'], help: '文件格式：md、json 或 jsonl' },
  ],
  columns: ['output', 'count', 'format'],
  func: async (kwargs) => {
    const rows = filterMessages(readJsonl(`${getDataDir()}/messages.jsonl`), {
      chat: kwargs.group,
      keyword: kwargs.keyword,
      hours: kwargs.hours,
    });
    const output = writeExport(kwargs.output, rows, kwargs['file-format'], kwargs.group || '抖音群聊记录');
    return [{ output, count: rows.length, format: kwargs['file-format'] }];
  },
});
