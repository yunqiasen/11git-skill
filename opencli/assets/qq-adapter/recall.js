// Recall a QQ message by message_id
import { cli, Strategy } from '@jackwener/opencli/registry';
import { napcatCall } from './_napcat.js';

cli({
  site: 'qq',
  name: 'recall',
  access: 'write',
  description: 'Recall a sent QQ message by message_id (works within QQ time window only)',
  domain: '127.0.0.1',
  strategy: Strategy.LOCAL,
  browser: false,
  args: [
    { name: 'message_id', type: 'int', required: true, positional: true, help: 'message_id from send-msg/send-group/history' },
  ],
  columns: ['message_id', 'recalled'],
  func: async (args) => {
    await napcatCall('delete_msg', { message_id: Number(args.message_id) });
    return [{ message_id: Number(args.message_id), recalled: true }];
  },
});
