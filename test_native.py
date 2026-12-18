"""Native entrypoint contract tests. The simulated parent is not a Desktop smoke test."""

import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).parent / "plugins/task-progress"))
import native


def call(name, args, dispatch):
    return native.handle("tools/call", {"name": name, "arguments": args}, dispatch)


class Panel(unittest.TestCase):
    def test_thread_entrypoint(self):
        meta = native.tools[0]["_meta"]
        self.assertEqual(meta["openai/ui"]["entrypoints"], [{"type": "thread"}])
        params = {"uri": meta["ui"]["resourceUri"]}
        (item,) = native.handle("resources/read", params, None)["contents"]
        self.assertEqual(item["mimeType"], "text/html;profile=mcp-app")
        self.assertLess(
            item["text"].index("ui/initialize"), item["text"].index("fetch('state'")
        )
        dispatch = Mock(return_value={"plans": []})
        self.assertEqual(
            call("show_progress", {}, dispatch)["structuredContent"], {"plans": []}
        )
        dispatch.assert_called_once_with("state", {})

    def test_native_check_controls(self):
        doc = native.handle("resources/read", {"uri": native.URI}, None)["contents"][0]["text"]
        self.assertIn("version:'0.4.0'", doc)
        self.assertIn("Recheck", doc)
        self.assertIn("等待人工確認", doc)
        self.assertIn("scripts/confirm.py --help", doc)
        dispatch = Mock()
        self.assertTrue(call("panel_rerun", dict(plan="a", step="b", test="c", confirmed=True), dispatch)["isError"])
        dispatch.assert_not_called()

    def test_native_check_alias(self):
        schema = native.tools[2]["inputSchema"]
        self.assertEqual(schema["oneOf"], [{"required": ["check"]}, {"required": ["test"]}])
        args = dict(plan="p", step="s", check="t")
        dispatch = Mock(return_value={})
        for invalid in (dict(plan="p", step="s"), dict(args, test="other")):
            self.assertTrue(call("panel_rerun", invalid, dispatch)["isError"])
        dispatch.assert_not_called()
        call("panel_rerun", args, dispatch)
        dispatch.assert_called_once_with("rerun", args)

    def test_no_cross_chat_fallback(self):
        dispatch = Mock(side_effect=RuntimeError("internal details"))
        self.assertTrue(call("panel_state", {"chat": "other"}, dispatch)["isError"])
        dispatch.assert_not_called()
        reply = call("panel_state", {}, dispatch)
        self.assertTrue(reply["isError"])
        self.assertNotIn("internal details", str(reply))
        dispatch.assert_called_once_with("state", {})

    def test_queue_ids_only(self):
        args = dict(plan="p", step="s", test="t")
        dispatch = Mock(return_value={})
        self.assertTrue(
            call("panel_rerun", dict(args, command="foo"), dispatch)["isError"]
        )
        call("panel_rerun", args, dispatch)
        dispatch.assert_called_once_with("rerun", args)

    @unittest.skipUnless(
        shutil.which("node"), "Node needed to exercise iframe transport"
    )
    def test_iframe_bridge(self):
        bridge = native.BRIDGE.split("<script>")[1].split("</script>")[0]
        subprocess.run(
            [
                "node",
                "-e",
                """
const assert=require('node:assert/strict');
let listener;
const calls=[];
global.window=global;
global.addEventListener=(name,fn)=>{listener=fn};
global.parent={postMessage(msg) {
  calls.push(msg);
  if(!msg.id)return;
  const data={jsonrpc:'2.0',id:msg.id,result:{structuredContent:{plans:[]}}};
  listener({data:{...data,error:{}},source:{},origin:'https://bad.example'});
  listener({data,source:parent,origin:'https://host.example'});
}};
"""
                + bridge
                + """
(async()=>{
  assert.deepEqual(await (await fetch('state')).json(),{plans:[]});
  const args={plan:'a',step:'b',test:'c'};
  await fetch('rerun',{method:'POST',body:JSON.stringify(args)});
  assert.deepEqual(calls.map(c=>c.method),['ui/initialize','ui/notifications/initialized','tools/call','tools/call']);
  assert.equal(calls[2].params.name,'panel_state');
  assert.deepEqual(calls[3].params,{name:'panel_rerun',arguments:args});
  await assert.rejects(fetch('https://bad.example/'));
  listener({source:parent,origin:'https://host.example',data:{jsonrpc:'2.0',method:'ui/notifications/tool-result',params:{_meta:{view:'fixture'}}}});
  await fetch('state');
  await fetch('rerun',{method:'POST',body:JSON.stringify(args)});
  assert.deepEqual(calls[4].params.arguments,{view:'fixture'});
  assert.deepEqual(calls[5].params.arguments,{...args,view:'fixture'});
})();
""",
            ],
            check=True,
            timeout=5,
        )
