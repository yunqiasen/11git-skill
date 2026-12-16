// NapCat HTTP client shared by all OpenCLI QQ commands.
// Connection order: environment -> profile -> local fallback candidates.
import { readFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { ArgumentError, CliError } from '@jackwener/opencli/errors';

function envValue(name) {
  return Object.prototype.hasOwnProperty.call(process.env, name) ? process.env[name] : undefined;
}

function unique(values) {
  return [...new Set(values.filter(Boolean))];
}

function normalizeBase(value) {
  const raw = String(value || '').trim();
  if (!raw) return '';
  const withScheme = /^https?:\/\//i.test(raw) ? raw : `http://${raw}`;
  return withScheme.replace(/\/+$/, '');
}

function splitList(value) {
  return String(value || '')
    .split(/[;,\s]+/)
    .map(normalizeBase)
    .filter(Boolean);
}

export const OPENCLI_CONFIG_DIR = envValue('OPENCLI_CONFIG_DIR')
  || path.join(os.homedir(), '.opencli');
export const PROFILE_PATH = envValue('NAPCAT_PROFILE')
  || path.join(OPENCLI_CONFIG_DIR, 'qq-napcat.json');

function readProfile() {
  try {
    const value = JSON.parse(readFileSync(PROFILE_PATH, 'utf8'));
    return value && typeof value === 'object' && !Array.isArray(value) ? value : {};
  } catch {
    return {};
  }
}

export const PROFILE = readProfile();
const profileBases = [PROFILE.base, ...(Array.isArray(PROFILE.bases) ? PROFILE.bases : [])]
  .map(normalizeBase)
  .filter(Boolean);
const explicitBases = [
  ...splitList(envValue('NAPCAT_BASE')),
  ...splitList(envValue('NAPCAT_ENDPOINTS')),
];
const scheme = envValue('NAPCAT_SCHEME') || 'http';
const host = envValue('NAPCAT_HOST') || '127.0.0.1';
const configuredPorts = String(envValue('NAPCAT_PORTS') || envValue('NAPCAT_PORT') || '5700,3000')
  .split(/[;,\s]+/)
  .map((value) => Number(value))
  .filter((value) => Number.isInteger(value) && value > 0 && value <= 65535);
const fallbackBases = configuredPorts.map((port) => `${scheme}://${host}:${port}`);

export const BASES = unique([...explicitBases, ...profileBases, ...fallbackBases]);
export const BASE = BASES[0] || `${scheme}://${host}:5700`;
export const TOKEN = envValue('NAPCAT_TOKEN') ?? PROFILE.token ?? '';
const requestedTimezone = envValue('NAPCAT_TIMEZONE') ?? PROFILE.timezone ?? 'auto';
export const TIMEZONE = requestedTimezone === 'auto'
  ? (Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC')
  : requestedTimezone;
const timeoutValue = Number(envValue('NAPCAT_TIMEOUT_MS') ?? PROFILE.timeoutMs ?? 15000);
export const REQUEST_TIMEOUT_MS = Number.isFinite(timeoutValue) && timeoutValue > 0
  ? timeoutValue
  : 15000;
let activeBase = BASE;

export function getActiveBase() {
  return activeBase;
}

export function connectionInfo() {
  return {
    profile_path: PROFILE_PATH,
    profile_loaded: Object.keys(PROFILE).length > 0,
    bases: BASES,
    active_base: activeBase,
    token_set: Boolean(TOKEN),
    timezone: TIMEZONE,
    timeout_ms: REQUEST_TIMEOUT_MS,
  };
}

function timeoutSignal(ms = REQUEST_TIMEOUT_MS) {
  if (typeof globalThis.AbortSignal?.timeout === 'function') return AbortSignal.timeout(ms);
  const controller = new AbortController();
  setTimeout(() => controller.abort(), ms).unref?.();
  return controller.signal;
}

async function callBase(base, action, params) {
  const response = await fetch(`${base}/${action}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(TOKEN && { Authorization: `Bearer ${TOKEN}` }),
    },
    body: JSON.stringify(params),
    signal: timeoutSignal(),
  });

  if (response.status === 401 || response.status === 403) {
    activeBase = base;
    throw new CliError(
      'AUTH_REQUIRED',
      `NapCat rejected request at ${base} (HTTP ${response.status})`,
      'Set NAPCAT_TOKEN or update the token in the QQ/NapCat profile'
    );
  }
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }

  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error(`non-JSON response (HTTP ${response.status})`);
  }
  if (data?.status !== 'ok' || Number(data?.retcode) !== 0) {
    activeBase = base;
    throw new CliError(
      'NAPCAT_ERROR',
      `${action} failed at ${base}: ${data?.message || data?.msg || 'unknown'} (retcode=${data?.retcode})`,
      data?.wording || ''
    );
  }
  activeBase = base;
  return data.data;
}

export async function napcatCall(action, params = {}) {
  const failures = [];
  for (const base of BASES) {
    try {
      return await callBase(base, action, params);
    } catch (error) {
      if (error instanceof CliError) throw error;
      const detail = error?.name === 'TimeoutError' || error?.name === 'AbortError'
        ? `timeout after ${REQUEST_TIMEOUT_MS}ms`
        : error?.message || String(error);
      failures.push(`${base}: ${detail}`);
    }
  }
  throw new CliError(
    'SERVICE_UNAVAILABLE',
    `NapCat endpoint discovery failed: ${failures.join('; ') || 'no endpoint candidates'}`,
    `Set NAPCAT_BASE or write ${PROFILE_PATH}`
  );
}

export function fmtTime(ts) {
  if (ts === undefined || ts === null || ts === '') return '';
  const numeric = Number(ts);
  const millis = Number.isFinite(numeric)
    ? (Math.abs(numeric) < 1e12 ? numeric * 1000 : numeric)
    : Date.parse(String(ts));
  const date = new Date(millis);
  if (Number.isNaN(date.getTime())) return String(ts);

  try {
    const parts = new Intl.DateTimeFormat(undefined, {
      timeZone: TIMEZONE,
      year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', second: '2-digit',
      hourCycle: 'h23',
    }).formatToParts(date);
    const map = Object.fromEntries(parts.map((part) => [part.type, part.value]));
    return `${map.year}-${map.month}-${map.day} ${map.hour}:${map.minute}:${map.second}`;
  } catch {
    return date.toISOString().replace('T', ' ').slice(0, 19);
  }
}

export function normalizeNonNegativeInt(value, defaultValue, label, max = 10000) {
  const raw = value ?? defaultValue;
  const number = Number(raw);
  if (!Number.isInteger(number) || number < 0 || number > max) {
    throw new ArgumentError(`${label} must be an integer between 0 and ${max}`);
  }
  return number;
}

export function normalizePositiveInt(value, defaultValue, label, max = 10000) {
  const number = normalizeNonNegativeInt(value, defaultValue, label, max);
  if (number < 1) throw new ArgumentError(`${label} must be >= 1`);
  return number;
}

function parseLocalDateTime(raw, endOfDay) {
  let match = raw.match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if (match) {
    const [, year, month, day] = match.map(Number);
    return new Date(year, month - 1, day, endOfDay ? 23 : 0, endOfDay ? 59 : 0, endOfDay ? 59 : 0, endOfDay ? 999 : 0).getTime();
  }
  match = raw.match(/^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?$/);
  if (match) {
    const [, year, month, day, hour, minute, second = '0'] = match;
    return new Date(Number(year), Number(month) - 1, Number(day), Number(hour), Number(minute), Number(second), 0).getTime();
  }
  return null;
}

export function parseTime(value, label, { endOfDay = false } = {}) {
  if (value === undefined || value === null || String(value).trim() === '') return null;
  const raw = String(value).trim();
  if (/^\d{10}$/.test(raw)) return Number(raw) * 1000;
  if (/^\d{13}$/.test(raw)) return Number(raw);

  const localMillis = parseLocalDateTime(raw, endOfDay);
  if (localMillis !== null && !Number.isNaN(localMillis)) return localMillis;
  const millis = Date.parse(raw);
  if (Number.isNaN(millis)) {
    throw new ArgumentError(`${label} must be YYYY-MM-DD, local datetime, ISO time, or Unix timestamp`);
  }
  return millis;
}

export function senderName(sender = {}) {
  return sender.card || sender.nickname || String(sender.user_id || '');
}

function segmentText(segment = {}) {
  const type = segment.type || 'unknown';
  const data = segment.data || {};
  switch (type) {
    case 'text': return data.text || '';
    case 'image': return `[图片${data.summary ? ` ${data.summary}` : ''}]`;
    case 'face': return `[表情${data.id || ''}]`;
    case 'at': return `@${data.qq || ''}`;
    case 'reply': return `[回复${data.id || ''}]`;
    case 'record': return '[语音]';
    case 'video': return '[视频]';
    case 'file': return `[文件${data.name ? ` ${data.name}` : ''}]`;
    case 'forward': return '[转发消息]';
    case 'json': return '[JSON消息]';
    case 'xml': return '[XML消息]';
    default: return `[${type}]`;
  }
}

export function normalizeMessage(message, groupId) {
  const segments = Array.isArray(message?.message)
    ? message.message
    : (typeof message?.message === 'string'
      ? [{ type: 'text', data: { text: message.message } }]
      : []);
  const images = segments
    .filter((segment) => segment?.type === 'image')
    .map((segment) => {
      const data = segment.data || {};
      return {
        file: data.file || '',
        url: data.url || '',
        summary: data.summary || '',
        file_size: data.file_size || '',
        sub_type: data.sub_type ?? '',
      };
    });
  const timestamp = Number(message?.time || 0);
  const sender = message?.sender || {};

  return {
    group_id: Number(groupId),
    time: fmtTime(timestamp),
    timestamp,
    message_id: message?.message_id ?? '',
    sender_id: sender.user_id ?? message?.user_id ?? '',
    sender: senderName(sender),
    text: segments.map(segmentText).join(''),
    image_count: images.length,
    image_urls: images.map((image) => image.url).filter(Boolean).join('\n'),
    image_files: images.map((image) => image.file).filter(Boolean).join('\n'),
    images,
    message_segments: segments,
  };
}
