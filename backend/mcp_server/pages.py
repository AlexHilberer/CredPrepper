"""The few pages a person sees while connecting an assistant: sign in (development only), allow or
deny, and a refusal.
"""

import html

from starlette.responses import HTMLResponse

STYLE = """
<style>
:root {
  --bg: #f6f7f9; --card: #fff; --fg: #1d2330; --muted: #5b6475; --line: #dde1e8;
  --accent: #9a5b00; --danger: #b3261e; color-scheme: light dark;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #121418; --card: #1a1d23; --fg: #e6e8ec; --muted: #9aa2b1; --line: #2d323c;
    --accent: #f2b84b; --danger: #ff6b6b;
  }
}
* { box-sizing: border-box; }
body {
  margin: 0; min-height: 100vh; display: grid; place-items: center; padding: 16px;
  background: var(--bg); color: var(--fg); font: 16px/1.55 system-ui, sans-serif;
}
main { width: min(480px, 100%); background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 24px; }
h1 { margin: 0 0 8px; font-size: 1.3rem; }
p { margin: 8px 0; color: var(--muted); }
strong { color: var(--fg); }
form { display: grid; gap: 12px; margin-top: 16px; }
label { display: grid; gap: 4px; font-size: 0.9rem; }
input {
  padding: 10px; border-radius: 8px; border: 1px solid var(--line);
  background: var(--bg); color: var(--fg); font: inherit;
}
.row { display: flex; gap: 12px; flex-wrap: wrap; }
.row form { margin: 0; flex: 1; }
button {
  width: 100%; padding: 10px 14px; border-radius: 999px; border: 1px solid var(--line);
  background: transparent; color: var(--fg); font: 600 1rem system-ui, sans-serif; cursor: pointer;
}
button.allow { background: var(--accent); border-color: var(--accent); color: #fff; }
@media (prefers-color-scheme: dark) { button.allow { color: #111; } }
.error { color: var(--danger); }
p.host { padding: 12px; border: 2px solid var(--accent); border-radius: 8px; color: var(--fg); }
p.host code { font-size: 1.1rem; font-weight: 700; }
code { font: 0.9em ui-monospace, monospace; word-break: break-all; }
</style>
"""


def page(title, body, status=200, headers=None):
    return HTMLResponse(
        "<!doctype html><meta charset=utf-8>"
        "<meta name=viewport content='width=device-width,initial-scale=1'>"
        f"<title>{html.escape(title)}</title>{STYLE}<main>{body}</main>",
        status_code=status,
        headers=headers,
    )


def refusal(message, status=400):
    return page(
        "Cannot connect",
        f"<h1>Cannot connect the assistant</h1><p class=error>{html.escape(message)}</p>"
        "<p>You can close this page and try again from the assistant.</p>",
        status,
    )


def password_form(state, error=""):
    problem = f"<p class=error>{html.escape(error)}</p>" if error else ""
    return page(
        "Sign in",
        f"""<h1>Sign in to CertPrepper</h1><p>Development sign-in with a local account.</p>{problem}
<form method=post action="/oauth/login/local"><input type=hidden name=state value="{html.escape(state)}">
<label>Username<input name=username autocomplete=username required></label>
<label>Password<input name=password type=password autocomplete=current-password required></label>
<button class=allow type=submit>Sign in</button></form>""",
    )


def consent(person, client_name, redirect_host, consent_token, nonce_cookie):
    token = html.escape(consent_token)
    return page(
        "Allow access",
        f"""<h1>Allow {html.escape(client_name)} to practise with you?</h1>
<p>Signed in as <strong>{html.escape(person)}</strong>.</p>
<p>This app will be able to
<strong>list exams, show you questions, check your answers and save your practice progress</strong>
as you. It cannot change or delete anything else.</p>
<p class=host>After you allow, this app is sent to<br><code>{html.escape(redirect_host)}</code></p>
<p>Only allow apps you started yourself, and only if that address is the one you expect.</p>
<div class=row>
<form method=post action="/oauth/consent">
<input type=hidden name=consent value="{token}"><input type=hidden name=decision value=allow>
<button class=allow type=submit>Allow</button></form>
<form method=post action="/oauth/consent">
<input type=hidden name=consent value="{token}"><input type=hidden name=decision value=deny>
<button type=submit>Deny</button></form>
</div>""",
        headers={"Set-Cookie": nonce_cookie, "Cache-Control": "no-store"},
    )
