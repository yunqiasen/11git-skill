import fs from 'node:fs';
import path from 'node:path';
import { randomUUID } from 'node:crypto';
import { getDataDir } from './chat-storage.js';

export function chatReceipt(operation, group = '') {
  const directory = path.join(getDataDir(), 'tasks', randomUUID());
  fs.mkdirSync(directory, { recursive: true, mode: 0o700 });
  const receipt = path.join(directory, 'receipt.json');
  const value = { protocol_version: 1, task_id: path.basename(directory), operation,
    group, status: 'running', items: [], completeness: { all_history: false },
    created_at: new Date().toISOString(), receipt };
  const save = changes => {
    Object.assign(value, changes, { updated_at: new Date().toISOString() });
    const temporary = path.join(directory, `.${randomUUID()}.tmp`);
    try {
      fs.writeFileSync(temporary, JSON.stringify(value, null, 2) + '\n', { mode: 0o600, flag: 'wx' });
      fs.renameSync(temporary, receipt);
    } finally {
      fs.rmSync(temporary, { force: true });
    }
    return value;
  };
  save({});
  return { value, save, fail(error) {
    const partial = value.status === 'partial';
    save({ status: partial ? 'partial' : 'interrupted', error: { code: error.code || 'CHAT_FAILED', message: error.message },
      completeness: { ...value.completeness, range_complete: false,
        stop_reason: partial ? value.completeness.stop_reason : error.code || 'CHAT_FAILED' } });
    error.hint = `${error.hint ? error.hint + '；' : ''}任务回执：${receipt}`;
    return error;
  } };
}
