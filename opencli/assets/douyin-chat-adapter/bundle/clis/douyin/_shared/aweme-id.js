import { ArgumentError } from '@jackwener/opencli/errors';

export function normalizeAwemeId(value) {
  const raw = String(value ?? '').trim();
  const direct = raw.match(/^\d{5,}$/)?.[0];
  if (direct) return direct;
  const fromUrl = raw.match(/\/(?:video|note)\/(\d{5,})/)?.[1] || raw.match(/[?&]aweme_id=(\d{5,})/)?.[1];
  if (fromUrl) return fromUrl;
  throw new ArgumentError('抖音作品 ID 格式错误', '传入数字 aweme_id 或 https://www.douyin.com/video/AWEME_ID');
}
