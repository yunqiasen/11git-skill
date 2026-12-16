import { AuthRequiredError, CommandExecutionError } from '@jackwener/opencli/errors';

export const CHAT_URL = 'https://www.douyin.com/chat';

export function unwrapEvaluateResult(payload) {
  if (payload && typeof payload === 'object' && !Array.isArray(payload) && 'data' in payload && 'session' in payload) {
    return payload.data;
  }
  return payload;
}

function boundedNumber(value, fallback, min, max) {
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) return fallback;
  return Math.min(max, Math.max(min, Math.round(parsed)));
}

const COMMON = String.raw`
  const sleep = (ms) => new Promise(resolve => setTimeout(resolve, ms));
  const setScrollTop = (element, value) => {
    if (!element) return;
    element.scrollTop = Math.max(0, Number(value) || 0);
    element.dispatchEvent(new Event('scroll', { bubbles: true }));
  };
  const clean = (value) => String(value ?? '').replace(/\s+/g, ' ').trim();
  const visible = (element) => {
    if (!element || element.nodeType !== 1) return false;
    const rect = element.getBoundingClientRect();
    const style = getComputedStyle(element);
    return rect.width > 0 && rect.height > 0 && style.display !== 'none' && style.visibility !== 'hidden';
  };
  const isLoginWall = () => {
    const text = clean(document.body?.innerText || '');
    return /登录后查看|请先登录|登录抖音|验证码|安全校验|verify_check/.test(text) || /\/login/.test(location.pathname);
  };
  const scrollables = (side = 'all') => [...document.querySelectorAll('*')]
    .filter((element) => {
      if (!visible(element)) return false;
      const rect = element.getBoundingClientRect();
      if (side === 'left' && rect.left > innerWidth * 0.55) return false;
      if (side === 'right' && rect.right < innerWidth * 0.25) return false;
      return element.scrollHeight > element.clientHeight + 30 && element.clientHeight > 120;
    })
    .sort((a, b) => (b.clientHeight * b.clientWidth) - (a.clientHeight * a.clientWidth));
  const readAttribute = (node, names) => {
    for (const name of names) {
      const value = node?.getAttribute?.(name);
      if (value !== null && value !== undefined && String(value).trim()) return String(value);
    }
    return '';
  };
  const reactMessageMetadata = (box) => {
    const fiberProperty = Object.keys(box || {}).find(key => key.startsWith('__reactFiber'));
    let fiber = fiberProperty ? box[fiberProperty] : null;
    let key = '';
    let parsedContent = null;
    for (let depth = 0; fiber && depth < 10; fiber = fiber.return, depth += 1) {
      if (!key && fiber.key !== null && fiber.key !== undefined && String(fiber.key).trim()) key = String(fiber.key);
      const message = fiber.memoizedProps?.message || fiber.pendingProps?.message;
      if (!parsedContent && message?.parsedContent && typeof message.parsedContent === 'object') parsedContent = message.parsedContent;
    }
    return { key, parsedContent };
  };
  const messageType = (box) => {
    const html = String(box?.innerHTML || '');
    if (/MessageItemGroupNotice|GroupNotice/.test(html)) return 'group_notice';
    if (/MessageBoxRecalled|recallLayout/.test(html)) return 'recalled';
    if (/MessageItemUnsuport|unsupported/i.test(html)) return 'unsupported';
    if (/TextMessageTextpureText|message-text|messageText/.test(html)) return 'text';
    if (/MessageItemShareAweme|BulletBulletVideo|Aweme|Video/.test(html)) return 'video';
    if (/MessageItemImage|ImageMessage|Picture|Photo/.test(html)) return 'image';
    if (/MessageItemAudio|Voice|Audio/.test(html)) return 'voice';
    if (/MessageItemFile|FileMessage/.test(html)) return 'file';
    if (/MessageItemLive|LiveMessage/.test(html)) return 'live';
    if (/Emoji|Sticker/.test(html)) return 'sticker';
    if (/MessageItemShare|Card/.test(html)) return 'share';
    return 'unknown';
  };
  const typedContent = (box, type, metadata = {}) => {
    const textNodes = [...box.querySelectorAll('.TextMessageTextpureText, [class*="TextMessageTextpureText"], [data-e2e*="message-text"], [data-e2e*="messageText"]')]
      .filter(visible)
      .map(node => clean(node.textContent))
      .filter(Boolean);
    if (textNodes.length) return textNodes.join('\n');
    const exactSelectors = {
      group_notice: '.MessageItemGroupNoticeGroupNoticeBox, [class*="GroupNotice"]',
      recalled: '.MessageBoxRecalledrecallLayout, [class*="Recalled"]',
      unsupported: '.MessageItemUnsuportunsupport, [class*="Unsuport"], [class*="Unsupported"]',
    };
    const exact = exactSelectors[type] ? box.querySelector(exactSelectors[type]) : null;
    if (exact && clean(exact.innerText || exact.textContent)) return clean(exact.innerText || exact.textContent);
    const contentArea = box.querySelector('[data-e2e="msg-item-content"], [class*="MessageBoxContentactiveClickArea"], [class*="fullRowContent"]');
    const value = clean(contentArea?.innerText || contentArea?.textContent || '');
    const labels = {
      video: '[视频]', image: '[图片]', voice: '[语音]', file: '[文件]',
      live: '[直播]', sticker: '[表情]', share: '[分享]', unsupported: '[暂不支持的消息]',
    };
    const label = labels[type] || '';
    const parsed = metadata.parsedContent || {};
    const richValue = clean(parsed.content_title || parsed.title || parsed.content_name || value);
    if (label && richValue) return label + ' ' + richValue;
    if (label) return label;
    return richValue;
  };
  const extractMessageNodes = (container) => {
    const boxSelectors = [
      '.messageMessageBoxmessageBox',
      '[class*="messageMessageBoxmessageBox"]',
      '[data-e2e="msg-item"]',
    ];
    const boxes = [];
    for (const selector of boxSelectors) {
      for (const box of container.querySelectorAll(selector)) {
        if (visible(box) && !boxes.includes(box)) boxes.push(box);
      }
      if (boxes.length) break;
    }
    const result = [];
    for (const box of boxes) {
      const item = box.closest?.('[data-index], [data-item-index], [aria-posinset], [data-message-id], [data-msg-id]') || box;
      const metadata = reactMessageMetadata(box);
      const type = messageType(box);
      const content = typedContent(box, type, metadata);
      if (!content || content.length > 4000) continue;
      const senderNode = box.querySelector?.('.MessageBoxMessageTitleavatarName, [class*="MessageTitleavatarName"], [class*="sender"], [class*="Sender"], [data-e2e*="sender"], [class*="nickname"], [class*="Nickname"]');
      const timeNode = box.querySelector?.('.MessageBoxTimetimeLayout, time, [datetime], [class*="TimeLayout"]');
      const messageId = readAttribute(item, ['data-message-id', 'data-msg-id', 'data-id', 'data-e2e-id'])
        || readAttribute(box, ['data-message-id', 'data-msg-id', 'data-id', 'data-e2e-id'])
        || metadata.key;
      const virtualIndex = readAttribute(item, ['data-index', 'data-item-index', 'aria-posinset', 'data-key']);
      const sender = clean(senderNode?.textContent || readAttribute(item, ['data-sender', 'data-user-name', 'data-nickname']));
      const timestamp = clean(timeNode?.getAttribute?.('datetime') || timeNode?.textContent || '');
      result.push({ message_id: messageId, virtual_index: virtualIndex, sender, timestamp, message_type: type, content });
    }
    if (result.length) return result;

    // Selector fallback for future DOM variants that keep text nodes but rename the row wrapper.
    const nodes = [...container.querySelectorAll('[class*="TextMessageTextpureText"], [data-e2e*="message-text"], [data-e2e*="messageText"]')].filter(visible);
    for (const node of nodes) {
      const content = clean(node.textContent);
      if (!content || content.length > 4000) continue;
      const item = node.closest?.('[data-index], [data-item-index], [aria-posinset], [data-message-id], [data-msg-id]') || node.parentElement || node;
      const messageId = readAttribute(item, ['data-message-id', 'data-msg-id', 'data-id', 'data-e2e-id']);
      const virtualIndex = readAttribute(item, ['data-index', 'data-item-index', 'aria-posinset', 'data-key']);
      result.push({ message_id: messageId, virtual_index: virtualIndex, sender: '', timestamp: '', message_type: 'text', content });
    }
    return result;
  };
  const findMessageScroller = () => {
    const preferred = [
      '.messageMessageListlist',
      '[class*="messageMessageListlist"]',
      '[data-e2e*="message-list"]',
      '[data-e2e*="messageList"]',
    ];
    for (const selector of preferred) {
      const node = document.querySelector(selector);
      if (node && visible(node)) return node;
    }
    return scrollables('right').find((node) => {
      const rect = node.getBoundingClientRect();
      if (rect.left < innerWidth * 0.35) return false;
      if (node.closest?.('.componentsLeftPanelboxList, .conversationConversationListwrapper')) return false;
      return Boolean(node.querySelector?.('[data-e2e="msg-item-content"], [class*="messageMessageBox"]'));
    }) || null;
  };
  const conversationNodes = () => {
    const preferred = [
      '.conversationConversationItemwrapper',
      '[class*="conversationConversationItemwrapper"]',
      '[data-e2e*="conversation"]',
      '[class*="conversationItem"]',
    ];
    for (const selector of preferred) {
      const nodes = [...document.querySelectorAll(selector)].filter(visible);
      if (nodes.length) return nodes;
    }
    return [];
  };
  const conversationName = (node) => {
    const title = node.querySelector?.('.conversationConversationItemtitle')
      || node.querySelector?.('[data-e2e*="conversation-title"]')
      || node.querySelector?.('[class$="title"], [class$="Title"]');
    return clean(title?.textContent || node.getAttribute?.('aria-label') || node.textContent).slice(0, 200);
  };
  const conversationId = (node) => readAttribute(node, ['data-conversation-id', 'data-chat-id', 'data-id', 'data-key']);
  const conversationLists = () => {
    const nodes = conversationNodes();
    const parents = [];
    for (const node of nodes) {
      for (let current = node.parentElement, depth = 0; current && depth < 8; current = current.parentElement, depth += 1) {
        if (current.scrollHeight > current.clientHeight + 30 && current.clientHeight > 120) {
          if (!parents.includes(current)) parents.push(current);
          break;
        }
      }
    }
    return parents.length ? parents : scrollables('left').slice(0, 3);
  };
  const findConversation = (wanted) => {
    const needle = clean(wanted).toLowerCase();
    const nodes = conversationNodes();
    const exact = nodes.find(node => conversationName(node).toLowerCase() === needle);
    if (exact) return exact;
    const partial = nodes.filter(node => conversationName(node).toLowerCase().includes(needle));
    return partial.length === 1 ? partial[0] : null;
  };
  const clickConversation = (node) => {
    if (!node) return false;
    const target = node.querySelector?.('.conversationConversationItemrowArea2')
      || node.querySelector?.('.conversationConversationItemtitle')
      || node;
    target.scrollIntoView({ block: 'center' });
    const rect = target.getBoundingClientRect();
    const base = {
      bubbles: true,
      cancelable: true,
      composed: true,
      clientX: rect.x + rect.width / 2,
      clientY: rect.y + rect.height / 2,
      button: 0,
      view: window,
    };
    for (const type of ['pointerdown', 'mousedown', 'pointerup', 'mouseup', 'click']) {
      const EventClass = type.startsWith('pointer') && window.PointerEvent ? PointerEvent : MouseEvent;
      target.dispatchEvent(new EventClass(type, { ...base, buttons: type.endsWith('down') ? 1 : 0 }));
    }
    return true;
  };
  const locateConversation = async (wanted, maxScrolls) => {
    const visibleMatch = findConversation(wanted);
    if (visibleMatch) return clickConversation(visibleMatch);
    let lists = conversationLists();
    for (const list of lists) setScrollTop(list, 0);
    await sleep(180);
    let stagnant = 0;
    let previous = '';
    for (let attempt = 0; attempt < maxScrolls; attempt += 1) {
      const node = findConversation(wanted);
      if (node) return clickConversation(node);
      lists = conversationLists();
      if (!lists.length) break;
      const signature = lists.map(list => String(list.scrollTop)).join('|');
      stagnant = signature === previous ? stagnant + 1 : 0;
      if (stagnant >= 3) break;
      previous = signature;
      for (const list of lists) setScrollTop(list, Math.min(list.scrollHeight, list.scrollTop + Math.max(300, list.clientHeight * 0.8)));
      await sleep(180);
    }
    return false;
  };
`;

