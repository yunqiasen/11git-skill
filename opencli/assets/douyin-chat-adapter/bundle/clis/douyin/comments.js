import { cli, Strategy } from '@jackwener/opencli/registry';
import { CliError, ArgumentError } from '@jackwener/opencli/errors';
import { normalizeAwemeId } from './_shared/aweme-id.js';
import { browserFetch } from './_shared/browser-fetch.js';
import { pageState, assertAccess, waitForWork, pageAccessError } from './_shared/comment-page.js';
import { browserOptions, runContent } from './_shared/content.js';
import { runPython } from './_shared/python.js';

async function browserComments(page, kwargs) {
  const settings = (await runPython('config'))[0].config;
  const integer = (value, fallback, label) => {
    const result = Number(value ?? fallback);
    if (!Number.isInteger(result) || result <= 0) throw new ArgumentError(`${label} 必须是正整数`);
    return result;
  };
  const budget = integer(kwargs['max-pages'], settings.comment_max_pages, 'max-pages');
  const limit = kwargs.all ? null : integer(kwargs.limit, 100, 'limit');
  const replyLimit = integer(kwargs['reply-limit'], 100, 'reply-limit');
  const replyBudget = integer(kwargs['reply-max-pages'], 20, 'reply-max-pages');
  const identity = /^https?:\/\/v\.douyin\.com\//.test(kwargs.aweme_id)
    ? (await runPython('resolve', { value: kwargs.aweme_id }))[0].id : normalizeAwemeId(kwargs.aweme_id);
  const raw = [];
  const completeness = { range_complete: false, comments: {}, replies: {} };
  const requestControl = { interval_seconds: settings.request_interval, http: 0, browser: 0 };
  let lastRequest = null;
  async function readPage(endpoint, params) {
    if (lastRequest !== null) {
      const delay = settings.request_interval * 1000 - (performance.now() - lastRequest);
      if (delay > 0) await new Promise(resolve => setTimeout(resolve, delay));
    }
    await waitForWork(page, identity);
    requestControl.browser += 1;
    try {
      return await browserFetch(page, 'GET', `https://www.douyin.com/aweme/v1/web/${endpoint}?${params}`, { headers: { referer: `https://www.douyin.com/video/${identity}` } });
    } finally {
      lastRequest = performance.now();
    }
  }
  async function collect(parent, maximum, pageBudget, progress) {
    let cursor = 0;
    const cursors = new Set();
    const ids = new Set();
    const unique = [];
    Object.assign(progress, { range_complete: false, source_exhausted: false, pages: 0 });
    for (let index = 0; index < pageBudget; index += 1) {
      if (cursors.has(String(cursor))) throw new CliError('PAGINATION_STALLED', '评论分页游标重复');
      cursors.add(String(cursor));
      const params = new URLSearchParams({ aid: '6383', cursor: String(cursor), count: String(maximum ? Math.min(20, maximum - unique.length) : 20),
        ...(parent ? { item_id: identity, comment_id: parent } : { aweme_id: identity }) });
      const endpoint = parent ? 'comment/list/reply/' : 'comment/list/';
      const payload = await readPage(endpoint, params);
      if (!Array.isArray(payload.comments) || ![0, 1, true, false].includes(payload.has_more)) throw new CliError('RESPONSE_INVALID', '评论页数据或分页标记无效');
      for (const comment of payload.comments) {
        const id = String(comment.cid ?? comment.comment_id ?? '');
        const key = id || (comment.user?.uid && comment.create_time != null
          ? JSON.stringify([comment.user.uid, comment.create_time, comment.text]) : `unknown-${raw.length}`);
        if (!ids.has(key) && maximum && unique.length >= maximum) continue;
        raw.push({ ...comment, aweme_id: identity, parent_comment_id: parent || '', fetched_at: new Date().toISOString(), source: 'browser' });
        if (!ids.has(key)) { ids.add(key); unique.push(comment); }
      }
      Object.assign(progress, { pages: index + 1, fetched: unique.length, next_cursor: payload.cursor });
      if (!payload.has_more || (maximum && unique.length >= maximum)) {
        Object.assign(progress, { range_complete: true, source_exhausted: !payload.has_more, stop_reason: payload.has_more ? 'count_limit' : 'source_exhausted' });
        return unique;
      }
      if (!payload.comments.length || payload.cursor == null || cursors.has(String(payload.cursor))) throw new CliError('PAGINATION_STALLED', '评论未到末页但数据或游标停滞');
      cursor = payload.cursor;
    }
    throw new CliError('PAGE_BUDGET', '评论达到页数预算，未完整采集');
  }
  let error;
  try {
    await page.startNetworkCapture('/aweme/v1/web/comment/list/');
    assertAccess(await pageState(page));
    await page.goto(`https://www.douyin.com/video/${identity}`);
    await page.wait(2);
    const parents = await collect(null, limit, budget, completeness.comments);
    if (kwargs.replies) {
      for (const parent of parents) {
        const id = String(parent.cid ?? parent.comment_id ?? '');
        if (id && (parent.reply_comment_total ?? parent.reply_count ?? 0) > 0) {
          completeness.replies[id] = {};
          await collect(id, replyLimit, replyBudget, completeness.replies[id]);
        }
      }
    }
    completeness.range_complete = true;
  } catch (caught) {
    caught = await pageAccessError(page, caught);
    error = { code: caught.code || 'COMMENT_FAILED',
      message: caught.code === 'CAPTCHA_REQUIRED' ? caught.message : '浏览器评论采集未完成', exit_code: caught.exitCode || 1 };
    completeness.stop_reason = error.code;
  }
  return runPython('comments-browser', { ...kwargs, raw, completeness, error, request_control: requestControl });
}

cli({
  site: 'douyin', name: 'comments', access: 'read', strategy: Strategy.LOCAL, browser: false,
  description: '默认仅抓取一级评论并去噪；显式 --replies 才抓取二级回复',
  args: [
    { name: 'aweme_id', type: 'str', required: true, positional: true, help: '作品ID或官方长短链接' },
    { name: 'limit', type: 'int', default: 100, help: '去噪前不同一级评论上限' },
    { name: 'max-pages', type: 'int', help: '一级评论分页预算，默认20' },
    { name: 'all', type: 'bool', default: false, help: '取消一级评论数量上限，仍受页数预算限制' },
    { name: 'replies', type: 'bool', default: false, help: '显式开启二级回复采集；默认只抓一级评论' },
    { name: 'reply-limit', type: 'int', default: 100, help: '每条父评论的回复数量上限，仅 --replies 生效' },
    { name: 'reply-max-pages', type: 'int', default: 20, help: '每条父评论的回复分页预算，仅 --replies 生效' },
    { name: 'clean', type: 'str', choices: ['useful', 'basic', 'off'], help: '去噪模式，默认useful' },
    { name: 'with-meta', type: 'bool', default: false, help: '返回完整性、请求统计和产物回执，自动化调用推荐配合 -f json' },
    ...browserOptions,
  ],
  columns: ['comment_id', 'nickname', 'text', 'digg_count', 'reply_count', 'create_time'],
  func: async (kwargs) => runContent('comments', kwargs, browserComments),
});
