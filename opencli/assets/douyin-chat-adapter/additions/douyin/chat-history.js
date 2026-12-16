import { cli, Strategy } from '@jackwener/opencli/registry';
import { CliError } from '@jackwener/opencli/errors';
import path from 'node:path';
import { chatReceipt } from './_shared/chat-receipt.js';
import { assertChatResult, collectChatHistory, openChat } from './_shared/chat-dom.js';
import { appendMessages, getDataDir, writeExport } from './_shared/chat-storage.js';

cli({
  site: 'douyin',
  name: 'chat-history',
  access: 'read',
  description: '滚动采集抖音群聊历史消息并增量保存到本地 JSONL',
  domain: 'www.douyin.com',
  strategy: Strategy.UI,
  browser: true,
  siteSession: 'persistent',
  defaultWindowMode: 'background',
  args: [
    { name: 'group', type: 'str', required: true, positional: true, help: '群聊名称，优先精确匹配' },
    { name: 'with-meta', type: 'bool', default: false, help: '返回采集范围、停止原因和回执' },
    { name: 'step', type: 'int', default: 500, help: '虚拟列表滚动步长（像素）' },
    { name: 'settle-ms', type: 'int', default: 250, help: '每次滚动后等待毫秒数' },
    { name: 'max-steps', type: 'int', default: 400, help: '最大滚动次数' },
    { name: 'find-scrolls', type: 'int', default: 80, help: '查找群聊时最多滚动会话列表次数' },
    { name: 'latest-only', type: 'boolean', default: false, help: '只读取最新消息窗口，不回溯历史' },
    { name: 'output', type: 'str', default: '', help: '可选导出文件路径' },
    { name: 'file-format', type: 'str', default: 'jsonl', choices: ['jsonl', 'json', 'md'], help: '导出格式：jsonl、json 或 md' },
  ],
  columns: ['message_id', 'virtual_index', 'sender', 'timestamp', 'message_type', 'content', 'chat_name'],
  func: async (page, kwargs) => {
    const receipt = chatReceipt('chat-history', kwargs.group);
    try {
      await openChat(page);
      const result = await collectChatHistory(page, { ...kwargs, group: kwargs.group });
      const messages = result.messages ?? [];
      const saved = appendMessages(path.join(getDataDir(), 'messages.jsonl'), messages);
      receipt.save({ items: messages, statistics: { received: messages.length, appended: saved } });
      assertChatResult(result, kwargs.group);
      if (kwargs.output) writeExport(kwargs.output, messages, kwargs['file-format'], `${kwargs.group} 聊天记录`);
      const complete = result.diagnostics?.stop_reason !== 'step_budget';
      const report = receipt.save({ status: complete ? 'completed' : 'partial', items: messages,
        statistics: { received: messages.length, appended: saved },
        completeness: { all_history: false, range_complete: complete,
          stop_reason: result.diagnostics?.stop_reason || 'visible_range', ...result.diagnostics } });
      if (!complete) throw new CliError('CHAT_BUDGET', '群聊历史达到滚动预算，保留已取得的消息');
      return kwargs['with-meta'] ? [report] : messages;
    } catch (error) {
      if (Array.isArray(error.partialMessages)) {
        appendMessages(path.join(getDataDir(), 'messages.jsonl'), error.partialMessages);
        receipt.save({ items: error.partialMessages });
      }
      throw receipt.fail(error);
    }
  },
});