function pageScript(body) {
  return `(function () { ${COMMON} ${body} })()`;
}

export function buildChatListStepScript({ reset = false } = {}) {
  return pageScript(`
    const lists = conversationLists();
    if (${Boolean(reset)}) {
      const before = lists.map(list => list.scrollTop);
      for (const list of lists) setScrollTop(list, 0);
      return {
        state: isLoginWall() ? 'login_wall' : 'ok',
        chats: [],
        moved: before.some(value => value !== 0) || lists.length > 0,
        positions: lists.map(list => list.scrollTop),
        max_positions: lists.map(list => Math.max(0, list.scrollHeight - list.clientHeight)),
        diagnostics: { conversation_nodes: conversationNodes().length, scrollables: lists.length, reset: true },
      };
    }
    const chats = [];
    for (const node of conversationNodes()) {
      const name = conversationName(node);
      if (!name) continue;
      const text = clean(node.innerText || '');
      const id = conversationId(node);
      const time = clean(node.querySelector?.('time, [class$="timeStr"], [class$="TimeStr"]')?.textContent || '');
      const unread = /unread|未读/.test(String(node.className || '') + ' ' + text);
      chats.push({ chat_id: id, name, preview: text.replace(name, '').trim().slice(0, 300), time, unread });
    }
    const before = lists.map(list => list.scrollTop);
    for (const list of lists) setScrollTop(list, Math.min(list.scrollHeight, list.scrollTop + Math.max(300, list.clientHeight * 0.8)));
    const after = lists.map(list => list.scrollTop);
    return {
      state: isLoginWall() ? 'login_wall' : 'ok',
      chats,
      moved: after.some((value, index) => value !== before[index]),
      positions: after,
      max_positions: lists.map(list => Math.max(0, list.scrollHeight - list.clientHeight)),
      diagnostics: { conversation_nodes: conversationNodes().length, scrollables: lists.length },
    };
  `);
}

