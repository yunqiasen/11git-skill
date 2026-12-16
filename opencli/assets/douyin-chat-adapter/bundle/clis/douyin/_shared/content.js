import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { ConfigError } from '@jackwener/opencli/errors';
import { expandHome, runPython } from './python.js';

export const browserOptions = [
  { name: 'window', type: 'str', default: 'background', choices: ['foreground', 'background'], help: '浏览器兼容路径的窗口模式' },
  { name: 'site-session', type: 'str', default: 'persistent', choices: ['persistent', 'ephemeral'], help: '浏览器兼容会话生命周期' },
];

export async function runContent(operation, kwargs, browserRead) {
  const base = expandHome(process.env.OPENCLI_CONFIG_DIR || path.join(os.homedir(), '.opencli'));
  let config = {};
  const file = expandHome(process.env.OPENCLI_DOUYIN_CONFIG || path.join(base, 'douyin.json'));
  if (fs.existsSync(file)) {
    try { config = JSON.parse(fs.readFileSync(file, 'utf8')); } catch { throw new ConfigError('无法读取有效的抖音配置'); }
    if (!config || typeof config !== 'object' || Array.isArray(config)) throw new ConfigError('抖音配置必须是对象');
  }
  const credentials = expandHome(config.credentials_file || path.join(base, 'credentials', 'douyin.json'));
  if (fs.existsSync(credentials) || !browserRead) return runPython(operation, kwargs);
  const { Page } = await import('@jackwener/opencli/browser/page');
  const page = new Page('douyin-content', 60, config.browser_profile || undefined,
    kwargs.window || 'background', 'adapter', kwargs['site-session'] || 'persistent');
  try {
    return await browserRead(page, kwargs);
  } finally {
    await page.closeWindow().catch(() => {});
  }
}
