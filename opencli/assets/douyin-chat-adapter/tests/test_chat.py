import json
from pathlib import Path
import subprocess
import unittest

from cli_case import CliCase


NODE_RUNNER = r'''
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const root = process.argv[1];
const fixture = JSON.parse(process.argv[2]);
const registry = await import(pathToFileURL(path.join(root,'node_modules/@jackwener/opencli/dist/src/registry-api.js')));
await import(pathToFileURL(path.join(root,'clis/douyin',fixture.command+'.js')));
const command = registry.getRegistry().get('douyin/'+fixture.command);
let i=0;
let now=Date.now();
Date.now=()=>now;
const page = { goto:async()=>{},wait:async seconds=>{if(typeof seconds==='number') now+=seconds*1000;},evaluate:async()=>{
  const result=fixture.responses[i++];
  if(!result) throw new Error('fixture exhausted');
  if(result.error) throw new Error(result.error);
  return result;
}};
try { const rows=await command.func(page,fixture.args); console.log(JSON.stringify(rows)); }
catch(error){ console.error(JSON.stringify({code:error.code,message:error.message,hint:error.hint}));process.exitCode=error.exitCode||1; }
'''


class ChatTests(CliCase):
    def command(self, fixture, expected=0):
        self.rows("status")
        result=subprocess.run(["node","--input-type=module","-e",NODE_RUNNER,str(self.config_dir),json.dumps(fixture)],
                              env=self.env,capture_output=True,text=True,timeout=30)
        self.assertEqual(result.returncode,expected,result.stdout+result.stderr)
        return result

    def test_history_metadata_never_claims_all_platform_history(self):
        message={"message_id":"m1","virtual_index":"1","sender":"甲","timestamp":"昨天","message_type":"text","content":"讨论测试"}
        fixture={"command":"chat-history","args":{"group":"测试群","latest-only":True,"with-meta":True},
                 "responses":[{"state":"ok","found":True},{"state":"ok"},
                              {"state":"ok","messages":[message],"scroll_height":100,"client_height":100}]}
        report=json.loads(self.command(fixture).stdout)[0]
        self.assertEqual(report["status"],"completed")
        self.assertFalse(report["completeness"]["all_history"])
        self.assertEqual(report["completeness"]["stop_reason"],"latest_window")
        self.assertEqual(report["items"][0]["timestamp"],"昨天")
        self.command(fixture)
        rows=self.rows("chat-search","讨论")
        self.assertEqual(len(rows),1)

    def test_watch_interruption_keeps_new_messages_and_receipt(self):
        message={"message_id":"new1","sender":"甲","timestamp":"刚刚","content":"监听内容"}
        fixture={"command":"chat-watch","args":{"group":"测试群","duration":10,"interval":1,"with-meta":True},
                 "responses":[{"state":"ok","found":True},{"state":"ok"},
                              {"state":"ok","messages":[message]}, {"error":"browser closed"}]}
        self.command(fixture,expected=1)
        tasks=list((self.config_dir/"data/douyin-chat/tasks").glob("*/receipt.json"))
        self.assertEqual(len(tasks),1)
        report=json.loads(tasks[0].read_text())
        self.assertEqual(report["status"],"interrupted")
        self.assertEqual(report["items"][0]["message_id"],"new1")
        self.assertEqual(len(self.rows("chat-search","监听内容")),1)

    def test_history_budget_reports_partial_not_all(self):
        message={"message_id":"m2","sender":"乙","content":"较早消息"}
        fixture={"command":"chat-history","args":{"group":"测试群","max-steps":1,"step":50,"with-meta":True},
                 "responses":[{"state":"ok","found":True},
                              {"state":"ok","messages":[message],"scroll_height":500,"client_height":100},
                              {"state":"ok"},
                              {"state":"ok","messages":[message],"scroll_height":500,"client_height":100}]}
        self.command(fixture,expected=1)
        self.assertEqual(len(self.rows("chat-search","较早消息")),1)
        report=json.loads(next((self.config_dir/"data/douyin-chat/tasks").glob("*/receipt.json")).read_text())
        self.assertEqual(report["status"],"partial")
        self.assertEqual(report["completeness"]["stop_reason"],"step_budget")

    def test_history_failure_preserves_prior_snapshots(self):
        message={"message_id":"saved-before-error","sender":"甲","content":"故障前取得的消息"}
        fixture={"command":"chat-history","args":{"group":"测试群","max-steps":4,"step":50,"with-meta":True},
                 "responses":[{"state":"ok","found":True},
                              {"state":"ok","messages":[message],"scroll_height":500,"client_height":100},
                              {"state":"ok"},
                              {"state":"ok","messages":[message],"scroll_height":500,"client_height":100},
                              {"error":"browser closed"}]}
        self.command(fixture,expected=1)
        report=json.loads(next((self.config_dir/"data/douyin-chat/tasks").glob("*/receipt.json")).read_text())
        self.assertEqual(report["items"][0]["message_id"],"saved-before-error")
        self.assertEqual(len(self.rows("chat-search","故障前")),1)

    def test_login_wall_and_missing_list_are_not_empty_success(self):
        self.command({"command":"chat-list","args":{},"responses":[{"state":"login_wall"}]},expected=77)
        self.command({"command":"chat-list","args":{},"responses":[{"state":"message_container_not_found","chats":[],"moved":False}]},expected=1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
