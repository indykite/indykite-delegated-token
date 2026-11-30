// Helpers of the e2e tests.

/** The value of a JSON body that Bruno may hand over as a string. */
function json(body) {
  return typeof body === "string" ? JSON.parse(body) : body;
}

/** The JSON-RPC message of an MCP response, sent as JSON or as one server-sent event. */
function mcpMessage(body) {
  if (typeof body !== "string") {
    return body;
  }
  const data = body
    .split("\n")
    .filter((line) => line.startsWith("data:"))
    .map((line) => line.slice(5).trim())
    .pop();
  return JSON.parse(data ?? body);
}

/** The text blocks of an MCP tool result, joined by newlines. */
function mcpText(body) {
  const content = mcpMessage(body).result?.content ?? [];
  return content
    .filter((block) => block.type === "text")
    .map((block) => block.text)
    .join("\n");
}

/** The text parts of an A2A SendMessage result, a message or a task with artifacts. */
function a2aText(body) {
  const result = json(body).result ?? {};
  const message = result.message ?? (result.parts ? result : undefined);
  const task = result.task ?? (result.artifacts ? result : undefined);
  const parts = message ? message.parts : (task?.artifacts ?? []).flatMap((artifact) => artifact.parts ?? []);
  return parts
    .map((part) => part.text)
    .filter(Boolean)
    .join("\n");
}

/** A header of an inbox entry. The echo targets record the names in lower case. */
function header(entry, name) {
  return entry.headers?.[name.toLowerCase()];
}

/** The newest inbox entry whose JSON-RPC method is `method`. GET /inbox lists the newest first. */
function newest(inbox, method) {
  return (json(inbox).requests ?? []).find((entry) => entry.body?.method === method);
}

/** The payload of a JWT. The Bruno sandbox has no base64url encoding: convert to base64 first. */
function claims(token) {
  const payload = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
  return JSON.parse(Buffer.from(payload, "base64").toString("utf8"));
}

/**
 * Assert that `token` is a delegated token of `issuer` for `user`, whose act chain names `actors`, newest first.
 * Every act level has type "Agent".
 */
function expectChain(expect, token, { issuer, user, actors }) {
  expect(token, "X-IK-Token").to.be.a("string").and.not.be.empty;
  const payload = claims(token);
  expect(payload.iss).to.equal(issuer);
  expect(payload.sub).to.equal(user);
  const chain = [];
  for (let act = payload.act; act; act = act.act) {
    expect(act.type, `type of act ${act.sub}`).to.equal("Agent");
    chain.push(act.sub);
  }
  expect(chain).to.deep.equal(actors);
}

/** Sends the MCP session that 'T1 initialize' saved, if the server opened one. A stateless server opens none. */
function useMcpSession(bru, req) {
  const sessionId = bru.getVar("mcpSessionId");
  if (sessionId) {
    req.setHeader("Mcp-Session-Id", sessionId);
  }
}

module.exports = { json, mcpMessage, mcpText, a2aText, header, newest, claims, expectChain, useMcpSession };
