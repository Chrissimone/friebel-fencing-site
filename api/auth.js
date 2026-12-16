// Step 1 of the /admin login: send the editor to GitHub to sign in.
const crypto = require("crypto");
module.exports = (req, res) => {
  const id = process.env.GITHUB_CLIENT_ID;
  if (!id) { res.statusCode = 500; return res.end("Login is not set up yet (missing GITHUB_CLIENT_ID)."); }
  const state = crypto.randomBytes(16).toString("hex");
  const host = req.headers["x-forwarded-host"] || req.headers.host;
  const redirect = `https://${host}/api/callback`;
  res.setHeader("Set-Cookie", `cms_state=${state}; Path=/api; HttpOnly; Secure; SameSite=Lax; Max-Age=600`);
  res.statusCode = 302;
  res.setHeader("Location", "https://github.com/login/oauth/authorize?" + new URLSearchParams({
    client_id: id, redirect_uri: redirect, scope: "public_repo,read:user", state }));
  res.end();
};