export function buildChatFindStepScript(group, { reset = false } = {}) {
  const safeGroup = JSON.stringify(String(group ?? ''));
  return pageScript(`
    const wanted = ${safeGroup};
    const lists = conversationLists();
    const visibleMatch = findConversation(wanted);
    if (visibleMatch) {
      clickConversation(visibleMatch);
      return { state: isLoginWall() ? 'login_wall' : 'ok', found: true, name: conversationName(visibleMatch) };
    }
    if (${Boolean(reset)}) {
      const beforeReset = lists.map(list => list.scrollTop);
      for (const list of lists) setScrollTop(list, 0);
      return {
        state: isLoginWall() ? 'login_wall' : 'ok',
        found: false,
        moved: beforeReset.some(value => value !== 0) || lists.length > 0,
        positions: lists.map(list => list.scrollTop),
        diagnostics: {
          conversation_nodes: conversationNodes().length,
          scrollables: lists.length,
          visible_names: conversationNodes().slice(0, 20).map(conversationName),
          wanted,
          reset: true,
        },
      };
    }
    const before = lists.map(list => list.scrollTop);
    for (const list of lists) setScrollTop(list, Math.min(list.scrollHeight, list.scrollTop + Math.max(300, list.clientHeight * 0.8)));
    const after = lists.map(list => list.scrollTop);
    return {
      state: isLoginWall() ? 'login_wall' : 'ok',
      found: false,
      moved: after.some((value, index) => value !== before[index]),
      positions: after,
      diagnostics: {
        conversation_nodes: conversationNodes().length,
        scrollables: lists.length,
        visible_names: conversationNodes().slice(0, 20).map(conversationName),
        wanted,
      },
    };
  `);
}

