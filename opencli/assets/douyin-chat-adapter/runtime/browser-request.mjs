import { Page } from '@jackwener/opencli/browser/page';
import { CliError } from '@jackwener/opencli/errors';
import { createHash } from 'node:crypto';
import { createInterface } from 'node:readline';
import { browserFetch } from '../_shared/browser-fetch.js';
import { pageState, assertAccess, matchesWork, waitForWork, pageAccessError } from '../_shared/comment-page.js';

const COMMENT_PATH = '/aweme/v1/web/comment/list/';
const REPLY_PATH = '/aweme/v1/web/comment/list/reply/';
const ENDPOINTS = new Set([
  '/aweme/v1/web/aweme/detail/', '/aweme/v1/web/aweme/post/',
  '/aweme/v1/web/user/profile/other/', COMMENT_PATH, REPLY_PATH,
]);

let page;
let identity;
let pageUrl;
let stage = 'input';
let closing;

async function closePage() {
  if (!closing) closing = page ? page.closeWindow().catch(() => {}) : Promise.resolve();
  await closing;
}

async function requestData(request) {
  stage = 'input';
  if (!request || !ENDPOINTS.has(request.path) || !request.query || typeof request.query !== 'object' || Array.isArray(request.query)) {
    throw new CliError('ARGUMENT', '浏览器请求接口或参数无效', undefined, 2);
  }
  const comments = [COMMENT_PATH, REPLY_PATH].includes(request.path);
  const workId = String(request.path === REPLY_PATH ? request.query.item_id || '' : request.query.aweme_id || '');
  if (comments && !/^\d{5,24}$/.test(workId)) throw new CliError('ARGUMENT', '评论请求缺少有效的作品ID', undefined, 2);
  const profile = request.profile || '';
  const binding = JSON.stringify([profile, request.session_hash]);
  stage = 'account';
  if (identity && identity !== binding) throw new CliError('AUTH_CONTEXT_MISMATCH', '同一浏览器任务不能切换认证账号', undefined, 77);
  if (!page) {
    identity = binding;
    // 与官方 browser 命令使用相同会话类型，任务结束时统一释放
    page = new Page(`douyin-core-${process.pid}`, undefined, profile || undefined, 'background', 'browser');
  }
  const cookies = await page.getCookies({ url: 'https://www.douyin.com/' });
  const matchingSession = /^[a-f0-9]{64}$/.test(request.session_hash || '') && cookies.some(cookie => {
    const domain = String(cookie.domain || '').replace(/^\./, '').toLowerCase();
    return (domain === 'douyin.com' || domain.endsWith('.douyin.com')) &&
      ['sessionid', 'sessionid_ss'].includes(cookie.name) && typeof cookie.value === 'string' &&
      createHash('sha256').update(cookie.value).digest('hex') === request.session_hash;
  });
  if (!matchingSession) throw new CliError('AUTH_CONTEXT_MISMATCH', '浏览器当前账号与已配置认证不一致', undefined, 77);

  const targetUrl = comments ? `https://www.douyin.com/video/${workId}` : 'https://www.douyin.com/';
  stage = 'session';
  if (!pageUrl) await page.startNetworkCapture(request.path);
  const current = await pageState(page);
  assertAccess(current);
  const ready = comments ? matchesWork(current, workId) : current.state === 'ready' && current.url === targetUrl;
  if (!pageUrl || pageUrl !== targetUrl || !ready) {
    stage = 'navigation';
    await page.goto(targetUrl);
    // document.readyState 不代表站点的请求钩子已初始化，沿用 browser open 的稳定等待
    await page.wait(2);
    pageUrl = targetUrl;
  }
  stage = 'readiness';
  if (comments) await waitForWork(page, workId);
  else assertAccess(await pageState(page));
  stage = 'request';
  const params = new URLSearchParams(Object.entries(request.query).filter(([key]) => !['a_bogus', 'x-secsdk-web-signature', 'uifid', 'msToken'].includes(key)));
  return browserFetch(page, 'GET', `https://www.douyin.com${request.path}?${params}`, {
    headers: { referer: pageUrl }, timeoutMs: 15000,
  });
}

const input = createInterface({ input: process.stdin, crlfDelay: Infinity });
const stop = () => {
  input.close();
  closePage().finally(() => process.exit(130));
};
process.once('SIGINT', stop);
process.once('SIGTERM', stop);
try {
  for await (const line of input) {
    if (!line.trim()) continue;
    stage = 'input';
    if (Buffer.byteLength(line) > 1024 * 1024) throw new CliError('ARGUMENT', '浏览器请求超过大小上限', undefined, 2);
    const result = await requestData(JSON.parse(line));
    process.stdout.write(JSON.stringify({ ok: true, data: result }) + '\n');
  }
} catch (error) {
  if (page && stage !== 'account' && stage !== 'input') error = await pageAccessError(page, error);
  const message = error.code === 'CAPTCHA_REQUIRED' ? error.message : `抖音浏览器兼容请求未完成（${stage}）`;
  process.stdout.write(JSON.stringify({ ok: false, error: {
    code: error.code || 'BROWSER_FAILED', message, exit_code: error.exitCode || 1,
  } }) + '\n');
  process.exitCode = error.exitCode || 1;
} finally {
  await closePage();
  process.removeListener('SIGINT', stop);
  process.removeListener('SIGTERM', stop);
}
