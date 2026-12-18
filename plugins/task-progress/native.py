"""MCP Apps thread entrypoint. Use the host binding or a scoped capability."""

from pathlib import Path

HTML = Path(__file__).with_name("panel.html").read_text(encoding="utf-8")
URI = "ui://task-progress/thread-v2"
RESOURCE = {
    "uri": URI,
    "name": "Task Progress",
    "mimeType": "text/html;profile=mcp-app",
}
FIELDS = ("plan", "step", "check")
LEGACY_FIELDS = ("plan", "step", "test")


def descriptor(name, description, fields=()):
    properties = {key: {"type": "string", "minLength": 1} for key in (*fields, "view")}
    schema = {
        "type": "object",
        "properties": properties,
        "additionalProperties": False,
        "required": list(fields),
    }
    if fields:
        properties["test"] = dict(properties["check"], description="Legacy alias for check")
        schema["required"] = ["plan", "step"]
        schema["oneOf"] = [{"required": ["check"]}, {"required": ["test"]}]
    return {
        "name": name,
        "description": description,
        "inputSchema": schema,
        "annotations": {
            "readOnlyHint": not fields,
            "destructiveHint": False,
            "openWorldHint": False,
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    }


tools = [
    descriptor(
        "show_progress", "Only for an explicit native view request with no open or pending tracker. Pass showProgress from this chat’s planning or panel response as arguments on hosts without a thread binding."
    ),
    descriptor("panel_state", "Read the current chat checklist for the progress view."),
    descriptor(
        "panel_rerun", "Queue an automated rerun or an evidence recheck. Human checks require user confirmation.", FIELDS
    ),
]
tools[0].update(
    title="Task Progress",
    _meta={
        "ui": {"resourceUri": URI, "visibility": ["app", "model"]},
        "openai/ui": {"entrypoints": [{"type": "thread"}]},
    },
)

# The same HTML is used by the browser fallback. In the MCP iframe, route only
# the two existing panel requests through the host. No loopback access required.
BRIDGE = """
<script>
(() => {
  let seq=0, origin='*', handshake, view;
  const selectView=key=>{
    if(typeof key==='string' && key && !view) view=key;
  };
  const pending=new Map();
  const post=msg=>parent.postMessage({jsonrpc:'2.0', ...msg}, origin);
  function request(method,params) {
    const id=++seq;
    return new Promise((resolve,reject)=>{
      const timer=setTimeout(()=>{pending.delete(id);reject(Error('Host unavailable'))},10000);
      pending.set(id,reply=>{
        clearTimeout(timer);
        if(reply.error) reject(Error('Host request failed'));
        else resolve(reply.result);
      });
      post({method,params,id});
    });
  }
  function safeArea(context) {
    const insets=context?.safeAreaInsets;
    if(insets) document.documentElement.style.padding=['top','right','bottom','left']
      .map(edge=>Math.max(0,Number(insets[edge])||0)+'px').join(' ');
  }
  addEventListener('message',event=>{
    const msg=event.data;
    if(event.source!==parent || msg?.jsonrpc!=='2.0') return;
    if(origin!=='*' && origin!==event.origin) return;
    if(msg.method==='ui/notifications/tool-input') selectView(msg.params?.arguments?.view);
    if(msg.method==='ui/notifications/tool-result') {
      selectView(msg.params?._meta?.view);
      if(msg.params?.structuredContent?.plans && window.render) window.render(msg.params.structuredContent);
    }
    if(msg.method==='ui/notifications/host-context-changed') safeArea(msg.params);
    if(msg.method==='ui/resource-teardown') post({id:msg.id,result:{}});
    if(msg.method || !pending.has(msg.id)) return;
    if(event.origin && event.origin!=='null') origin=event.origin;
    pending.get(msg.id)(msg);
    pending.delete(msg.id);
  });
  async function connect() {
    const result=await request('ui/initialize',{
      appInfo:{name:'Task Progress',version:'0.4.0'},
      protocolVersion:'2026-01-26',appCapabilities:{availableDisplayModes:['fullscreen','inline']}
    });
    post({method:'ui/notifications/initialized',params:{}});
    safeArea(result.hostContext);
  }
  window.fetch=async (path,options={})=>{
    const rerun=path==='rerun' && options.method==='POST';
    if(!rerun && path!=='state') throw Error('Unknown operation');
    if(!handshake) handshake=connect().catch(error=>{handshake=null;throw error});
    await handshake;
    const result=await request('tools/call',{
      name:rerun?'panel_rerun':'panel_state',
      arguments:{...(rerun?JSON.parse(options.body):{}),...(view?{view}:{})}
    });
    return new Response(JSON.stringify(result.structuredContent||{}),{
      status:result.isError?409:200,headers:{'Content-Type':'application/json'}
    });
  };
})();
</script>
"""


def handle(method, params, dispatch, scoped=None):
    if method == "resources/list":
        return {"resources": [RESOURCE]}
    if method == "resources/templates/list":
        return {"resourceTemplates": []}
    if method == "resources/read" and params.get("uri") == URI:
        html = HTML
        return {
            "contents": [
                {
                    **RESOURCE,
                    "text": html.replace("<script>", BRIDGE + "<script>", 1),
                    "_meta": {
                        "openai/ui": {
                            "availableDisplayModes": ["fullscreen", "inline"],
                            "preferredDisplayMode": "fullscreen",
                        }
                    },
                }
            ]
        }
    if method != "tools/call" or params.get("name") not in [t["name"] for t in tools]:
        return None
    name = params["name"]
    args = params.get("arguments", {})
    if not isinstance(args, dict):
        return error("Invalid progress panel input.")
    args = args.copy()
    key = args.pop("view", None)
    if "view" in params.get("arguments", {}) and (not isinstance(key, str) or not key or not scoped):
        return error("Invalid progress view.")
    fields = ()
    if name == "panel_rerun":
        fields = LEGACY_FIELDS if "test" in args else FIELDS
    if (
        not isinstance(args, dict)
        or set(args) != set(fields)
        or any(not isinstance(x, str) or not x.strip() for x in args.values())
    ):
        return error("Invalid progress panel input.")
    try:
        action = "rerun" if fields else "state"
        state = scoped(key, action, args) if key else dispatch(action, args)
    except Exception:
        return error(
            "Progress unavailable. Open the local panel link in the intended chat."
        )
    return {
        "content": [
            {"type": "text", "text": "Rerun queued." if fields else "Task Progress"}
        ],
        "structuredContent": state,
        **({"_meta": {"view": key}} if key else {}),
    }


def error(message):
    return {"isError": True, "content": [{"type": "text", "text": message}]}