export function buildMessageSnapshotScript() {
  return pageScript(`
    const container = findMessageScroller();
    if (!container) return { state: isLoginWall() ? 'login_wall' : 'message_container_not_found', messages: [] };
    const messages = extractMessageNodes(container);
    return {
      state: messages.length ? 'ok' : 'message_loading',
      messages,
      scroll_top: container.scrollTop,
      scroll_height: container.scrollHeight,
      client_height: container.clientHeight,
      diagnostics: {
        message_boxes: container.querySelectorAll('.messageMessageBoxmessageBox, [class*="messageMessageBoxmessageBox"]').length,
        text_nodes: container.querySelectorAll('.TextMessageTextpureText, [class*="TextMessageTextpureText"]').length,
      },
    };
  `);
}

export function buildMessageScrollScript(position) {
  const safePosition = Number.isFinite(Number(position)) ? Math.max(0, Math.round(Number(position))) : 0;
  return pageScript(`
    const container = findMessageScroller();
    if (!container) return { state: isLoginWall() ? 'login_wall' : 'message_container_not_found', messages: [] };
    setScrollTop(container, ${safePosition});
    return { state: 'ok', scroll_top: container.scrollTop, scroll_height: container.scrollHeight, client_height: container.clientHeight };
  `);
}

// Kept as one-shot builders for adapter debugging and tests. Production commands
// use the step builders above so background tabs never hold one long evaluate call.
export function buildChatListScript(options = {}) {
  return buildChatListStepScript({ reset: options.reset !== false });
}

