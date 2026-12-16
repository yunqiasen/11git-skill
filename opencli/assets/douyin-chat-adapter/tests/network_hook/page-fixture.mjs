import fs from 'node:fs';
import vm from 'node:vm';

export class Page {
  constructor(session, idle, profile) {
    if (process.env.DOUYIN_TEST_PROFILE && profile !== process.env.DOUYIN_TEST_PROFILE) throw new Error('错误profile');
    this.session = session;
    this.completedRequests = 0;
    this.event('create');
  }
  event(action, details = {}) {
    const all = JSON.parse(fs.readFileSync(process.env.DOUYIN_TEST_RESPONSES, 'utf8'));
    if (all.observe_browser_lifecycle) {
      fs.appendFileSync(process.env.DOUYIN_TEST_CALLS, JSON.stringify({ path: 'browser-lifecycle', action, session: this.session, ...details }) + '\n');
    }
  }
  async startNetworkCapture(pattern) {
    this.captureStarted = true;
    this.capturePattern = pattern;
    return true;
  }
  async goto(url) {
    const all = JSON.parse(fs.readFileSync(process.env.DOUYIN_TEST_RESPONSES, 'utf8'));
    if (all.require_capture_before_navigation && !this.captureStarted) throw new Error('Navigation rejected.');
    this.url = url;
    this.event('navigate', { url });
  }
  async wait() {}
  async getCookies() {
    const all = JSON.parse(fs.readFileSync(process.env.DOUYIN_TEST_RESPONSES, 'utf8'));
    return all.browser_cookies || [{ domain: '.douyin.com', name: 'sessionid', value: 'fixture-only' }];
  }
  async closeWindow() { this.event('close'); }
  async evaluate(script) {
    const all = JSON.parse(fs.readFileSync(process.env.DOUYIN_TEST_RESPONSES, 'utf8'));
    if (!/\bfetch\s*\(/.test(script)) {
      const challenge = this.completedRequests >= (all.browser_challenge_after_requests ?? Infinity) ? 'captcha' : all.browser_challenge;
      const gate = { getBoundingClientRect: () => ({ width: 600, height: 400 }),
        getAttribute: name => name === 'src' ? 'https://rmc.bytedance.com/verifycenter/captcha/v2' : null };
      return vm.runInNewContext(script, {
        location: new URL(this.url || 'https://www.douyin.com/'),
        document: {
          readyState: 'complete',
          body: { innerText: challenge === 'login' ? '请先登录抖音' : '' },
          querySelectorAll: selector => challenge === 'captcha' && /captcha|verifycenter/.test(selector) ? [gate] : [],
        },
        getComputedStyle: () => ({ visibility: 'visible', display: 'block' }),
      });
    }
    if (all.browser_requests) {
      return vm.runInNewContext(script, {
        AbortController, setTimeout, clearTimeout,
        fetch: async (url, options) => {
          const parsed = new URL(url, this.url);
          const params = Object.fromEntries(parsed.searchParams);
          const key = [parsed.pathname, params.comment_id || params.aweme_id || '', params.cursor, params.count].join('|');
          const expected = all.browser_requests[key];
          const record = { path: 'browser', endpoint: parsed.pathname, page: this.url, params, time: Date.now() / 1000 };
          fs.appendFileSync(process.env.DOUYIN_TEST_CALLS, JSON.stringify(record) + '\n');
          if (!expected) throw new Error(`未声明的浏览器请求: ${key}`);
          if (expected.page && this.url !== expected.page) throw new Error('回复请求的作品上下文不符');
          for (const [name, value] of Object.entries(expected.params || {})) {
            if (params[name] !== value) throw new Error(`回复参数不符: ${name}`);
          }
          this.completedRequests += 1;
          const status = expected.http_status ?? 200;
          return { ok: status >= 200 && status < 300, status, text: async () => JSON.stringify(expected.body) };
        },
      });
    }
    const result = all.browser;
    if (!result) throw new Error('未声明的浏览器响应');
    fs.appendFileSync(process.env.DOUYIN_TEST_CALLS, JSON.stringify({path:'browser'})+'\n');
    return result;
  }
}
