"""Local MCP stdio service. No test command is ever executed by this process."""

import hashlib, json, os, re, secrets, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer
import engine
import native

ROOT = Path(__file__).parent
# Existing chats outlive the versioned plugin directory during an upgrade.
PANEL_HTML = (ROOT / "panel.html").read_bytes()
# The host filters CODEX_HOME out of stdio environments. Resolve the installed home.
HOME = next(
    (
        p.parent.parent
        for p in ROOT.parents
        if p.name == "cache" and p.parent.name == "plugins"
    ),
    None,
)
DATA = (
    HOME or Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
) / "task-progress"
BOUND = os.environ.get("CODEX_THREAD_ID")
views = {}
# The next inventory may reopen a closed tracker once per new planning request.
preflight = set()
# Each process can serve multiple chats. An unbound iframe must prove which
# view it belongs to on every read and rerun, including after a tab switch.
native_keys = {}
native_chats = {}


def native_key(chat):
    if chat not in native_keys:
        key = secrets.token_urlsafe(32)
        native_keys[chat] = key
        native_chats[key] = chat
    return native_keys[chat]


def dispatch(chat, action, payload):
    if not isinstance(chat, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", chat):
        raise ValueError("Use the current session ID supplied by the local hook.")
    if BOUND and chat != BOUND:
        raise ValueError("Session mismatch")
    DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
    return engine.public_state(engine.apply(DATA / "plans.sqlite", chat, action, payload))


def tab_path(chat):
    # Stable across stdio restarts. This label cannot authorize a request.
    digest = hashlib.sha256(chat.encode()).hexdigest()[:32]
    return "/task-progress/" + digest + "/"


def panel_target(chat, url, tabs):
    """Match only this chat's loopback tracker. Prefer a live URL over a stale one."""
    target = {"type": "browser", "url": url}
    if tabs is None:
        return None, "inspect"
    if not isinstance(tabs, list):
        raise ValueError("Expected a list of tracker tabs")
    pattern = r"http://127[.]0[.]0[.]1:[0-9]{1,5}" + tab_path(chat) + r"[a-zA-Z0-9_-]{43}/"
    stale = None
    for tab in tabs:
        if not isinstance(tab, dict):
            raise ValueError("Invalid tracker tab")
        address = tab.get("url")
        if not isinstance(address, str) or not re.fullmatch(pattern, address):
            continue
        tab_id = tab.get("providerTabId")
        if not isinstance(tab_id, str) or not tab_id.strip():
            tab_id = None
        if address == url:
            return ({"type": "browser", "tabId": tab_id} if tab_id else None), "reuse"
        if stale is None:
            stale = ({**target, "tabId": tab_id} if tab_id else None, "reconnect")
    return stale or (target, "open")


class LoopbackHTTPServer(ThreadingHTTPServer):
    def server_bind(self):
        # HTTPServer calls getfqdn even for 127.0.0.1. Keep startup local
        # on Macs whose resolver stalls on reverse lookups.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def open_view(chat):
    if chat in views:
        return views[chat][1]
    prefix = tab_path(chat) + secrets.token_urlsafe(32) + "/"

    class Panel(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def setup(self):
            super().setup()
            self.connection.settimeout(5)

        def respond(self, code, data, fmt="application/json"):
            body = data if isinstance(data, bytes) else json.dumps(data).encode()
            self.send_response(code)
            self.send_header("Content-Type", fmt + "; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'",
            )
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if (
                self.headers.get("Host") != host
                or self.headers.get("Origin", origin) != origin
                or self.headers.get("Sec-Fetch-Site") in ("cross-site", "same-site")
            ):
                return self.respond(403, {})
            try:
                if self.command == "GET":
                    if self.path == prefix:
                        return self.respond(
                            200, PANEL_HTML, "text/html"
                        )
                    if self.path == prefix + "state":
                        data = dispatch(chat, "state", {})
                        if self.headers.get("X-Progress-Rendered") == "1":
                            http.last_render = time.monotonic()
                        return self.respond(200, data)
                elif (
                    self.path == prefix + "rerun"
                    and self.headers.get("Origin") == origin
                ):
                    n = int(self.headers.get("Content-Length", "0"))
                    if (
                        0 < n <= 8192
                        and self.headers.get_content_type() == "application/json"
                    ):
                        ids = json.loads(self.rfile.read(n))
                        if isinstance(ids, dict) and set(ids) in (
                            {"plan", "step", "check"}, {"plan", "step", "test"}
                        ):
                            dispatch(chat, "rerun", ids)
                            return self.respond(200, {"queued": True})
            except (ValueError, TypeError):
                return self.respond(400, {})
            self.respond(404, {})

        do_POST = do_GET

    http = LoopbackHTTPServer(("127.0.0.1", 0), Panel)
    http.last_render = None
    host = "127.0.0.1:" + str(http.server_port)
    origin = "http://" + host
    views[chat] = (http, origin + prefix)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    return origin + prefix


TOOL = dict(
    name="progress",
    description="""Task Progress for multi-step work. Scope to current Codex chat. First call planning {title} before drafting steps. Before project work always resolve panel with a fresh inventory, including after a previous render. On Desktop inspect current chat tabs FIRST. Reuse the matching tracker, even after restart. Pass panel payload {tabs:[{providerTabId,url}]} for tracker candidates only. Never open twice or retry queued requests. Use panel to reopen. Include pending:true for a queued open or nativePresent:true for an existing native tracker. Only for an explicit background request on this task pass both background:true and userRequestedBackground:true. Never inherit this from prior tasks. cancel_planning clears abandoned drafts.
create {id,title,steps:[{id,title,checks?:[{id,title,kind,mode,expected,command?,safe?}]}]} 3-7 steps. Select checks per step only when useful. Prefer existing checks. Use exact test IDs for automated checks.
unit, integration, e2e, regression require mode automated and command. visual, performance, security, review, validation, research use evidence or automated. manual requires human. Only mark automated checks safe if repeatable and isolated.
step {plan,step,status,evidence?} requires all checks passed plus evidence. result {plan,step,check,run,revision,status,evidence,reference?} requires named output for automated or actual observation and separate reference for evidence. Human approval only through the user's terminal. Never confirm on their behalf.
Statuses running,passed,failed,blocked,skipped. revise {plan,step,title?,checks?,invalidate?:[check IDs],remove?:[sorted IDs]}. Legacy tests/test are aliases, never count twice.
rerun {plan,step,check} queues only. Consult progress skill.""",
    inputSchema={
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": [
                    "state",
                    "planning",
                    "cancel_planning",
                    "panel",
                    "create",
                    "step",
                    "result",
                    "revise",
                    "rerun",
                ],
            },
            "chat": {
                "type": "string",
                "description": "Session ID from the current prompt hook if needed",
            },
            "payload": {"type": "object", "additionalProperties": True},
        },
        "required": ["action"],
        "additionalProperties": False,
    },
)