export function buildChatHistoryScript(options = {}) {
  const group = String(options.group ?? '');
  return pageScript(`
    const group = ${JSON.stringify(group)};
    const container = findMessageScroller();
    const messages = container ? extractMessageNodes(container).map(row => ({ ...row, chat_name: group })) : [];
    return {
      state: container ? (messages.length ? 'ok' : 'message_loading') : (isLoginWall() ? 'login_wall' : 'message_container_not_found'),
      group,
      messages,
      scroll_height: container?.scrollHeight ?? 0,
      client_height: container?.clientHeight ?? 0,
    };
  `);
}

export async function runChatScript(page, script) {
  let payload;
  try {
    payload = unwrapEvaluateResult(await page.evaluate(script));
  } catch (error) {
    throw new CommandExecutionError(`抖音群聊页面执行失败：${error instanceof Error ? error.message : String(error)}`);
  }
  if (!payload || typeof payload !== 'object') throw new CommandExecutionError('抖音群聊返回了无效页面数据');
  if (payload.state === 'login_wall') throw new AuthRequiredError('www.douyin.com', '抖音聊天页需要登录，请先在浏览器登录 www.douyin.com');
  return payload;
}

async function settle(page, milliseconds) {
  await page.wait(Math.max(0.1, Number(milliseconds || 200) / 1000));
}

async function readMessageSnapshot(page, retries = 10, delayMs = 250) {
  let result = await runChatScript(page, buildMessageSnapshotScript());
  for (let retry = 0; retry < retries && ['message_container_not_found', 'message_loading'].includes(result.state); retry += 1) {
    await settle(page, delayMs);
    result = await runChatScript(page, buildMessageSnapshotScript());
  }
  return result;
}

