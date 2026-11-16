const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { resolve, dirname } = require('node:path');
const { runInNewContext } = require('node:vm');
const ts = require('../../frontend/node_modules/typescript');
const sdk = require('../../frontend/node_modules/@supabase/supabase-js');

const { source, pin, newSource, newPin, template } = JSON.parse(readFileSync(0, 'utf8'));
const stagingRef = 'ykliudmkzuisbuesopel';
const deployment = stagingRef + '_fixture_6';
const configuration = {
  DENO_DEPLOYMENT_ID: deployment,
  SUPABASE_URL: 'https://' + stagingRef + '.supabase.co',
  SUPABASE_ANON_KEY: 'fixture.anon.signature',
  SUPABASE_SERVICE_ROLE_KEY: 'fixture.service.signature',
};
const admin = { id: 'fixture-admin', role: 'admin', status: 'Active' };
const callerJwt = 'fixture.user.signature';
const opaqueService = 'sb_secret_fixture_service';
const opaquePublic = 'sb_publishable_fixture_public';
class ApprovalError extends Error {}
let caller = admin;
let clients = 0;
let approvals = 0;
const diagnostics = [];

function createClient(url, key, options) {
  clients++;
  assert.equal(url, configuration.SUPABASE_URL);
  if (key === configuration.SUPABASE_ANON_KEY) {
    assert.equal(options.global.headers.Authorization, 'Bearer ' + callerJwt);
    return { auth: { getUser: async jwt => {
      assert.equal(jwt, callerJwt);
      return { data: { user: caller }, error: null };
    } } };
  }
  assert.equal(key, configuration.SUPABASE_SERVICE_ROLE_KEY);
  if (options.global.headers) return { headers: options.global.headers };
  return { auth: { admin: { getUserById: async () => ({ data: null, error: new Error('private fixture') }) } },
    from: () => ({ select() { return this; }, eq() { return this; },
    maybeSingle: async () => ({ data: caller, error: null }) }) };
}

function transpile(input) {
  const { outputText, diagnostics: transpileDiagnostics } = ts.transpileModule(input, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
    reportDiagnostics: true,
  });
  assert.equal(transpileDiagnostics.length, 0);
  return outputText;
}

function load(input, { client = createClient, transport, approval } = {}) {
  let handler;
  runInNewContext(transpile(input), {
    exports: {}, Response, Request, Headers, URL, fetch: transport,
    console: { warn: message => diagnostics.push(JSON.parse(message)) },
    Deno: { env: { get: key => configuration[key] }, serve: fn => { handler = fn; } },
    require: name => {
      if (name.startsWith('jsr:')) return { createClient: client };
      if (approval) return approval;
      return { ApprovalError, approveRegistration: async (client, _auth, registration, classId, _redirect, reviewed) => {
        assert.equal(client.headers['x-ulex-approval-admin'], admin.id);
        assert.equal(client.headers['x-ulex-payment-reviewed'], 'true');
        assert.equal(registration, 'fixture-pending');
        assert.equal(classId, null);
        assert.equal(reviewed, true);
        approvals++;
        return { success: true };
      } };
    },
  });
  assert.equal(typeof handler, 'function');
  return handler;
}

function request(handler, reviewed = false, fields = {}, jwt = callerJwt) {
  return handler(new Request('https://fixture.invalid/approve-registration', {
    method: 'POST',
    headers: { authorization: 'Bearer ' + jwt, 'x-ulex-approval-admin': 'forged', 'x-ulex-payment-reviewed': 'forged' },
    body: JSON.stringify({
      registration_id: 'fixture-pending', assigned_class_id: null, payment_reviewed: reviewed, ...fields,
    }),
  }));
}

async function expectUnavailable(handler, reason, { readiness, serviceSource, reviewed = true, fields, clientCalls = 0 } = {}) {
  const before = clients;
  const beforeDiagnostics = diagnostics.length;
  const response = await request(handler, reviewed, fields);
  assert.equal(response.status, 503);
  assert.deepEqual(await response.json(), { error: 'Approval is unavailable.' });
  assert.equal(clients - before, clientCalls);
  const expected = { event: 'ulex_approval_unavailable', reason };
  if (readiness) expected.readiness = readiness;
  if (serviceSource) expected.service_source = serviceSource;
  assert.deepEqual(diagnostics.slice(beforeDiagnostics), [expected]);
}

