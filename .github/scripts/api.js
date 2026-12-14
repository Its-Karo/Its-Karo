/**
 * GitHub Actions handler for "Try the API" in the profile README.
 * Responds to newly opened issues formatted as `GET /karo/<route>`
 * with a per-user 5 requests / 24h rate limit.
 */
module.exports = async function run({ github, context }) {
  const { owner, repo } = context.repo;
  const issue = context.payload.issue;
  const user = issue.user.login;
  const title = (issue.title || '').trim();

  const LIMIT = 5;
  const WINDOW_MS = 24 * 60 * 60 * 1000;
  const since = new Date(Date.now() - WINDOW_MS).toISOString();

  const ROUTES = {
    '/karo/now': [
      200,
      'OK',
      {
        status: 'online',
        building: 'Telesk Studio — block coding for hardware boards',
        at: 'Hummin Robotic (teleskstudio.com)',
        maintaining: 'Backend, API gateway & Ubuntu/Nginx VPS infra at Anatomyar (anatomyar.ir)',
      },
    ],
    '/karo/infra': [
      200,
      'OK',
      {
        os: 'Ubuntu 24.04 LTS',
        web: ['Nginx', 'Reverse Proxy', 'Cloudflare DNS'],
        security: ['UFW + nftables', 'DOCKER-USER iptables', 'Fail2ban', 'Auditd', 'AppArmor'],
        network: ['Tailscale private mesh', 'Ed25519 SSH-only'],
        ops: ['Docker Compose', '1Panel', 'Bash automation', 'Unattended Upgrades'],
      },
    ],
    '/karo/coffee': [
      418,
      "I'm a teapot",
      { coffee: 'no', tea: 'maybe', try: '/karo/now' },
    ],
    '/karo/admin': [
      401,
      'Unauthorized',
      {
        error: 'who are you?',
        hint: 'public access is blocked by nftables; Tailscale + Ed25519 + TOTP required',
      },
    ],
    '/karo/hire': [
      202,
      'Accepted',
      {
        message: "request accepted, I'll read it",
        contact: 'itskaro.dev@gmail.com',
        open_to: ['remote backend / infra roles', 'relocation', 'tech lead roles', 'study abroad'],
      },
    ],
  };

  async function reply(code, statusText, body) {
    const comment = [
      `### \`${code} ${statusText}\``,
      '',
      '```json',
      JSON.stringify(body, null, 2),
      '```',
      '',
      `<sub>Handled automatically for @${user} · Rate limit: ${LIMIT} requests / 24h</sub>`,
    ].join('\n');

    await github.rest.issues.createComment({
      owner,
      repo,
      issue_number: issue.number,
      body: comment,
    });

    await github.rest.issues.update({
      owner,
      repo,
      issue_number: issue.number,
      state: 'closed',
    });
  }

  // Count recent API issues opened by this user in the last 24 hours
  const recentIssues = await github.paginate(github.rest.issues.listForRepo, {
    owner,
    repo,
    creator: user,
    since,
    state: 'all',
    per_page: 20,
  });

  const apiRequests = recentIssues.filter(
    (item) => !item.pull_request && /^[A-Za-z]+\s+\/karo\b/i.test((item.title || '').trim())
  );

  if (apiRequests.length > LIMIT) {
    const oldest = apiRequests
      .map((item) => new Date(item.created_at).getTime())
      .sort((a, b) => a - b)[0];
    const retryAfterSeconds = Math.max(1, Math.ceil((oldest + WINDOW_MS - Date.now()) / 1000));
    const hours = Math.max(1, Math.round(retryAfterSeconds / 3600));
    return reply(429, 'Too Many Requests', {
      error: 'slow down',
      limit: `${LIMIT} requests per 24 hours`,
      retry_after_seconds: retryAfterSeconds,
      note: `try again in about ${hours} hour${hours === 1 ? '' : 's'}`,
    });
  }

  const match = title.match(/^([A-Za-z]+)\s+(\/\S*)$/);
  if (!match) {
    return reply(400, 'Bad Request', {
      error: 'expected a method and a path',
      example: 'GET /karo/now',
    });
  }

  const method = match[1].toUpperCase();
  const path = match[2].split(/[?#]/)[0].replace(/\/+$/, '').toLowerCase();

  if (method !== 'GET') {
    return reply(405, 'Method Not Allowed', {
      error: 'this API only supports GET',
      allow: ['GET'],
    });
  }

  const route = ROUTES[path];
  if (!route) {
    return reply(404, 'Not Found', {
      error: 'no such route',
      routes: Object.keys(ROUTES),
    });
  }

  return reply(route[0], route[1], route[2]);
};
