// The magic-link email end to end through the installed nodemailer: Auth.js's own endpoint
// (POST /api/auth/signin/nodemailer, driven through @auth/core's `Auth` as next-auth's
// route handler reaches it) with the app's real provider config (src/auth.config.ts).
// EMAIL_SERVER is a URL string, as in production, so @auth/core's provider hands it to
// nodemailer's createTransport, URL parsing and SMTP client included. It points at a
// small SMTP listener on 127.0.0.1 inside this test: nothing leaves the machine.
//
// nodemailer is held outside Auth.js's declared peer range by an npm override
// (apps/web/README.md, "Dependencies"); this test fails if a nodemailer version stops
// working with @auth/core's provider over plain SMTP, or stops parsing the production
// smtps URL the same way. It does not exercise implicit TLS or AUTH (production's leg to
// SES). The database pool and the send limit are fakes (src/auth-signin-identifier.test.ts
// does the same).

import { createHash } from "node:crypto";
import net from "node:net";

import { Auth, setEnvDefaults, skipCSRFCheck, type AuthConfig } from "@auth/core";
import { createTransport } from "nodemailer";
import { afterAll, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

const db = vi.hoisted(() => ({ query: vi.fn() }));
const limit = vi.hoisted(() => ({ enforce: vi.fn() }));

vi.mock("@/lib/db", () => ({ getPool: () => db }));
vi.mock("@/lib/signin-send", async (orig) => ({
  ...(await orig<typeof import("@/lib/signin-send")>()),
  enforceSigninLimit: limit.enforce,
}));

const { authConfig } = await import("@/auth.config");

const ORIGIN = "http://localhost:3000";
const SECRET = "test-secret-for-the-magic-link-mail";
const FROM = "Acme Test <no-reply@example.test>";

type Received = { mailFrom: string; rcptTo: string[]; data: string };

/**
 * A minimal SMTP server (RFC 5321's plain dialogue, no TLS, no AUTH) that keeps each
 * message's envelope and its DATA. Bound to port 0 by the server itself.
 */
function smtpListener() {
  const received: Received[] = [];
  const server = net.createServer((sock) => {
    sock.setEncoding("latin1");
    let buf = "";
    let inData = false;
    let cur: Received = { mailFrom: "", rcptTo: [], data: "" };
    const reply = (line: string) => sock.write(`${line}\r\n`);
    reply("220 test.invalid ESMTP");
    sock.on("data", (chunk: string) => {
      buf += chunk;
      for (;;) {
        if (inData) {
          const end = buf.indexOf("\r\n.\r\n");
          if (end < 0) return;
          // Undo dot-stuffing (RFC 5321 §4.5.2).
          cur.data = buf.slice(0, end + 2).replace(/^\.\./gm, ".");
          buf = buf.slice(end + 5);
          inData = false;
          received.push(cur);
          cur = { mailFrom: "", rcptTo: [], data: "" };
          reply("250 2.0.0 queued");
          continue;
        }
        const nl = buf.indexOf("\r\n");
        if (nl < 0) return;
        const line = buf.slice(0, nl);
        buf = buf.slice(nl + 2);
        const verb = line.slice(0, 4).toUpperCase();
        if (verb === "EHLO") sock.write("250-test.invalid\r\n250-8BITMIME\r\n250 SMTPUTF8\r\n");
        else if (verb === "HELO") reply("250 test.invalid");
        else if (/^MAIL FROM:/i.test(line)) {
          cur.mailFrom = /<([^>]*)>/.exec(line)?.[1] ?? "";
          reply("250 2.1.0 ok");
        } else if (/^RCPT TO:/i.test(line)) {
          cur.rcptTo.push(/<([^>]*)>/.exec(line)?.[1] ?? "");
          reply("250 2.1.5 ok");
        } else if (verb === "DATA") {
          inData = true;
          reply("354 end with <CRLF>.<CRLF>");
        } else if (verb === "QUIT") {
          reply("221 2.0.0 bye");
          sock.end();
          return;
        } else if (verb === "RSET" || verb === "NOOP") reply("250 ok");
        else reply("502 5.5.1 not implemented");
      }
    });
    sock.on("error", () => {});
  });
  return { server, received };
}

/** Header block to a map of lower-cased names (folded lines joined). */
function headers(block: string): Map<string, string> {
  const out = new Map<string, string>();
  for (const line of block.replace(/\r\n[ \t]+/g, " ").split("\r\n")) {
    const i = line.indexOf(":");
    if (i > 0) out.set(line.slice(0, i).trim().toLowerCase(), line.slice(i + 1).trim());
  }
  return out;
}

function decode(body: string, encoding: string | undefined): string {
  switch ((encoding ?? "7bit").toLowerCase()) {
    case "quoted-printable":
      return Buffer.from(
        body.replace(/=\r\n/g, "").replace(/=([0-9A-F]{2})/gi, (_, h: string) => String.fromCharCode(parseInt(h, 16))),
        "latin1",
      ).toString("utf8");
    case "base64":
      return Buffer.from(body.replace(/\s+/g, ""), "base64").toString("utf8");
    default:
      return Buffer.from(body, "latin1").toString("utf8");
  }
}

/** The message's top headers and its decoded parts by MIME type (one level of multipart). */
function parseMessage(raw: string) {
  const split = raw.indexOf("\r\n\r\n");
  const top = headers(raw.slice(0, split));
  const body = raw.slice(split + 4);
  const parts = new Map<string, string>();
  const boundary = /boundary="?([^";]+)"?/i.exec(top.get("content-type") ?? "")?.[1];
  const sections = boundary
    ? body.split(`--${boundary}`).slice(1, -1)
    : [`${raw.slice(0, split)}\r\n\r\n${body}`];
  for (const section of sections) {
    const s = section.replace(/^\r\n/, "");
    const at = s.indexOf("\r\n\r\n");
    const h = headers(s.slice(0, at));
    const type = (h.get("content-type") ?? "text/plain").split(";")[0].trim().toLowerCase();
    parts.set(type, decode(s.slice(at + 4).replace(/\r\n$/, ""), h.get("content-transfer-encoding")));
  }
  return { top, parts };
}