def rpc(method, params):
    if method == "initialize":
        return dict(
            protocolVersion=params.get("protocolVersion", "2025-06-18"),
            capabilities={"resources": {}, "tools": {}},
            serverInfo=dict(name="task-progress", version="0.4.0"),
        )
    if method == "ping":
        return {}
    if method == "tools/list":
        return dict(tools=[TOOL] + native.tools)
    if method == "tools/call" and params.get("name") == "progress":
        args = params.get("arguments", {})
        chat = args.get("chat", BOUND)
        action = args["action"]
        out = dispatch(
            chat, "state" if action == "panel" else action, args.get("payload", {})
        )
        payload = args.get("payload", {})
        background = payload.get("background") is True
        if action in ("planning", "cancel_planning", "create", "revise"):
            preflight.discard(chat)
        if action == "planning":
            if not background:
                preflight.add(chat)
            elif payload.get("userRequestedBackground") is True:
                out.update(tabAction="background", next="Track without opening or focusing tabs.")
            else:
                out.update(tabAction="confirm", next=(
                    "Check the current task request before work. Repeat planning without background "
                    "by default. Only for explicit background execution repeat with both "
                    "background:true and userRequestedBackground:true. Do not ask the user."
                ))
        if not background and action in ("planning", "panel", "create", "revise"):
            if action == "panel":
                out = {}
            out["showProgress"] = {"view": native_key(chat)}
            try:
                url = open_view(chat)
                last = views[chat][0].last_render
                recent = last is not None and time.monotonic() - last < 8
                tabs = args.get("payload", {}).get("tabs") if action == "panel" else None
                target, mode = panel_target(chat, url, tabs)
                if action == "panel" and tabs is not None:
                    fresh = chat in preflight
                    suppressed = (payload.get("pending") is True or
                                  (payload.get("nativePresent") is True and mode == "open"))
                    if suppressed or (mode == "open" and last is not None and not fresh
                                      and payload.get("reopen") is not True):
                        mode, target = "update", None
                    if not suppressed:
                        preflight.discard(chat)
                elif action in ("create", "revise"):
                    mode, target = "update", None
                notice = {
                    "inspect": "Before project work list current chat iab and mcpapps tabs. Call panel with tracker tabs (tabs:[] if missing), pending and nativePresent before open_in_codex. Never assume a past render is visible.",
                    "reuse": "Reuse the existing tab without reloading. Focus only by providerTabId if needed.",
                    "reconnect": "Navigate the matching tab in place to url. Never open a second tab.",
                    "open": "No matching tracker. Request one tab only if none is pending and the user has not dismissed it.",
                    "update": "Update in place. Do not open or focus another tab.",
                }[mode]
                out.update(
                    recentRender=recent, url=url, tabPath=tab_path(chat), tabAction=mode,
                    openInCodex={"placement": "right", "target": target} if target else None,
                    next=notice + " Treat any queued open_in_codex request as pending. Never follow it with another open or show_progress. Use chat if hidden.",
                )
            except OSError:
                out["next"] = (
                    "Browser unavailable. Keep steps in chat. Never automatically open a native panel."
                )
        return {
            "content": [dict(type="text", text=json.dumps(out, ensure_ascii=False))]
        }
    return native.handle(
        method, params, lambda action, payload: dispatch(BOUND, action, payload),
        lambda key, action, payload: dispatch(native_chats[key], action, payload),
    )


