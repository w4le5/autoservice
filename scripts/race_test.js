#!/usr/bin/env node
// Race test for POST /api/bookings/ (Node 22+, no dependencies).
//
// Logs in as a client, then sends 10 identical booking requests at once and
// prints how many responses came back for each status code.
// Expected: 201 x1, 409 x9.
//
// Usage:
//   node scripts/race_test.js --username client --password password
//
// Options (flag, or environment variable):
//   --username  RACE_USERNAME   client login (required)
//   --password  RACE_PASSWORD   client password (required)
//   --url       API_URL         API base URL (default http://localhost:8000)
//   --mechanic  RACE_MECHANIC   mechanic id (default: first mechanic with services)
//   --service   RACE_SERVICE    service id (default: first service of that mechanic)
//   --start-at  RACE_START_AT   ISO datetime (default: random future day, 10:00 UTC)
//   --requests  RACE_REQUESTS   number of parallel requests (default 10)

const REQUESTS_DEFAULT = 10;

function parseArgs(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i++) {
    const token = argv[i];
    if (!token.startsWith("--")) continue;
    const eq = token.indexOf("=");
    if (eq !== -1) {
      args[token.slice(2, eq)] = token.slice(eq + 1);
    } else {
      args[token.slice(2)] = argv[i + 1];
      i++;
    }
  }
  return args;
}

const args = parseArgs(process.argv.slice(2));

const config = {
  baseUrl: (args.url ?? process.env.API_URL ?? "http://localhost:8000").replace(
    /\/+$/,
    "",
  ),
  username: args.username ?? process.env.RACE_USERNAME,
  password: args.password ?? process.env.RACE_PASSWORD,
  mechanic: args.mechanic ?? process.env.RACE_MECHANIC,
  service: args.service ?? process.env.RACE_SERVICE,
  startAt: args["start-at"] ?? process.env.RACE_START_AT,
  requests: Number(
    args.requests ?? process.env.RACE_REQUESTS ?? REQUESTS_DEFAULT,
  ),
};

function fail(message) {
  console.error(message);
  process.exit(2);
}

if (!config.username || !config.password) {
  fail(
    "Username and password are required: use --username/--password " +
      "or RACE_USERNAME/RACE_PASSWORD.",
  );
}
if (!Number.isInteger(config.requests) || config.requests < 1) {
  fail("--requests must be a positive integer.");
}

async function login() {
  const response = await fetch(`${config.baseUrl}/api/auth/login/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      username: config.username,
      password: config.password,
    }),
  });
  if (!response.ok) {
    fail(`Login failed: HTTP ${response.status} ${await response.text()}`);
  }
  const data = await response.json();
  return data.access;
}

async function discoverTarget(token) {
  const response = await fetch(`${config.baseUrl}/api/mechanics/`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) {
    fail(`Cannot list mechanics: HTTP ${response.status}`);
  }
  const data = await response.json();
  const mechanics = Array.isArray(data) ? data : (data.results ?? []);
  const mechanic = mechanics.find(
    (m) => Array.isArray(m.services) && m.services.length > 0,
  );
  if (!mechanic) {
    fail("No mechanic with services found: pass --mechanic and --service.");
  }
  const first = mechanic.services[0];
  return {
    mechanic: mechanic.id,
    service: typeof first === "object" ? first.id : first,
  };
}

function defaultStartAt() {
  // Random day 30..330 days ahead so repeated runs rarely hit the same slot.
  const offsetDays = 30 + Math.floor(Math.random() * 300);
  const date = new Date();
  date.setUTCDate(date.getUTCDate() + offsetDays);
  date.setUTCHours(10, 0, 0, 0);
  return date.toISOString();
}

async function main() {
  const token = await login();

  let { mechanic, service } = config;
  if (!mechanic || !service) {
    const discovered = await discoverTarget(token);
    mechanic = mechanic ?? discovered.mechanic;
    service = service ?? discovered.service;
  }
  const startAt = config.startAt ?? defaultStartAt();

  const payload = JSON.stringify({
    mechanic: Number(mechanic),
    service: Number(service),
    start_at: startAt,
    comment: "race test",
  });

  console.log(
    `Sending ${config.requests} requests: mechanic=${mechanic} ` +
      `service=${service} start_at=${startAt}`,
  );

  const send = () =>
    fetch(`${config.baseUrl}/api/bookings/`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: payload,
    })
      .then((response) => String(response.status))
      .catch(() => "network_error");

  const statuses = await Promise.all(
    Array.from({ length: config.requests }, send),
  );

  const counts = {};
  for (const status of statuses) {
    counts[status] = (counts[status] ?? 0) + 1;
  }

  console.log("Responses by status code:");
  for (const status of Object.keys(counts).sort()) {
    console.log(`  ${status} x${counts[status]}`);
  }

  const expectedConflicts = config.requests - 1;
  const ok = counts["201"] === 1 && counts["409"] === expectedConflicts;
  console.log(
    ok
      ? "OK: exactly one booking was created."
      : `FAIL: expected 201 x1 and 409 x${expectedConflicts}.`,
  );
  process.exit(ok ? 0 : 1);
}

main().catch((error) => {
  console.error(error);
  process.exit(2);
});
