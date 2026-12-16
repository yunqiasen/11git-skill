// QQ 群消息查询共用逻辑：历史、搜索、图片和监听命令都走这里。
import { ArgumentError } from '@jackwener/opencli/errors';
import { napcatCall, normalizeNonNegativeInt, normalizePositiveInt, normalizeMessage, parseTime } from './_napcat.js';

export async function fetchGroupRows(groupId, scanCount) {
  const data = await napcatCall('get_group_msg_history', {
    group_id: Number(groupId),
    count: Number(scanCount),
  });
  const messages = Array.isArray(data) ? data : (data?.messages || []);
  return messages.map((message) => normalizeMessage(message, groupId));
}

export function filterRows(rows, options = {}) {
  const fromMs = parseTime(options.from_time ?? options['from-time'], 'from-time');
  const toMs = parseTime(options.to_time ?? options['to-time'], 'to-time', { endOfDay: true });
  const keyword = String(options.keyword || '').trim().toLocaleLowerCase();
  const senderValue = options.sender_id ?? options['sender-id'];
  const senderId = senderValue === undefined || senderValue === ''
    ? ''
    : String(senderValue);

  return rows
    .filter((row) => {
      const timestampMs = Number(row.timestamp || 0) * 1000;
      if (fromMs !== null && timestampMs < fromMs) return false;
      if (toMs !== null && timestampMs > toMs) return false;
      if (senderId && String(row.sender_id) !== senderId) return false;
      if (keyword) {
        const haystack = `${row.text}\n${row.image_files}\n${row.images.map((image) => image.summary).join('\n')}`
          .toLocaleLowerCase();
        if (!haystack.includes(keyword)) return false;
      }
      return true;
    })
    .sort((left, right) => {
      const timeDiff = Number(right.timestamp || 0) - Number(left.timestamp || 0);
      if (timeDiff !== 0) return timeDiff;
      return Number(right.message_id || 0) - Number(left.message_id || 0);
    });
}

function fromMsAfterTo(options) {
  const fromMs = parseTime(options.from_time ?? options['from-time'], 'from-time');
  const toMs = parseTime(options.to_time ?? options['to-time'], 'to-time', { endOfDay: true });
  return fromMs !== null && toMs !== null && fromMs > toMs;
}

export async function queryGroupRows(groupId, options = {}) {
  const count = normalizeNonNegativeInt(options.count, 20, 'count', 10000);
  const scanValue = options.scan_count ?? options['scan-count'];
  const requestedScan = scanValue === undefined
    ? Math.min(Math.max(count * 10, 100), 1000)
    : normalizePositiveInt(scanValue, 100, 'scan-count', 5000);
  if (fromMsAfterTo(options)) throw new ArgumentError('from-time must be earlier than or equal to to-time');
  const scanCount = Math.max(requestedScan, count || 1);
  const rows = filterRows(await fetchGroupRows(groupId, scanCount), options);
  return count > 0 ? rows.slice(0, count) : rows;
}
