import { cli, Strategy } from '@jackwener/opencli/registry';
import { runPython } from './_shared/python.js';

cli({
  site: 'douyin', name: 'config', access: 'write', strategy: Strategy.LOCAL, browser: false,
  description: '查看或更新抖音适配器的非敏感本地配置',
  args: [{ name: 'set', type: 'str', default: '', help: '要合并的非敏感配置 JSON 对象；省略时只查看' }],
  columns: ['protocol_version', 'config_file', 'config'],
  func: async (kwargs) => runPython('config', kwargs),
});
