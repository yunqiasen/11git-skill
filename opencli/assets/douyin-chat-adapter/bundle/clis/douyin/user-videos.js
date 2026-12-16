import { cli, Strategy } from '@jackwener/opencli/registry';
import { EmptyResultError } from '@jackwener/opencli/errors';
import { fetchDouyinComments, fetchDouyinUserVideos } from './_shared/public-api.js';
import { browserOptions, runContent } from './_shared/content.js';

async function browserUserVideos(page, kwargs) {
  const limit = Math.min(20, Math.max(1, Number(kwargs.limit ?? 20)));
  await page.goto(`https://www.douyin.com/user/${encodeURIComponent(kwargs.sec_uid)}`);
  const raw = (await fetchDouyinUserVideos(page, kwargs.sec_uid, limit)).slice(0, limit);
  if (!raw.length) throw new EmptyResultError('douyin user-videos');
  const rows = [];
  for (const [index, row] of raw.entries()) {
    const comments = kwargs.with_comments === false ? []
      : await fetchDouyinComments(page, row.aweme_id, Math.min(10, Math.max(1, Number(kwargs.comment_limit ?? 10))));
    rows.push({ index: index + 1, aweme_id: row.aweme_id, title: row.desc ?? '',
      duration: Math.round((row.video?.duration ?? 0) / 1000),
      digg_count: row.statistics?.digg_count ?? 0,
      play_url: row.video?.play_addr?.url_list?.[0] ?? '', top_comments: comments });
  }
  return rows;
}

cli({
  site: 'douyin', name: 'user-videos', access: 'read', strategy: Strategy.LOCAL, browser: false,
  description: '兼容用户视频列表；完整范围遍历使用 user-works',
  args: [
    { name: 'sec_uid', type: 'str', required: true, positional: true, help: '用户sec_uid' },
    { name: 'limit', type: 'int', default: 20, help: '获取数量，兼容上限20' },
    { name: 'with_comments', type: 'bool', default: true, help: '包含热门评论' },
    { name: 'comment_limit', type: 'int', default: 10, help: '每作品热门评论数，最大10' },
    ...browserOptions,
  ],
  columns: ['index', 'aweme_id', 'title', 'duration', 'digg_count', 'play_url', 'top_comments'],
  func: async (kwargs) => runContent('user-videos', kwargs, browserUserVideos),
});
