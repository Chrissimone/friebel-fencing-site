// Step 2 of the /admin login: GitHub sends the editor back here; trade the code for a token
// and hand it to the editor window (Decap CMS) that opened this popup.
module.exports = async (req, res) => {
  const url = new URL(req.url, "https://x");
  const code = url.searchParams.get("code"), state = url.searchParams.get("state");
  const cookie = (req.headers.cookie || "").split(/;\s*/).find(c => c.startsWith("cms_state="));
  let status = "error", payload = { message: "Sign-in failed. Close this window and try again." };
  if (code && state && cookie && cookie.slice(10) === state) {
    try {
      const r = await fetch("https://github.com/login/oauth/access_token", {
        method: "POST", headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({ client_id: process.env.GITHUB_CLIENT_ID, client_secret: process.env.GITHUB_CLIENT_SECRET, code }) });
      const d = await r.json();
      if (d.access_token) { status = "success"; payload = { token: d.access_token, provider: "github" }; }
      else payload = { message: d.error_description || "Sign-in failed." };
    } catch (e) { payload = { message: "Could not reach GitHub. Try again." }; }
  }
  const msg = JSON.stringify(`authorization:github:${status}:${JSON.stringify(payload)}`);
  res.setHeader("Content-Type", "text/html; charset=utf-8");
  res.setHeader("Set-Cookie", "cms_state=; Path=/api; Max-Age=0");
  res.end(`<!doctype html><meta charset="utf-8"><p>Signing you in…</p><script>
(function(){var origin=location.origin.replace("://friebelfencing","://www.friebelfencing"),alt=location.origin.replace("://www.","://");
function receive(e){if(e.origin!==origin&&e.origin!==alt&&e.origin!==location.origin)return;window.opener.postMessage(${msg},e.origin);window.removeEventListener("message",receive,false);}
window.addEventListener("message",receive,false);window.opener.postMessage("authorizing:github","*");})();
</script>`);
};
