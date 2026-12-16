// Set the local remark shown for one QQ group.
import { cli, Strategy } from '@jackwener/opencli/registry';
import { ArgumentError } from '@jackwener/opencli/errors';
import { napcatCall } from './_napcat.js';

cli({
  site: 'qq',
  name: 'group-remark',
  access: 'write',
  description: 'Set the local remark for one QQ group',
  domain: '127.0.0.1',
  strategy: Strategy.LOCAL,
  browser: false,
  args: [
    { name: 'group_id', type: 'int', required: true, positional: true, help: 'Target group_id' },
    { name: 'remark', type: 'str', required: true, positional: true, help: 'New local group remark' },
    { name: 'confirm_remote', type: 'bool', required: false, default: false, help: 'Confirm this write request' },
  ],
  columns: ['group_id', 'group_remark', 'updated'],
  func: async (args) => {
    if (!args.confirm_remote) {
      throw new ArgumentError('This changes the QQ group remark; pass --confirm-remote');
    }
    const groupId = Number(args.group_id);
    const remark = String(args.remark ?? '').trim();
    if (!remark) throw new ArgumentError('remark must not be empty');
    if (remark.length > 80) throw new ArgumentError('remark must be 80 characters or fewer');

    await napcatCall('set_group_remark', {
      group_id: String(groupId),
      remark,
    });
    return [{
      group_id: groupId,
      group_remark: remark,
      updated: true,
    }];
  },
});
