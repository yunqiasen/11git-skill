import { cli, Strategy } from '@jackwener/opencli/registry';
import { collectChatList, openChat } from './_shared/chat-dom.js';

cli({
  site: 'douyin',
  name: 'chat-list',
  access: 'read',
  description: '列出抖音聊天会话（包含群聊和私聊）',
  domain: 'www.douyin.com',
  strategy: Strategy.UI,
  browser: true,
  siteSession: 'persistent',
  defaultWindowMode: 'background',
  args: [
    { name: 'limit', type: 'int', default: 100, help: '最多返回的会话数' },
    { name: 'max-scrolls', type: 'int', default: 60, help: '会话列表最大滚动次数' },
  ],
  columns: ['chat_id', 'name', 'preview', 'time', 'unread'],
  func: async (page, kwargs) => {
    await openChat(page);
    return collectChatList(page, kwargs);
  },
});