export async function collectChatList(page, options = {}) {
  const limit = Math.max(1, Math.min(5000, Number(options.limit ?? 100)));
  const maxScrolls = Math.max(1, Math.min(1000, Number(options['max-scrolls'] ?? options.max_scrolls ?? 60)));
  const found = new Map();
  let previousPositions = '';
  for (let attempt = 0; attempt < maxScrolls && found.size < limit; attempt += 1) {
    const result = await runChatScript(page, buildChatListStepScript({ reset: attempt === 0 }));
    if (result.state !== 'ok' || !Array.isArray(result.chats)) {
      throw new CommandExecutionError('群聊会话列表尚未有效加载');
    }
    for (const chat of result.chats ?? []) {
      const key = chat.chat_id || chat.name;
      if (key && !found.has(key)) found.set(key, chat);
    }
    if (!result.moved) break;
    const signature = (result.positions ?? []).join('|');
    if (signature === previousPositions) break;
    previousPositions = signature;
    await settle(page, 160);
  }
  if (!found.size) throw new CommandExecutionError('会话列表为空，尚未确认是无会话还是页面未加载');
  return [...found.values()].slice(0, limit);
}

function mergeChatSnapshots(snapshots, group, diagnostics = {}) {
  const ordered = [];
  const seen = new Set();
  let discoveryOrder = 0;
  for (const snapshot of snapshots) {
    for (const row of snapshot ?? []) {
      const key = row.message_id || (row.virtual_index
        ? `${row.virtual_index}\u0000${row.content}`
        : [row.sender, row.timestamp, row.content].join('\u0000'));
      if (seen.has(key)) continue;
      seen.add(key);
      ordered.push({ ...row, chat_name: group, __discovery_order: discoveryOrder++ });
    }
  }
  ordered.sort((left, right) => {
    const leftIndex = Number(left.virtual_index);
    const rightIndex = Number(right.virtual_index);
    if (Number.isFinite(leftIndex) && Number.isFinite(rightIndex) && leftIndex !== rightIndex) return rightIndex - leftIndex;
    return left.__discovery_order - right.__discovery_order;
  });
  for (const row of ordered) delete row.__discovery_order;
  return {
    state: ordered.length ? 'ok' : 'message_empty',
    messages: ordered,
    diagnostics: { ...diagnostics, messages: ordered.length },
  };
}

