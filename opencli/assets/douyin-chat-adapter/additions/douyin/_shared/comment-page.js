import { CliError } from '@jackwener/opencli/errors';

export async function pageState(page) {
  return page.evaluate(`(() => {
    const visible = element => {
      const rect = element.getBoundingClientRect();
      const style = getComputedStyle(element);
      return rect.width > 0 && rect.height > 0 && style.display !== 'none' && style.visibility !== 'hidden';
    };
    if ([...document.querySelectorAll('#captcha_container, iframe[src*="/verifycenter/"]')].some(visible)) {
      return { state: 'captcha', url: location.href };
    }
    if (/\\/login(?:\\/|$)/.test(location.pathname)) return { state: 'login', url: location.href };
    return { state: document.readyState === 'complete' ? 'ready' : 'loading', url: location.href };
  })()`);
}

export function assertAccess(state) {
  if (state?.state === 'captcha') throw new CliError('CAPTCHA_REQUIRED', '抖音需要人工验证，请在当前浏览器完成后重试', undefined, 77);
  if (state?.state === 'login') throw new CliError('AUTH_REQUIRED', '抖音作品页需要登录', undefined, 77);
}

export function matchesWork(state, workId) {
  if (state?.state !== 'ready') return false;
  const current = new URL(state.url);
  return current.origin === 'https://www.douyin.com' && [`/video/${workId}`, `/note/${workId}`].includes(current.pathname);
}

export async function waitForWork(page, workId) {
  const deadline = Date.now() + 10000;
  while (Date.now() < deadline) {
    const state = await pageState(page);
    assertAccess(state);
    if (matchesWork(state, workId)) return;
    await new Promise(resolve => setTimeout(resolve, 250));
  }
  throw new CliError('BROWSER_TIMEOUT', '作品页尚未完成加载，未请求评论', undefined, 75);
}

export async function pageAccessError(page, error) {
  if (error.exitCode === 77) return error;
  try {
    assertAccess(await pageState(page));
  } catch (gateError) {
    if (gateError.exitCode === 77) return gateError;
  }
  return error;
}
