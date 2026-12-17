"""Read Codex discovery via the public app-server protocol."""

import json, subprocess, os, sys


def probe(background=False):
    p = subprocess.Popen(
        ["codex", "app-server"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )

    def send(method, params, i=None):
        msg = dict(method=method, params=params)
        if i:
            msg["id"] = i
        print(json.dumps(msg), file=p.stdin, flush=True)
        if i:
            for line in p.stdout:
                result = json.loads(line)
                if result.get("id") == i:
                    return result.get("result", result)

    try:
        send(
            "initialize",
            dict(
                clientInfo=dict(name="task-progress-check", title="Check", version="1"),
                capabilities=dict(experimentalApi=True),
            ),
            1,
        )
        send("initialized", {})
        for group in send("hooks/list", {"cwds": [os.getcwd()]}, 2)["data"]:
            for hook in group["hooks"]:
                if hook.get("pluginId") == "task-progress@task-progress-local":
                    print("Activation hook", hook["trustStatus"])
        thread = send(
            "thread/start",
            dict(
                cwd=os.getcwd(),
                ephemeral=True,
                approvalPolicy="never",
                sandbox="read-only",
            ),
            4,
        )
        tid = thread["thread"]["id"]
        data = send("mcpServerStatus/list", {"threadId": tid}, 3)
        found = False
        for srv in data.get("data", []):
            if srv.get("name") == "progress":
                found = set(srv.get("tools", {})) >= {
                    "progress",
                    "show_progress",
                    "panel_state",
                    "panel_rerun",
                }
                print(srv["name"], list(srv.get("tools", {})))
        if not found:
            raise SystemExit(
                "Task Progress tools unavailable. See docs/troubleshooting.md."
            )
        view = {}
        checks = [("progress", dict(action="state", chat=tid))]
        if not background:
            checks.extend([("progress", dict(action="panel", chat=tid)), ("show_progress", view)])
        for i, (name, args) in enumerate(checks, 5):
            response = send(
                "mcpServer/tool/call",
                dict(threadId=tid, server="progress", tool=name, arguments=args),
                i,
            )
            if name == "progress":
                if response.get("isError") or "content" not in response:
                    raise SystemExit("State read failed. See docs/troubleshooting.md.")
                snapshot = json.loads(response["content"][0]["text"])
                if args["action"] == "panel":
                    view.update(snapshot["showProgress"])
                    continue
                if snapshot.get("plans") != [] or snapshot.get("requests") != []:
                    raise SystemExit("Unexpected data in a fresh session.")
                print("progress", snapshot)
            else:
                if response.get("structuredContent", {}).get("plans") != []:
                    raise SystemExit("Scoped native read failed.")
                print(
                    name,
                    (
                        "Progress unavailable. Use the local browser panel."
                        if response.get("isError") or "content" not in response
                        else "Native tool responded."
                    ),
                )
    finally:
        p.terminate()
        p.wait(timeout=5)
        p.stdin.close()
        p.stdout.close()


if __name__ == "__main__":
    probe(background="--background" in sys.argv)
