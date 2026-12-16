// 查询 QQ 群消息中的图片，返回可直接打开的在线 URL；可选下载到本地。
import { mkdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { cli, Strategy } from '@jackwener/opencli/registry';
import { queryGroupRows } from './_messages.js';
import { normalizeNonNegativeInt } from './_napcat.js';

function safeName(value) {
  return String(value || 'image').replace(/[^a-zA-Z0-9._-]+/g, '_').slice(0, 120) || 'image';
}

function extensionFor(image) {
  const source = String(image.file || image.url || '').split('?')[0];
  const match = source.match(/\.(jpg|jpeg|png|gif|webp|bmp|heic|avif)$/i);
  return match ? `.${match[1].toLowerCase()}` : '.bin';
}

async function downloadImage(image, dir, row, index) {
  if (!image.url) return { local_path: '', download_error: 'image URL unavailable' };
  const stamp = String(row.time || '').replace(/[^0-9]/g, '').slice(0, 14) || 'unknown-time';
  const base = safeName(image.file || 'image').replace(/\.[^.]+$/, '');
  const filename = `${stamp}_${row.message_id || 'message'}_${index + 1}_${base}${extensionFor(image)}`;
  const target = path.join(dir, filename);
  try {
    const response = await fetch(image.url);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    await writeFile(target, Buffer.from(await response.arrayBuffer()));
    return { local_path: target, download_error: '' };
  } catch (error) {
    return { local_path: '', download_error: error?.message || String(error) };
  }
}

cli({
  site: 'qq',
  name: 'images',
  access: 'read',
  description: 'List online QQ image URLs in a group and optionally download them',
  example: 'opencli qq images <group_id> --count 100 --download-dir ./qq-images -f json',
  domain: '127.0.0.1',
  strategy: Strategy.LOCAL,
  browser: false,
  args: [
    { name: 'group_id', type: 'int', required: true, positional: true, help: 'Target group_id' },
    { name: 'count', type: 'int', required: false, default: 20, help: 'Max images to return; 0 = all scanned images' },
    { name: 'from-time', type: 'str', required: false, help: 'Start time: YYYY-MM-DD, datetime, ISO, or Unix timestamp' },
    { name: 'to-time', type: 'str', required: false, help: 'End time: YYYY-MM-DD, datetime, ISO, or Unix timestamp' },
    { name: 'keyword', type: 'str', required: false, help: 'Filter matching message text/image summary' },
    { name: 'sender-id', type: 'int', required: false, help: 'Only images from this QQ user_id' },
    { name: 'scan-count', type: 'int', required: false, default: 500, help: 'How many recent messages to scan' },
    { name: 'download-dir', type: 'str', required: false, help: 'Optional local directory for downloading images' },
  ],
  columns: ['time', 'message_id', 'sender_id', 'sender', 'file', 'summary', 'url', 'local_path', 'download_error'],
  func: async (args) => {
    const imageLimit = normalizeNonNegativeInt(args.count, 20, 'count', 10000);
    const rows = await queryGroupRows(args.group_id, { ...args, count: 0 });
    const downloadValue = args.download_dir ?? args['download-dir'];
    const downloadDir = downloadValue ? path.resolve(String(downloadValue)) : '';
    if (downloadDir) await mkdir(downloadDir, { recursive: true });

    const output = [];
    for (const row of rows) {
      for (let index = 0; index < row.images.length; index += 1) {
        const image = row.images[index];
        const downloaded = downloadDir
          ? await downloadImage(image, downloadDir, row, index)
          : { local_path: '', download_error: '' };
        output.push({
          time: row.time,
          message_id: row.message_id,
          sender_id: row.sender_id,
          sender: row.sender,
          file: image.file,
          summary: image.summary,
          url: image.url,
          local_path: downloaded.local_path,
          download_error: downloaded.download_error,
        });
      }
    }
    return imageLimit > 0 ? output.slice(0, imageLimit) : output;
  },
});