export async function collectChatHistory(page, options = {}) {
  const group = String(options.group ?? '').trim();
  const latestOption = options['latest-only'] ?? options.latest_only ?? options.latestOnly ?? false;
  const latestOnly = latestOption === true || ['1', 'true', 'yes', 'on'].includes(String(latestOption).toLowerCase());
  const maxFind = Math.max(1, Math.min(2000, Number(options['find-scrolls'] ?? options.find_scrolls ?? 80)));
  const settleMs = Math.max(50, Math.min(5000, Number(options['settle-ms'] ?? options.settle_ms ?? 250)));
  let foundGroup = false;
  let previousPositions = '';
  let lastFindResult = null;
  const findAttempts = [];
  for (let attempt = 0; attempt < maxFind; attempt += 1) {
    const result = await runChatScript(page, buildChatFindStepScript(group, { reset: attempt === 0 }));
    lastFindResult = result;
    findAttempts.push({
      attempt,
      moved: Boolean(result.moved),
      positions: result.positions ?? [],
      visible_names: result.diagnostics?.visible_names ?? [],
      reset: Boolean(result.diagnostics?.reset),
    });
    if (result.found) {
      foundGroup = true;
      break;
    }
    // A navigation can expose the shell before the virtual conversation list.
    // Keep polling instead of treating the first empty snapshot as a miss.
    const nodeCount = Number(result.diagnostics?.conversation_nodes ?? 0);
    if (nodeCount === 0 || Number(result.diagnostics?.scrollables ?? 0) === 0) {
      await settle(page, 400);
      continue;
    }
    const signature = (result.positions ?? []).join('|');
    if (!result.moved && signature === previousPositions) break;
    previousPositions = signature;
    await settle(page, 220);
  }
  if (!foundGroup) {
    return {
      state: 'group_not_found',
      messages: [],
      diagnostics: { ...(lastFindResult?.diagnostics ?? {}), attempts: findAttempts },
    };
  }

  await settle(page, 1200);
  // Douyin's chat virtual list is anchored in the opposite direction from a
  // conventional scroller: scrollTop=0 is the newest visible window. Watch
  // mode must pin to that edge instead of starting at the currently retained
  // historical position.
  if (latestOnly) {
    await runChatScript(page, buildMessageScrollScript(0));
    await settle(page, settleMs);
  }
  const first = await readMessageSnapshot(page, 12, 250);
  if (first.state !== 'ok') return first;

  if (latestOnly) {
    return mergeChatSnapshots([first.messages], group, {
      snapshots: 1,
      scroll_height: Number(first.scroll_height) || 0,
      latest_only: true,
      stop_reason: 'latest_window',
    });
  }

  const maxSteps = Math.max(1, Math.min(10000, Number(options['max-steps'] ?? options.max_steps ?? 400)));
  const step = Math.max(50, Math.min(5000, Number(options.step ?? 500)));
  const snapshots = [first.messages ?? []];
  let maxPosition = Math.max(0, Number(first.scroll_height) - Number(first.client_height));
  let stopReason = 'step_budget';
  let scrolls = 0;
  for (let i = 0; i < maxSteps; i += 1) {
    const position = Math.max(0, maxPosition - i * step);
    let snapshot;
    try {
      await runChatScript(page, buildMessageScrollScript(position));
      await settle(page, settleMs);
      snapshot = await readMessageSnapshot(page, 4, Math.max(100, settleMs));
    } catch (error) {
      error.partialMessages = mergeChatSnapshots(snapshots, group).messages;
      throw error;
    }
    if (snapshot.state !== 'ok') return { ...snapshot, messages: mergeChatSnapshots(snapshots, group).messages };
    if ((snapshot.messages ?? []).length) snapshots.push(snapshot.messages);
    maxPosition = Math.max(maxPosition, Number(snapshot.scroll_height) - Number(snapshot.client_height));
    scrolls += 1;
    if (position <= 0) { stopReason = 'visible_range'; break; }
  }
  if (!snapshots.length && first.messages?.length) snapshots.push(first.messages);
  if (!snapshots.length) {
    return { state: 'message_empty', messages: [], diagnostics: first.diagnostics ?? {} };
  }

  return mergeChatSnapshots(snapshots, group, {
    snapshots: snapshots.length,
    scroll_height: maxPosition,
    scrolls,
    stop_reason: stopReason,
  });
}

export function assertChatResult(result, group = '') {
  if (result.state === 'ok') return;
  if (result.state === 'group_not_found') {
    const names = Array.isArray(result.diagnostics?.visible_names) ? result.diagnostics.visible_names.slice(0, 8).join('、') : '';
    const trail = Array.isArray(result.diagnostics?.attempts)
      ? result.diagnostics.attempts.map(item => `${item.attempt}:${item.positions.join(',')}:${item.visible_names?.[0] ?? '-'}`).join(' -> ')
      : '';
    const hint = names ? `当前可见会话：${names}` : '群名需与抖音会话列表完全一致';
    throw new CommandExecutionError(`找不到抖音聊天：${group}`, `${hint}${trail ? `；扫描轨迹 ${trail}` : ''}；可先运行 opencli douyin chat-list`);
  }
  if (result.state === 'message_container_not_found') {
    throw new CommandExecutionError('抖音聊天页未找到消息滚动容器', '追加 --trace retain-on-failure 留存页面诊断');
  }
  if (result.state === 'message_loading' || result.state === 'message_empty') {
    throw new CommandExecutionError('抖音聊天已打开，但消息列表持续为空', '增加 --settle-ms 后重试；仍为空时追加 --trace retain-on-failure');
  }
  if (result.state === 'bad_args') throw new CommandExecutionError('抖音群聊名称为空');
  throw new CommandExecutionError(`抖音群聊采集状态异常：${String(result.state || 'unknown')}`);
}

export async function openChat(page) {
  await page.goto(CHAT_URL);
  await page.wait({ selector: '.conversationConversationItemwrapper', timeout: 8 }).catch(() => page.wait(1));
}
