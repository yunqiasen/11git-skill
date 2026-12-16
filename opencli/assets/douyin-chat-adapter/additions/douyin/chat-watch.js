import { cli, Strategy } from '@jackwener/opencli/registry';
import path from 'node:path';
import { chatReceipt } from './_shared/chat-receipt.js';
import { assertChatResult, collectChatHistory, openChat } from './_shared/chat-dom.js';
import { appendMessages, getDataDir, messageKey, readJsonl } from './_shared/chat-storage.js';

cli({
  site: 'douyin',
  name: 'chat-watch',
  access: 'read',
  description: '轮询监听抖音群聊新消息并增量写入本地 JSONL',
  domain: 'www.douyin.com',
  strategy: Strategy.UI,
  browser: true,
  siteSession: 'persistent',
  defaultWindowMode: 'background',
  args: [
    { name: 'group', type: 'str', required: true, positional: true, help: '群聊名称' },
    { name: 'with-meta', type: 'bool', default: false, help: '返回监听范围、停止原因和回执' },
    { name: 'duration', type: 'int', default: 300, help: '监听秒数' },
    { name: 'interval', type: 'int', default: 10, help: '轮询间隔秒数' },
    { name: 'settle-ms', type: 'int', default: 200, help: '每轮定位最新窗口后的等待毫秒数' },
    { name: 'find-scrolls', type: 'int', default: 80, help: '查找群聊时最多滚动会话列表次数' },
  ],
  columns: ['message_id', 'virtual_index', 'sender', 'timestamp', 'message_type', 'content', 'chat_name'],
  func: async (page, kwargs) => {
    const receipt = chatReceipt('chat-watch', kwargs.group);
    const fresh = [];
    let rounds = 0;
    try {
      await openChat(page);
      const duration = Math.max(1, Number(kwargs.duration) || 300);
      const interval = Math.max(1, Number(kwargs.interval) || 10);
      const end = Date.now() + duration * 1000;
      const store = path.join(getDataDir(), 'messages.jsonl');
      const known = new Set(readJsonl(store).map(messageKey));
      do {
        const result = await collectChatHistory(page, {
          group: kwargs.group, 'settle-ms': kwargs['settle-ms'],
          'find-scrolls': kwargs['find-scrolls'], 'latest-only': true,
        });
        assertChatResult(result, kwargs.group);
        const batch = [];
        for (const row of result.messages ?? []) {
          const key = messageKey(row);
          if (known.has(key)) continue;
          known.add(key);
          batch.push(row);
          fresh.push(row);
        }
        appendMessages(store, batch);
        rounds += 1;
        receipt.save({ items: fresh, statistics: { rounds, new_messages: fresh.length },
          completeness: { all_history: false, range_complete: false, stop_reason: 'watching' } });
        if (Date.now() >= end) break;
        await page.wait(Math.min(interval, Math.max(0, (end - Date.now()) / 1000)));
      } while (true);
      const report = receipt.save({ status: 'completed', items: fresh,
        completeness: { all_history: false, range_complete: true, stop_reason: 'duration_reached' } });
      return kwargs['with-meta'] ? [report] : fresh;
    } catch (error) {
      throw receipt.fail(error);
    }
  },
});
