import * as fs from 'node:fs';
import * as os from 'node:os';
import * as path from 'node:path';
import { createHash } from 'node:crypto';
import { ArgumentError } from '@jackwener/opencli/errors';

const DEFAULT_ROOT = path.join(os.homedir(), '.opencli', 'data', 'douyin-chat');

export function getDataDir() {
  const configured = process.env.DOUYIN_CHAT_DATA_DIR?.trim();
  const dir = configured ? path.resolve(configured) : DEFAULT_ROOT;
  fs.mkdirSync(dir, { recursive: true });
  return dir;
}

export function resolveOutputPath(value, fallbackName) {
  if (value && String(value).trim()) return path.resolve(String(value));
  return path.join(getDataDir(), fallbackName);
}

export function messageKey(message) {
  const chat = String(message.chat_name ?? '');
  const explicit = message.message_id ?? message.msg_id ?? message.id;
  if (explicit !== undefined && explicit !== null && String(explicit).trim()) {
    return `${chat}\u0000id:${String(explicit).trim()}`;
  }
  const virtualIndex = message.virtual_index ?? message.position_index;
  if (virtualIndex !== undefined && virtualIndex !== null && String(virtualIndex).trim()) {
    return `${chat}\u0000index:${String(virtualIndex).trim()}\u0000${String(message.content ?? message.text ?? '').trim()}`;
  }
  const basis = [
    chat,
    message.timestamp ?? '',
    message.sender ?? message.sender_name ?? '',
    message.content ?? message.text ?? '',
  ].join('\u0000');
  return createHash('sha1').update(basis).digest('hex');
}

function legacyFingerprint(message) {
  const basis = [
    message.chat_name ?? '',
    message.timestamp ?? message.time ?? '',
    message.sender ?? message.sender_name ?? '',
    message.message_type ?? message.type ?? '',
    message.content ?? message.text ?? '',
  ].map(value => String(value).trim()).join('\u0000');
  return createHash('sha1').update(basis).digest('hex');
}

export function normalizeMessage(message, chatName = '') {
  const content = String(message.content ?? message.text ?? '').replace(/\r\n/g, '\n').trim();
  return {
    chat_name: String(message.chat_name ?? chatName ?? '').trim(),
    message_id: message.message_id ?? message.msg_id ?? message.id ?? '',
    virtual_index: message.virtual_index ?? message.position_index ?? '',
    sender: String(message.sender ?? message.sender_name ?? '').trim(),
    timestamp: String(message.timestamp ?? message.time ?? '').trim(),
    message_type: String(message.message_type ?? message.type ?? '').trim(),
    content,
    collected_at: message.collected_at ?? new Date().toISOString(),
    source: 'douyin-chat',
  };
}

export function readJsonl(filePath) {
  if (!fs.existsSync(filePath)) return [];
  const rows = [];
  for (const line of fs.readFileSync(filePath, 'utf8').split(/\r?\n/)) {
    if (!line.trim()) continue;
    try {
      const row = JSON.parse(line);
      if (row && typeof row === 'object' && !Array.isArray(row)) rows.push(row);
    } catch {
      // Keep valid rows readable if a previous write was interrupted.
    }
  }
  return rows;
}

export function appendMessages(filePath, messages) {
  if (!messages.length) return 0;
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
  const saved = readJsonl(filePath);
  const existing = new Set(saved.map(messageKey));
  const legacyFingerprints = new Set(saved
    .filter(row => !String(row.message_id ?? row.msg_id ?? row.id ?? '').trim())
    .map(legacyFingerprint));
  const fresh = [];
  for (const message of messages) {
    const row = normalizeMessage(message, message.chat_name);
    if (!row.content) continue;
    const key = messageKey(row);
    if (existing.has(key)) continue;
    if (row.message_id && legacyFingerprints.has(legacyFingerprint(row))) continue;
    existing.add(key);
    fresh.push(row);
  }
  if (fresh.length) {
    fs.appendFileSync(filePath, fresh.map(row => JSON.stringify(row)).join('\n') + '\n', 'utf8');
  }
  return fresh.length;
}

function parsedTime(row) {
  const messageTime = Date.parse(String(row.timestamp || ''));
  if (Number.isFinite(messageTime)) return messageTime;
  const collectedTime = Date.parse(String(row.collected_at || ''));
  return Number.isFinite(collectedTime) ? collectedTime : 0;
}

export function filterMessages(messages, { chat, keyword, hours, limit } = {}) {
  const normalizedChat = chat ? String(chat).trim().toLowerCase() : '';
  const normalizedKeyword = keyword ? String(keyword).trim().toLowerCase() : '';
  const hourCount = Math.max(0, Number(hours) || 0);
  const cutoff = hourCount ? Date.now() - hourCount * 3600 * 1000 : null;
  const rows = messages.filter((row) => {
    if (normalizedChat && !String(row.chat_name ?? '').toLowerCase().includes(normalizedChat)) return false;
    if (normalizedKeyword) {
      const haystack = [row.content, row.message_type, row.sender, row.chat_name].map(value => String(value ?? '').toLowerCase()).join('\n');
      if (!haystack.includes(normalizedKeyword)) return false;
    }
    if (cutoff && parsedTime(row) < cutoff) return false;
    return true;
  });
  rows.sort((a, b) => parsedTime(a) - parsedTime(b));
  const count = Math.max(0, Number(limit) || 0);
  return count ? rows.slice(-count) : rows;
}

export function toMarkdown(messages, title = '抖音群聊记录') {
  const lines = [`# ${title}`, '', `> 导出时间：${new Date().toLocaleString()}`, `> 消息数：${messages.length}`, '', '---', ''];
  for (const row of messages) {
    const meta = [row.timestamp, row.sender].filter(Boolean).join(' | ');
    const content = String(row.content ?? '').replace(/\n/g, '\n  ');
    lines.push(`- ${meta ? `[${meta}] ` : ''}${content}`);
  }
  return lines.join('\n') + '\n';
}

export function writeExport(filePath, messages, format, title) {
  const normalizedFormat = String(format || 'md').toLowerCase();
  if (!['md', 'json', 'jsonl'].includes(normalizedFormat)) {
    throw new ArgumentError(`不支持的导出格式：${format}`, '使用 md、json 或 jsonl');
  }
  const target = path.resolve(filePath);
  fs.mkdirSync(path.dirname(target), { recursive: true });
  if (normalizedFormat === 'json') {
    fs.writeFileSync(target, JSON.stringify(messages, null, 2) + '\n', 'utf8');
  } else if (normalizedFormat === 'jsonl') {
    fs.writeFileSync(target, messages.map(row => JSON.stringify(row)).join('\n') + (messages.length ? '\n' : ''), 'utf8');
  } else {
    fs.writeFileSync(target, toMarkdown(messages, title), 'utf8');
  }
  return target;
}
