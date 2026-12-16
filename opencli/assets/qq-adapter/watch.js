// 轮询 QQ 群历史接口，收集监听期间出现的新消息。
// 这是独立 CLI 监听，不会启动、关闭或切换 QQ 界面。
import { cli, Strategy } from '@jackwener/opencli/registry';
import { fetchGroupRows, filterRows } from './_messages.js';
import { normalizePositiveInt } from './_napcat.js';

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

cli({
  site: 'qq',
  name: 'watch',
  access: 'read',
  description: 'Poll a QQ group for new messages without touching the QQ window',
  example: 'opencli qq watch <group_id> --duration 60 --interval 2 -f json',
  domain: '127.0.0.1',
  strategy: Strategy.LOCAL,
  browser: false,
  args: [
    { name: 'group_id', type: 'int', required: true, positional: true, help: 'Target group_id' },
    { name: 'duration', type: 'int', required: false, default: 30, help: 'Watch seconds (1-3600)' },
    { name: 'interval', type: 'int', required: false, default: 2, help: 'Polling interval seconds (1-60)' },
    { name: 'count', type: 'int', required: false, default: 100, help: 'Max new messages to return' },
    { name: 'keyword', type: 'str', required: false, help: 'Only return matching text/image-summary messages' },
    { name: 'sender-id', type: 'int', required: false, help: 'Only return messages from this QQ user_id' },
  ],
  columns: ['time', 'message_id', 'sender_id', 'sender', 'text', 'image_count', 'image_urls'],
  func: async (args) => {
    const duration = normalizePositiveInt(args.duration, 30, 'duration', 3600);
    const interval = normalizePositiveInt(args.interval, 2, 'interval', 60);
    const limit = normalizePositiveInt(args.count, 100, 'count', 10000);
    const scanCount = Math.max(100, Math.min(limit, 500));
    const baseline = await fetchGroupRows(args.group_id, scanCount);
    const seen = new Set(baseline.map((row) => String(row.message_id)));
    const collected = [];
    const deadline = Date.now() + duration * 1000;

    while (Date.now() < deadline && collected.length < limit) {
      await sleep(Math.min(interval * 1000, Math.max(0, deadline - Date.now())));
      const current = await fetchGroupRows(args.group_id, scanCount);
      const fresh = current.filter((row) => {
        const key = String(row.message_id);
        if (seen.has(key)) return false;
        seen.add(key);
        return true;
      });
      collected.push(...filterRows(fresh, args));
    }

    return collected
      .sort((left, right) => Number(left.timestamp || 0) - Number(right.timestamp || 0))
      .slice(0, limit);
  },
});