async function expectOpenProbe(handler) {
  const response = await request(handler);
  assert.equal(response.status, 400);
  assert.equal((await response.json()).error, 'Review the payment proof before approval.');
  assert.equal(approvals, 0);
}

function loadApprovalModule(path) {
  const exports = {};
  runInNewContext(transpile(readFileSync(path, 'utf8')), {
    exports,
    require: name => loadApprovalModule(resolve(dirname(path), name)),
  });
  return exports;
}

async function checkSdkTransport() {
  const approval = loadApprovalModule(resolve(__dirname, '../../supabase/functions/_shared/registration-approval.ts'));
  const adminId = '00000000-0000-4000-8000-000000000010';
  const registrationId = '00000000-0000-4000-8000-000000000011';
  const attemptId = '00000000-0000-4000-8000-000000000012';
  const studentId = '00000000-0000-4000-8000-000000000013';
  const legacyService = configuration.SUPABASE_SERVICE_ROLE_KEY;
  const legacyPublic = configuration.SUPABASE_ANON_KEY;
  const variants = [
    { source: 'LEGACY_JWT', service: legacyService, publicKey: legacyPublic, env: {} },
    { source: 'LEGACY_VARIABLE_OPAQUE', service: opaqueService, publicKey: opaquePublic,
      env: { SUPABASE_SERVICE_ROLE_KEY: opaqueService, SUPABASE_ANON_KEY: opaquePublic } },
    { source: 'MANAGED_DEFAULT', service: opaqueService, publicKey: opaquePublic,
      env: { SUPABASE_SERVICE_ROLE_KEY: 'unusable legacy value',
        SUPABASE_SECRET_KEYS: JSON.stringify({ default: opaqueService }),
        SUPABASE_PUBLISHABLE_KEYS: JSON.stringify({ default: opaquePublic }) } },
  ];

  for (const variant of variants) {
    configuration.ULEX_APPROVAL_OPEN_BUILD = pin;
    configuration.ULEX_APPROVAL_MODE = 'closed';
    configuration.SUPABASE_SERVICE_ROLE_KEY = legacyService;
    configuration.SUPABASE_ANON_KEY = legacyPublic;
    Object.assign(configuration, variant.env);
    const paths = [];
    const errors = [];
    let fetchService;
    let sdkClients = 0;
    let rpcAllowed = true;
    const registration = { registration_id: registrationId, assigned_class_id: null };
    const rpcFields = { p_registration_id: registrationId, p_class_id: null };
    const completePath = '/rest/v1/rpc/complete_registration_approval';
    const startPath = '/rest/v1/rpc/begin_registration_approval';

    async function transport(input, init) {
      try {
        const outbound = new Request(input, init);
        const url = new URL(outbound.url);
        const path = url.pathname;
        paths.push(path);
        assert.equal(url.origin, configuration.SUPABASE_URL);
        if (path === '/auth/v1/user') {
          assert.equal(outbound.headers.get('apikey'), variant.publicKey);
          assert.equal(outbound.headers.get('authorization'), 'Bearer ' + callerJwt);
          return Response.json({ id: adminId });
        }
        assert.equal(outbound.headers.get('apikey'), variant.service);
        assert.equal(outbound.headers.get('authorization'),
          variant.source === 'LEGACY_JWT' ? 'Bearer ' + legacyService : null);
        assert.equal(outbound.redirect, 'error');

        if (path === '/rest/v1/profiles') {
          assert.equal(url.searchParams.get('id'), 'eq.' + adminId);
          return Response.json([{ id: adminId, role: 'admin', status: 'Active' }]);
        }
        if (path === '/auth/v1/admin/users') return Response.json({ users: [] });
        if (path === '/auth/v1/invite') {
          const invite = await outbound.json();
          assert.equal(invite.data.ulex_registration_attempt, attemptId);
          return Response.json({ id: studentId, email: 'fixture@example.test' });
        }
        assert.equal(outbound.headers.get('x-ulex-approval-admin'), adminId);
        assert.equal(outbound.headers.get('x-ulex-payment-reviewed'), 'true');
        if (path === startPath) {
          assert.deepEqual(await outbound.json(), rpcFields);
          if (!rpcAllowed) return Response.json({ code: '42501', message: 'Denied fixture' }, { status: 403 });
          return Response.json({ success: true, ...registration, attempt_id: attemptId, class_name: null,
            name: 'Test Student', email: 'fixture@example.test', phone: '081234567890', nim: 'TEST-2026' });
        }
        assert.equal(path, completePath);
        assert.deepEqual(await outbound.json(), { ...rpcFields, p_auth_user_id: studentId });
        return Response.json({ success: true, status: 'Approved' });
      } catch (error) {
        errors.push(error);
        throw error;
      }
    }

    const client = (url, key, options) => {
      sdkClients++;
      if (options.global.fetch) fetchService = options.global.fetch;
      return sdk.createClient(url, key, { ...options, global: { fetch: transport, ...options.global } });
    };
    const handler = load(source, { client, transport, approval });
    await expectUnavailable(handler, 'MODE_CLOSED', { readiness: 'READY', serviceSource: variant.source });
    assert.equal(sdkClients, 0);
    assert.deepEqual(paths, []);
    configuration.ULEX_APPROVAL_MODE = 'open';
    const probe = await request(handler, false, registration);
    assert.equal(probe.status, 400);
    assert.deepEqual(await probe.json(), { error: 'Review the payment proof before approval.' });
    assert.deepEqual(paths, ['/auth/v1/user', '/rest/v1/profiles']);
    await assert.rejects(fetchService('https://wrong-project.invalid/rest/v1/profiles'), /origin mismatch/);
    assert.equal(paths.length, 2);

    rpcAllowed = false;
    const denied = await request(handler, true, registration);
    assert.equal(denied.status, 403);
    assert.deepEqual(paths.slice(2), ['/auth/v1/user', '/rest/v1/profiles', startPath]);
    rpcAllowed = true;

    // All network calls stay in the fixture, including Auth invitation and both RPCs.
    const response = await request(handler, true, registration);
    assert.deepEqual(errors, []);
    assert.equal(response.status, 200, await response.clone().text());
    assert.deepEqual(paths.slice(5), ['/auth/v1/user', '/rest/v1/profiles', startPath,
      '/auth/v1/admin/users', '/auth/v1/invite', completePath]);
  }
}

