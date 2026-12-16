import { cli, Strategy } from '@jackwener/opencli/registry';
import { ArgumentError } from '@jackwener/opencli/errors';
import { runPython } from './_shared/python.js';
import { rangeArgs } from './_shared/range.js';

cli({
  site: 'douyin', name: 'download', access: 'read', strategy: Strategy.LOCAL, browser: false,
  description: '下载单条、清单或指定用户范围作品，验证文件并避免重复',
  args: [
    { name: 'target', type: 'str', positional: true, help: '作品ID或官方长短链接' },
    { name: 'input', type: 'str', help: '作品清单文件；- 表示标准输入' },
    { name: 'user', type: 'str', help: '指定用户sec_uid或主页链接' },
    { name: 'resume', type: 'str', help: '恢复下载任务回执' },
    { name: 'directory', type: 'str', help: '媒体输出目录' },
    { name: 'preview', type: 'bool', default: false, help: '只生成下载计划，不下载媒体' },
    { name: 'image-seconds', type: 'float', help: '静态图片停留秒数，默认3' },
    { name: 'music', type: 'bool', help: '图集成片默认使用配乐；false关闭，恢复时沿用原任务设置' },
    ...rangeArgs,
  ],
  columns: ['task_id', 'status', 'items', 'statistics', 'completeness', 'receipt'],
  func: async (kwargs) => {
    if (kwargs.input === '-') {
      if (process.stdin.isTTY) throw new ArgumentError('请通过标准输入传入作品清单');
      let input = '';
      for await (const chunk of process.stdin) {
        input += chunk;
        if (Buffer.byteLength(input) > 16 * 1024 * 1024) throw new ArgumentError('输入清单超过16MiB');
      }
      kwargs.stdin = input;
    }
    return runPython('download', kwargs);
  },
});
