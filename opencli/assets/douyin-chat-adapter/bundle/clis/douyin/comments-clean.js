import { cli, Strategy } from '@jackwener/opencli/registry';
import { runPython } from './_shared/python.js';

cli({
  site: 'douyin', name: 'comments-clean', access: 'read', strategy: Strategy.LOCAL, browser: false,
  description: '本地重新清洗原始评论，保留原文与过滤原因，不请求平台',
  args: [
    { name: 'input', type: 'str', required: true, positional: true, help: '原始评论JSON或JSONL文件' },
    { name: 'clean', type: 'str', choices: ['useful', 'basic', 'off'], help: '清洗规则，默认读取配置useful' },
  ],
  columns: ['task_id', 'status', 'items', 'statistics', 'rules', 'artifacts', 'receipt'],
  func: async (kwargs) => runPython('comments-clean', kwargs),
});
