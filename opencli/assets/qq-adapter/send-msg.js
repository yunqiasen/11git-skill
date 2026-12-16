// Send a QQ private message
import { cli, Strategy } from '@jackwener/opencli/registry';
import { napcatCall } from './_napcat.js';

cli({
  site: 'qq',
  name: 'send-msg',
  access: 'write',
  description: 'Send a QQ private message to a friend (text only)',
  domain: '127.0.0.1',
  strategy: Strategy.LOCAL,
  browser: false,
  args: [
    { name: 'user_id', type: 'int', required: true, positional: true, help: 'Target QQ user_id' },
    { name: 'message', type: 'str', required: true, positional: true, help: 'Message text to send' },
  ],
  columns: ['message_id', 'user_id', 'sent'],
  func: async (args) => {
    const data = await napcatCall('send_private_msg', {
      user_id: Number(args.user_id),
      message: String(args.message),
    });
    return [{ message_id: data.message_id, user_id: Number(args.user_id), sent: true }];
  },
});
