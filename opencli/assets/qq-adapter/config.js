// Show portable QQ/NapCat adapter configuration without calling QQ.
import { cli, Strategy } from '@jackwener/opencli/registry';
import { connectionInfo } from './_napcat.js';

cli({
  site: 'qq',
  name: 'config',
  access: 'read',
  description: 'Show QQ/NapCat profile, endpoint candidates, timezone, and token state',
  domain: '127.0.0.1',
  strategy: Strategy.LOCAL,
  browser: false,
  args: [],
  columns: ['profile_path', 'profile_loaded', 'active_base', 'bases', 'token_set', 'timezone', 'timeout_ms'],
  func: async () => {
    const info = connectionInfo();
    return [{ ...info, bases: info.bases.join(', ') }];
  },
});
