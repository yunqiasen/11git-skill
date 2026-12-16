import { cli, Strategy } from '@jackwener/opencli/registry';
import { runPython } from './_shared/python.js';

cli({
  site: 'douyin', name: 'status', access: 'read', strategy: Strategy.LOCAL, browser: false,
  description: '检查完整抖音适配器、内核依赖和认证准备状态',
  args: [], columns: ['protocol_version', 'runtime', 'core', 'authentication', 'chat'],
  func: async (kwargs) => runPython('status', kwargs),
});
