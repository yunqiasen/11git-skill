import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { CliError, ConfigError } from '@jackwener/opencli/errors';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const RUNNER = path.join(ROOT, '_engine', 'runner.py');

function readObject(file) {
  if (!fs.existsSync(file)) return {};
  try {
    const value = JSON.parse(fs.readFileSync(file, 'utf8'));
    if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error();
    return value;
  } catch {
    throw new ConfigError('无法读取有效的抖音运行配置');
  }
}

export function expandHome(value) {
  if (typeof value !== 'string') throw new ConfigError('运行路径必须是字符串');
  if (value === '~') return os.homedir();
  return value.startsWith('~/') || value.startsWith('~\\') ? path.join(os.homedir(), value.slice(2)) : value;
}

export function runtimeSettings() {
  const configRoot = expandHome(process.env.OPENCLI_CONFIG_DIR || path.join(os.homedir(), '.opencli'));
  const config = readObject(expandHome(process.env.OPENCLI_DOUYIN_CONFIG || path.join(configRoot, 'douyin.json')));
  const marker = readObject(path.join(ROOT, '.douyin-enhanced.json'));
  const runtime = marker.runtime || {};
  const python = process.env.OPENCLI_DOUYIN_PYTHON || config.python || runtime.python || 'python3';
  if (typeof python !== 'string') throw new ConfigError('Python 解释器配置无效');
  return {
    python: expandHome(python),
    env: {
      ...process.env,
      PYTHONDONTWRITEBYTECODE: '1',
      PYTHONUNBUFFERED: '1',
      PYTHONUTF8: '1',
      PYTHONIOENCODING: 'utf-8',
      ...(config.ffmpeg || runtime.ffmpeg ? { OPENCLI_DOUYIN_FFMPEG: expandHome(process.env.OPENCLI_DOUYIN_FFMPEG || config.ffmpeg || runtime.ffmpeg) } : {}),
      ...(config.ffprobe || runtime.ffprobe ? { OPENCLI_DOUYIN_FFPROBE: expandHome(process.env.OPENCLI_DOUYIN_FFPROBE || config.ffprobe || runtime.ffprobe) } : {}),
    },
  };
}

export function runPython(operation, args = {}) {
  if (!fs.existsSync(RUNNER)) throw new ConfigError('抖音内核运行文件缺失，请通过 Skill 的统一安装器修复');
  const { python, env } = runtimeSettings();
  return new Promise((resolve, reject) => {
    const child = spawn(python, ['-B', RUNNER], {
      env, stdio: ['pipe', 'pipe', 'pipe'], windowsHide: true,
      detached: process.platform !== 'win32',
    });
    let output = '';
    let finished = false;
    const timeout = Number(process.env.OPENCLI_DOUYIN_TIMEOUT_MS || 1800000);
    const terminate = () => {
      if (!child.pid) return;
      try {
        if (process.platform === 'win32') {
          spawn('taskkill', ['/PID', String(child.pid), '/T', '/F'], { windowsHide: true, stdio: 'ignore' }).on('error', () => child.kill());
        } else {
          process.kill(-child.pid, 'SIGTERM');
          const force = setTimeout(() => { try { process.kill(-child.pid, 'SIGKILL'); } catch {} }, 2000);
          force.unref();
        }
      } catch {}
    };
    const finish = (error, value) => {
      if (finished) return;
      finished = true;
      clearTimeout(timer);
      process.removeListener('SIGINT', interrupt);
      process.removeListener('SIGTERM', interrupt);
      if (error) reject(error); else resolve(value);
    };
    const interrupt = () => {
      terminate();
      finish(new CliError('INTERRUPTED', '任务已中断，保留可恢复状态', undefined, 130));
    };
    const timer = setTimeout(() => {
      terminate();
      finish(new CliError('TIMEOUT', '抖音内核任务超时', undefined, 75));
    }, Number.isFinite(timeout) && timeout > 0 ? timeout : 1800000);
    process.once('SIGINT', interrupt);
    process.once('SIGTERM', interrupt);
    child.on('error', () => finish(new ConfigError('无法启动 Python 解释器，请检查抖音安装状态')));
    child.stdin.on('error', () => {});
    child.stdout.setEncoding('utf8');
    child.stdout.on('data', chunk => {
      output += chunk;
      if (Buffer.byteLength(output) > 64 * 1024 * 1024) {
        terminate();
        finish(new CliError('PROTOCOL', '内核结果超过 64 MiB，请缩小范围或使用任务文件'));
      }
    });
    // 内核依赖可能向 stderr 输出原始请求，只转发经过协议审查的错误字段
    child.stderr.resume();
    child.on('close', code => {
      if (finished) return;
      let payload;
      try { payload = JSON.parse(output); } catch {
        finish(new CliError('PROTOCOL', 'Python 内核未返回单个有效 JSON 结果'));
        return;
      }
      if (payload?.protocol_version !== 1 || typeof payload.ok !== 'boolean') {
        finish(new CliError('PROTOCOL', 'Python 内核协议版本或结构无效'));
        return;
      }
      if (code !== 0 || !payload.ok) {
        const error = payload.error || {};
        const exit = [1, 2, 66, 69, 75, 77, 78, 130].includes(error.exit_code) ? error.exit_code : 1;
        finish(new CliError(error.code || 'KERNEL_FAILED', error.message || 'Python 内核执行失败',
          error.receipt ? `任务回执：${error.receipt}` : undefined, exit));
        return;
      }
      if (!Array.isArray(payload.rows) || payload.rows.some(row => !row || typeof row !== 'object' || Array.isArray(row))) {
        finish(new CliError('PROTOCOL', 'Python 内核结果不是行数组'));
        return;
      }
      finish(null, payload.rows);
    });
    child.stdin.end(JSON.stringify({ protocol_version: 1, operation, args }));
  });
}