def rpc_error(request_id, code, message):
    return dict(jsonrpc="2.0", id=request_id, error=dict(code=code, message=message))


def invalid_constant(_):
    raise ValueError("Non-finite JSON constant")


def handle_line(line):
    """Return one JSON-RPC response. Notifications never mutate progress."""
    try:
        msg = json.loads(line.decode("utf-8"), parse_constant=invalid_constant)
    except (ValueError, RecursionError):
        return rpc_error(None, -32700, "Parse error")

    if (
        not isinstance(msg, dict)
        or msg.get("jsonrpc") != "2.0"
        or not isinstance(msg.get("method"), str)
        or ("id" in msg and type(msg["id"]) not in (str, int))
    ):
        return rpc_error(None, -32600, "Invalid request")
    if "id" not in msg:
        return None

    request_id, method, params = msg["id"], msg["method"], msg.get("params", {})
    if not isinstance(params, dict):
        return rpc_error(request_id, -32602, "Expected object parameters")
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments", {})
        if not isinstance(name, str) or not isinstance(args, dict):
            return rpc_error(
                request_id, -32602, "Expected tool name and object arguments"
            )
        if name == "progress":
            schema = TOOL["inputSchema"]["properties"]
            if (
                args.get("action") not in schema["action"]["enum"]
                or set(args).difference(schema)
                or ("chat" in args and not isinstance(args["chat"], str))
                or not isinstance(args.get("payload", {}), dict)
            ):
                return rpc_error(request_id, -32602, "Invalid progress arguments")
    if method == "resources/read" and not isinstance(params.get("uri"), str):
        return rpc_error(request_id, -32602, "Expected resource URI")
    try:
        result = rpc(method, params)
    except ValueError as error:
        if method != "tools/call":
            return rpc_error(request_id, -32602, "Invalid parameters")
        # Keep actionable validation messages in the MCP tool result.
        result = native.error(str(error))
    except Exception:
        # Local filesystem and database details must stay out of responses.
        return rpc_error(request_id, -32603, "Internal error")

    if result is None:
        if method == "tools/call":
            return rpc_error(request_id, -32602, "Unknown tool")
        if method == "resources/read":
            return rpc_error(request_id, -32002, "Resource not found")
        return rpc_error(request_id, -32601, "Method not found")
    return dict(jsonrpc="2.0", id=request_id, result=result)


if __name__ == "__main__":
    os.umask(0o077)
    for line in sys.stdin.buffer:
        response = handle_line(line)
        if response is not None:
            print(json.dumps(response), flush=True)
