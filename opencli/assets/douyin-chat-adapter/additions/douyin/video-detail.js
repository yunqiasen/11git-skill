import { cli, Strategy } from '@jackwener/opencli/registry';
import { CommandExecutionError } from '@jackwener/opencli/errors';
import { normalizeAwemeId } from './_shared/aweme-id.js';
import { browserFetch } from './_shared/browser-fetch.js';
import { browserOptions, runContent } from './_shared/content.js';
import { runPython } from './_shared/python.js';

export async function readBrowserDetail(page, kwargs) {
  const id = /^https?:\/\/v\.douyin\.com\//.test(kwargs.aweme_id)
    ? (await runPython('resolve', { value: kwargs.aweme_id }))[0].id
    : normalizeAwemeId(kwargs.aweme_id);
  // 页面 origin 必须是抖音，about:blank 会让详情请求得到 HTML 壳
  const videoUrl = `https://www.douyin.com/video/${id}`;
  await page.goto(videoUrl);
  const params = new URLSearchParams({ aweme_id: id, aid: '6383' });
  const payload = await browserFetch(page, 'GET',
    `https://www.douyin.com/aweme/v1/web/aweme/detail/?${params.toString()}`,
    { headers: { referer: videoUrl } });
  const item = payload.aweme_detail ?? payload.aweme_list?.[0];
  if (!item) throw new CommandExecutionError('抖音作品详情为空');
  return [{
    aweme_id: item.aweme_id ?? id, aweme_type: item.aweme_type ?? 0,
    desc: item.desc ?? '', author: item.author?.nickname ?? '',
    play_count: item.statistics?.play_count ?? 0, digg_count: item.statistics?.digg_count ?? 0,
    comment_count: item.statistics?.comment_count ?? 0, share_count: item.statistics?.share_count ?? 0,
    collect_count: item.statistics?.collect_count ?? 0, create_time: item.create_time ?? '',
    duration: item.duration ?? item.video?.duration ?? 0,
    images: (item.images ?? []).map(image => ({
      width: image.width ?? 0, height: image.height ?? 0,
      urls: image.download_url_list ?? image.url_list ?? [],
      video_urls: image.video?.play_addr?.url_list ?? image.video?.play_addr?.urlList ?? image.video?.playAddr?.map?.(entry => entry.src) ?? [],
    })),
    music_url: item.music?.play_url?.url_list?.[0] ?? '',
    music_duration: item.music?.duration ?? 0,
    url: `https://www.douyin.com/${item.images?.length ? 'note' : 'video'}/${item.aweme_id ?? id}`,
    source: 'browser',
  }];
}

cli({
  site: 'douyin', name: 'video-detail', access: 'read',
  description: '读取作品详情与媒体地址，不下载媒体',
  strategy: Strategy.LOCAL, browser: false,
  args: [
    { name: 'aweme_id', type: 'str', required: true, positional: true, help: '作品 ID 或官方作品长短链接' },
    ...browserOptions,
  ],
  columns: ['aweme_id', 'aweme_type', 'desc', 'author', 'play_count', 'digg_count', 'comment_count', 'share_count', 'collect_count', 'create_time', 'duration', 'images', 'music_url', 'music_duration', 'url'],
  func: async (kwargs) => runContent('video-detail', kwargs, readBrowserDetail),
});