async function postSignin(env: Record<string, string>, email: string) {
  const logged: unknown[] = [];
  const config = {
    ...(authConfig(env) as unknown as AuthConfig),
    secret: SECRET,
    basePath: "/api/auth",
    logger: { error: (e: unknown) => logged.push(e), warn: () => {}, debug: () => {} },
  };
  setEnvDefaults({}, config, true);
  const res = await Auth(
    new Request(`${ORIGIN}/api/auth/signin/nodemailer`, {
      method: "POST",
      headers: { "content-type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ email, callbackUrl: `${ORIGIN}/dashboard` }),
    }),
    { ...config, skipCSRFCheck },
  );
  return { location: res.headers.get("location") ?? "", logged };
}

describe("the magic-link email through nodemailer", () => {
  const smtp = smtpListener();
  let emailServer = "";

  beforeAll(async () => {
    await new Promise<void>((resolve) => smtp.server.listen(0, "127.0.0.1", resolve));
    const { port } = smtp.server.address() as net.AddressInfo;
    emailServer = `smtp://127.0.0.1:${port}`;
  });

  afterAll(async () => {
    await new Promise<void>((resolve) => smtp.server.close(() => resolve()));
  });

  beforeEach(() => {
    smtp.received.length = 0;
    limit.enforce.mockReset().mockResolvedValue(undefined);
    db.query.mockReset().mockImplementation(async (sql: string) => {
      // pg-adapter's getUserByEmail (no such user yet) and createVerificationToken.
      if (/from users where email/i.test(sql)) return { rowCount: 0, rows: [] };
      if (/insert into verification_token/i.test(sql)) return { rowCount: 1, rows: [] };
      throw new Error(`unexpected query: ${sql}`);
    });
  });

  it("sends one email with the envelope, headers and link Auth.js asked for", async () => {
    const { location, logged } = await postSignin(
      { EMAIL_SERVER: emailServer, EMAIL_FROM: FROM },
      "  Alice@Example.COM ",
    );
    expect(logged).toEqual([]);
    // Auth.js's own success redirect (it sends the browser on to /signin/check-email).
    expect(new URL(location).pathname).toBe("/api/auth/verify-request");
    expect(limit.enforce).toHaveBeenCalledTimes(1);

    expect(smtp.received).toHaveLength(1);
    const [mail] = smtp.received;
    expect(mail.mailFrom).toBe("no-reply@example.test");
    expect(mail.rcptTo).toEqual(["alice@example.com"]);

    const { top, parts } = parseMessage(mail.data);
    expect(top.get("from")).toBe(FROM);
    expect(top.get("to")).toBe("alice@example.com");
    expect(top.get("subject")).toBe("Sign in to localhost:3000");
    expect([...parts.keys()].sort()).toEqual(["text/html", "text/plain"]);

    // The link: Auth.js's callback with the address and a token whose hash is the one
    // stored in verification_token.
    const text = parts.get("text/plain") ?? "";
    const link = /^http:\/\/\S+$/m.exec(text)?.[0] ?? "";
    // @auth/core's text template, with the wire's CRLF line ends.
    expect(text.replace(/\r\n/g, "\n").trimEnd()).toBe(`Sign in to localhost:3000\n${link}`);
    const url = new URL(link);
    expect(`${url.origin}${url.pathname}`).toBe(`${ORIGIN}/api/auth/callback/nodemailer`);
    expect(url.searchParams.get("callbackUrl")).toBe(`${ORIGIN}/dashboard`);
    expect(url.searchParams.get("email")).toBe("alice@example.com");
    const token = url.searchParams.get("token") ?? "";
    expect(token).toMatch(/^[0-9a-f]{64}$/);
    expect(parts.get("text/html")).toContain(`<a href="${link}"`);

    const insert = db.query.mock.calls.find(([sql]) => /insert into verification_token/i.test(sql as string));
    expect(insert?.[1]?.[0]).toBe("alice@example.com");
    expect(insert?.[1]?.[2]).toBe(
      createHash("sha256")
        .update(`${token}${SECRET}`)
        .digest("hex"),
    );
  });

  it("reports a refused recipient as a failed send", async () => {
    // The same path, with a server that refuses RCPT: @auth/core turns nodemailer's
    // rejection into an error, and the endpoint redirects to the error page.
    const refusing = net.createServer((sock) => {
      sock.setEncoding("latin1");
      sock.write("220 test.invalid ESMTP\r\n");
      let buf = "";
      sock.on("data", (chunk: string) => {
        buf += chunk;
        let nl: number;
        while ((nl = buf.indexOf("\r\n")) >= 0) {
          const line = buf.slice(0, nl).toUpperCase();
          buf = buf.slice(nl + 2);
          if (line.startsWith("EHLO")) sock.write("250 test.invalid\r\n");
          else if (line.startsWith("MAIL FROM:")) sock.write("250 ok\r\n");
          else if (line.startsWith("RCPT TO:")) sock.write("550 5.1.1 no such user\r\n");
          else if (line.startsWith("QUIT")) {
            sock.end("221 bye\r\n");
            return;
          } else sock.write("250 ok\r\n");
        }
      });
      sock.on("error", () => {});
    });
    await new Promise<void>((resolve) => refusing.listen(0, "127.0.0.1", resolve));
    try {
      const { port } = refusing.address() as net.AddressInfo;
      const { location, logged } = await postSignin(
        { EMAIL_SERVER: `smtp://127.0.0.1:${port}`, EMAIL_FROM: FROM },
        "alice@example.com",
      );
      expect(new URL(location).pathname).toBe("/signin");
      expect(new URL(location).searchParams.get("error")).not.toBeNull();
      expect(logged).toHaveLength(1);
    } finally {
      await new Promise<void>((resolve) => refusing.close(() => resolve()));
    }
  });
});

describe("EMAIL_SERVER as production writes it", () => {
  it("parses an smtps URL with percent-encoded credentials to SES on 465 with TLS", () => {
    // services/devstack/src/loom_devstack/deploy.py writes
    // smtps://<quote(user, safe='')>:<quote(password, safe='')>@email-smtp.<region>.amazonaws.com:465.
    // Made-up credentials holding the characters an SES SMTP password can hold.
    const transport = createTransport(
      "smtps://AKIAEXAMPLEEXAMPLE12:BExample%2Fpass%2Bword%3Dxyz@email-smtp.us-east-1.amazonaws.com:465",
    );
    const options = (transport.transporter as unknown as { options: Record<string, unknown> }).options;
    expect(options).toMatchObject({
      host: "email-smtp.us-east-1.amazonaws.com",
      port: 465,
      secure: true,
      auth: { user: "AKIAEXAMPLEEXAMPLE12", pass: "BExample/pass+word=xyz" },
    });
    transport.close();
  });
});
