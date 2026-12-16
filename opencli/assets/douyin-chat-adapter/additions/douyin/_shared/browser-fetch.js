import { AuthRequiredError, CliError, CommandExecutionError } from '@jackwener/opencli/errors';
import { unwrapEvaluateResult } from './evaluate-result.js';

function isAuthLikeError(code, message) {
  const text = String(message ?? '');
  return code === 401 || code === 403 || /login|cookie|auth|captcha|verify|forbidden|permission|登录|登陆|权限|验证|验证码/i.test(text);
}

export async function browserFetch(page, method, url, options = {}) {
  const js = `
    (async () => {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), ${Number(options.timeoutMs ?? 30000)});
      try {
        const res = await fetch(${JSON.stringify(url)}, {
          method: ${JSON.stringify(method)},
          credentials: 'include',
          signal: controller.signal,
          headers: {
            'Content-Type': 'application/json',
            ...${JSON.stringify(options.headers ?? {})}
          },
          ${options.body ? `body: JSON.stringify(${JSON.stringify(options.body)}),` : ''}
        });
        if (!res.ok) return { status_code: res.status, status_msg: 'HTTP ' + res.status };
        const text = await res.text();
        try {
          return JSON.parse(text);
        } catch {
          return { status_code: -2, status_msg: '接口未返回有效 JSON' };
        }
      } catch (error) {
        return { status_code: -1, status_msg: String(error && error.message || error) };
      } finally {
        clearTimeout(timer);
      }
    })()
  `;
  let result;
  try {
    result = unwrapEvaluateResult(await page.evaluate(js));
  } catch (error) {
    throw new CommandExecutionError(`Douyin API request failed (${method} ${url}): ${error instanceof Error ? error.message : String(error)}`);
  }
  if (result == null) throw new CommandExecutionError(`Empty response from Douyin API (${method} ${url})`);
  if (Array.isArray(result) || typeof result !== 'object') {
    throw new CommandExecutionError(`Malformed response from Douyin API (${method} ${url})`);
  }
  if ('status_code' in result && result.status_code !== 0) {
    const code = result.status_code;
    const msg = result.status_msg ?? result.message ?? 'unknown error';
    if (isAuthLikeError(code, msg)) {
      throw new AuthRequiredError('creator.douyin.com', `Douyin API auth/permission error ${code} at ${method} ${url}: ${msg}`);
    }
    if (code === 429 || /频繁|限流|rate.?limit|too many requests/i.test(String(msg))) {
      throw new CliError('RATE_LIMITED', '抖音请求被限流，已停止采集，请稍后重试', undefined, 75);
    }
    throw new CommandExecutionError(`Douyin API error ${code} at ${method} ${url}: ${msg}`);
  }
  return result;
}
