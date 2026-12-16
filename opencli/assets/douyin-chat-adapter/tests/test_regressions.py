#!/usr/bin/env python3
"""媒体字段、安装保护及跨站隔离回归测试，不访问网络。"""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class IntegrationTests(unittest.TestCase):
    def test_json_stdout_separated_from_diagnostics(self):
        spec = importlib.util.spec_from_file_location("adapter_verify", ROOT / "scripts/verify.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        text = module.run(
            [sys.executable, "-c", "import sys; print('[1]'); print('update available', file=sys.stderr)"],
            cwd=ROOT,
        )
        self.assertEqual(json.loads(text), [1])
        with self.assertRaisesRegex(RuntimeError, "diagnostic"):
            module.run([sys.executable, "-c", "import sys; print('diagnostic', file=sys.stderr); sys.exit(2)"], cwd=ROOT)

    def test_media_source_bundle_and_install_preserve_fields(self):
        js = r'''
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const assert = require('node:assert/strict');
const root = process.argv[1];
let registration;
const events = [];
class ArgumentError extends Error {}
class CommandExecutionError extends Error {}
const item = {
  aweme_id: '7654554839217946228', aweme_type: 68, desc: '图文测试',
  images: [{width:720, height:960, url_list:['https://example.test/image.webp'],
    video:{play_addr:{url_list:['https://example.test/live.mp4']}}}],
  music:{duration:29,play_url:{url_list:['https://example.test/music.mp3']}}
};
const context = vm.createContext({
  URLSearchParams, ArgumentError, CommandExecutionError,
  Strategy:{COOKIE:'cookie',LOCAL:'local'}, browserOptions: [], cli: value => { registration = value; },
  runContent: async (_operation, kwargs, browserRead) => browserRead({goto:async()=>events.push('goto')},kwargs),
  browserFetch: async () => { events.push('fetch'); return {aweme_detail:item}; }
});
function load(relative) {
  const code = fs.readFileSync(path.join(root,relative),'utf8')
    .replace(/^import .*;\s*$/gm,'').replace(/^export /gm,'');
  vm.runInContext(code,context,{filename:relative});
}
load('_shared/aweme-id.js');
load('video-detail.js');
(async()=>{
  const result = await registration.func(
    {aweme_id:'https://www.douyin.com/note/7654554839217946228'});
  assert.deepEqual(events,['goto','fetch']);
  assert.equal(result[0].images[0].video_urls[0],'https://example.test/live.mp4');
  assert.equal(result[0].images[0].urls[0],'https://example.test/image.webp');
  assert.equal(result[0].music_url,'https://example.test/music.mp3');
  assert.equal(result[0].music_duration,29);
  assert.equal(result[0].aweme_type,68);
  assert.match(result[0].url,/\/note\//);
  item.images=[];
  const ordinary=await registration.func({aweme_id:item.aweme_id});
  assert.equal(ordinary[0].images.length,0);
  assert.match(ordinary[0].url,/\/video\//);
  console.log('MEDIA_FIELDS_OK');
})().catch(e=>{console.error(e);process.exitCode=1;});
'''
        with tempfile.TemporaryDirectory(prefix="opencli-regression-") as value:
            home = Path(value)
            target = home / ".opencli"
            other = target / "clis/qq/keep.txt"
            other.parent.mkdir(parents=True)
            other.write_text("必须保留", encoding="utf-8")
            env = {**os.environ, "HOME": str(home), "USERPROFILE": str(home), "OPENCLI_CONFIG_DIR": str(target), "PYTHONDONTWRITEBYTECODE": "1"}
            command = [sys.executable, str(ROOT / "scripts/install.py"), "--opencli-dir", str(target), "--no-verify"]
            self.run_command(command, env)
            installed = target / "clis/douyin"
            for folder in [ROOT / "additions/douyin", ROOT / "bundle/clis/douyin", installed]:
                result = self.run_command([shutil.which("node"), "-e", js, str(folder)], env)
                self.assertIn("MEDIA_FIELDS_OK", result.stdout)
            self.assertEqual(other.read_text(encoding="utf-8"), "必须保留")
            current = self.run_command(command, env)
            self.assertIn("already installed", current.stdout)
            changed = installed / "video-detail.js"
            original = changed.read_text(encoding="utf-8")
            changed.write_text(original + "\n// 本地改动\n", encoding="utf-8")
            refused = subprocess.run(command, capture_output=True, text=True, env=env)
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn("--force", refused.stderr)
            self.assertIn("本地改动", changed.read_text(encoding="utf-8"))
            self.run_command(command + ["--force"], env)
            self.assertEqual(changed.read_text(encoding="utf-8"), original)
            backups = list((target / "backups").rglob("video-detail.js"))
            self.assertTrue(any("本地改动" in p.read_text(encoding="utf-8") for p in backups))
            changed.unlink()
            missing = subprocess.run(command, capture_output=True, text=True, env=env)
            self.assertNotEqual(missing.returncode, 0)
            self.assertEqual(other.read_text(encoding="utf-8"), "必须保留")

    def run_command(self, command, env):
        result = subprocess.run(command, capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result


if __name__ == "__main__":
    unittest.main()
