// Send a QQ group message
import { cli, Strategy } from '@jackwener/opencli/registry';
import { napcatCall } from './_napcat.js';

cli({
  site: 'qq',
  name: 'send-group',
  access: 'write',
  description: 'Send a QQ group message (text only)',
  domain: '127.0.0.1',
  strategy: Strategy.LOCAL,
  browser: false,
  args: [
    { name: 'group_id', type: 'int', required: true, positional: true, help: 'Target group_id' },
    { name: 'message', type: 'str', required: true, positional: true, help: 'Message text to send' },
  ],
  columns: ['message_id', 'group_id', 'sent'],
  func: async (args) => {
    const data = await napcatCall('send_group_msg', {
      group_id: Number(args.group_id),
      message: String(args.message),
    });
    return [{ message_id: data.message_id, group_id: Number(args.group_id), sent: true }];
  },
});