(async () => {
  const handler = load(source);
  await expectUnavailable(handler, 'MODE_CLOSED');
  configuration.ULEX_APPROVAL_MODE = 'open';
  configuration.ULEX_APPROVAL_OPEN_DEPLOYMENT = deployment;
  await expectUnavailable(handler, 'OPEN_BUILD_MISSING');
  configuration.ULEX_APPROVAL_OPEN_BUILD = 'invalid-pin';
  await expectUnavailable(handler, 'OPEN_BUILD_MISMATCH');
  configuration.ULEX_APPROVAL_OPEN_BUILD = '__ULEX_APPROVAL_BUILD_SHA256__';
  await expectUnavailable(load(template), 'BUILD_INVALID');

  configuration.ULEX_APPROVAL_OPEN_BUILD = pin;
  await expectOpenProbe(handler);
  configuration.DENO_DEPLOYMENT_ID = stagingRef + '_fixture_8';
  configuration.SITE_URL = 'https://fixture.invalid';
  await expectOpenProbe(handler);
  configuration.DENO_DEPLOYMENT_ID = 'wrong-project_fixture_8';
  await expectUnavailable(handler, 'TARGET_MISMATCH');
  delete configuration.DENO_DEPLOYMENT_ID;
  await expectUnavailable(handler, 'TARGET_MISMATCH');

  configuration.DENO_DEPLOYMENT_ID = stagingRef + '_fixture_9';
  const replacement = load(newSource);
  await expectUnavailable(replacement, 'OPEN_BUILD_MISMATCH');
  configuration.ULEX_APPROVAL_OPEN_BUILD = newPin;
  await expectOpenProbe(replacement);

  // These configuration failures previously returned indistinguishable 503 responses.
  const runtimeProblems = [
    ['SUPABASE_URL', 'https://wrong-project.invalid', 'API_ORIGIN_MISMATCH'],
    ['SUPABASE_SERVICE_ROLE_KEY', undefined, 'SERVICE_KEY_MISSING'],
    ['SUPABASE_SERVICE_ROLE_KEY', opaquePublic, 'SERVICE_KEY_INVALID'],
    ['SUPABASE_SERVICE_ROLE_KEY', opaqueService + ' ', 'SERVICE_KEY_INVALID'],
    ['SUPABASE_ANON_KEY', undefined, 'ANON_KEY_MISSING'],
    ['SUPABASE_ANON_KEY', opaqueService, 'ANON_KEY_INVALID'],
    ['SUPABASE_SECRET_KEYS', '{private malformed', 'SERVICE_MANAGED_KEY_INVALID'],
    ['SUPABASE_SECRET_KEYS', '{}', 'SERVICE_MANAGED_KEY_INVALID'],
    ['SUPABASE_SECRET_KEYS', JSON.stringify({ default: opaquePublic }), 'SERVICE_MANAGED_KEY_INVALID'],
    ['SUPABASE_PUBLISHABLE_KEYS', JSON.stringify({ default: opaqueService }), 'ANON_MANAGED_KEY_INVALID'],
  ];
  for (const [name, value, reason] of runtimeProblems) {
    const original = configuration[name];
    configuration[name] = value;
    await expectUnavailable(replacement, reason, { reviewed: false });
    configuration.ULEX_APPROVAL_MODE = 'closed';
    await expectUnavailable(replacement, 'MODE_CLOSED', { readiness: reason, reviewed: false });
    configuration.ULEX_APPROVAL_MODE = 'open';
    configuration[name] = original;
  }

  configuration.ULEX_APPROVAL_MODE = 'closed';
  await expectUnavailable(replacement, 'MODE_CLOSED', { readiness: 'READY', serviceSource: 'LEGACY_JWT', reviewed: false });
  configuration.ULEX_APPROVAL_OPEN_BUILD = pin;
  await expectUnavailable(replacement, 'MODE_CLOSED', { readiness: 'OPEN_BUILD_MISMATCH', reviewed: false });
  delete configuration.ULEX_APPROVAL_OPEN_BUILD;
  await expectUnavailable(replacement, 'MODE_CLOSED', { readiness: 'OPEN_BUILD_MISSING', reviewed: false });
  configuration.ULEX_APPROVAL_MODE = 'Open';
  await expectUnavailable(replacement, 'MODE_INVALID');
  configuration.ULEX_APPROVAL_MODE = 'smoke';
  await expectUnavailable(replacement, 'SMOKE_CONFIG_INVALID');

  const smokeId = '00000000-0000-4000-8000-000000000001';
  for (const scope of ['ADMIN', 'REGISTRATION', 'CLASS', 'ACCOUNT']) {
    configuration['ULEX_APPROVAL_SMOKE_' + scope + '_ID'] = smokeId;
  }
  await expectUnavailable(replacement, 'SMOKE_TARGET_MISMATCH');
  const fields = { registration_id: smokeId, assigned_class_id: smokeId };
  await expectUnavailable(replacement, 'SMOKE_ADMIN_MISMATCH', { fields, clientCalls: 1 });
  caller = { ...admin, id: smokeId };
  await expectUnavailable(replacement, 'SMOKE_ACCOUNT_UNAVAILABLE', { fields, clientCalls: 2 });
  assert.equal(approvals, 0);

  configuration.ULEX_APPROVAL_MODE = 'open';
  configuration.ULEX_APPROVAL_OPEN_BUILD = newPin;
  const before = clients;
  assert.equal((await request(replacement, true, {}, opaqueService)).status, 401);
  assert.equal(clients, before);
  caller = null;
  assert.equal((await request(replacement, true)).status, 401);
  caller = { ...admin, role: 'teacher' };
  assert.equal((await request(replacement, true)).status, 403);
  caller = { ...admin, status: 'Needs Attention' };
  assert.equal((await request(replacement, true)).status, 403);
  assert.equal(approvals, 0);
  caller = admin;
  assert.equal((await request(replacement, true)).status, 200);
  assert.equal(approvals, 1);

  configuration.ULEX_APPROVAL_MODE = 'closed';
  await expectUnavailable(replacement, 'MODE_CLOSED', { readiness: 'READY', serviceSource: 'LEGACY_JWT' });
  assert.equal(approvals, 1);
  await checkSdkTransport();
})().catch(error => { console.error(error); process.exitCode = 1; });
