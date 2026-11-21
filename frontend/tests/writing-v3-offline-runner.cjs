// Full, unfiltered Vitest run; preserve existing docs and block external HTTP.
const fs = require('node:fs'), path = require('node:path'), os = require('node:os');
const {spawnSync} = require('node:child_process');
const frontend = path.resolve(__dirname, '..');
const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'ulex-generalization-'));
const guard = path.join(temporary, 'guard.cjs');
fs.writeFileSync(guard, `
const fs=require('node:fs'),path=require('node:path');
const docs=path.resolve(process.cwd(),'../docs'),temp=__dirname;
const original=fs.writeFileSync;
fs.writeFileSync=function(p,...args){
 if(typeof p==='string'&&path.dirname(path.resolve(p))===docs)p=path.join(temp,path.basename(p));
 return original.call(this,p,...args);
};
globalThis.fetch=async()=>{throw new Error('External fetch forbidden during offline verification')};
for(const name of ['node:http','node:https']){
 const mod=require(name),request=mod.request;
 mod.request=function(...args){
  const first=args[0],host=typeof first==='string'||first instanceof URL?new URL(first).hostname:first?.hostname||first?.host||'localhost';
  if(!['localhost','127.0.0.1','::1','[::1]'].includes(host))throw new Error('External HTTP forbidden during offline verification');
  return request.apply(this,args);
 };
}
require('node:module').syncBuiltinESMExports();
`);
let exitCode = 1;
try {
  const result = spawnSync(process.execPath, ['--require', guard, 'node_modules/vitest/vitest.mjs',
    'run', ...process.argv.slice(2), '--config', 'vitest.config.ts', '--configLoader', 'runner', '--no-cache', '--reporter=json'],
    {cwd: frontend, encoding: 'utf8', timeout: 180000, maxBuffer: 20 * 1024 * 1024});
  const stdout = (result.stdout || '').replace(/\x1b\[[0-9;]*m/g, '');
  const report = JSON.parse(stdout.slice(stdout.indexOf('{')));
  const files = report.testResults.map(row => ({name: path.basename(row.name), status: row.status,
    tests: row.assertionResults.map(test => ({name: test.fullName, status: test.status, failures: test.failureMessages}))}));
  const summary = {tests: report.numTotalTests, passed: report.numPassedTests, failed: report.numFailedTests,
    skipped: report.numPendingTests, files, exit_code: result.status, external_http_blocked: true,
    unfiltered: process.argv.length === 2, configuration: 'vitest.config.ts', default_worker_pool: true};
  fs.writeFileSync(path.resolve(frontend, '../docs/ulex-writing-v3-frontend.json'), JSON.stringify(summary, null, 2) + '\n');
  console.log(JSON.stringify({...summary, files: files.length}));
  exitCode = result.status ?? 1;
} finally {
  // Delete only this runner's own verified temporary directory outside checkout.
  const resolved = fs.realpathSync(temporary), tempRoot = fs.realpathSync(os.tmpdir());
  if (!resolved.startsWith(tempRoot + path.sep) || !path.basename(resolved).startsWith('ulex-generalization-')) {
    throw new Error('Unexpected temporary directory; cleanup refused');
  }
  fs.rmSync(resolved, {recursive: true, force: true});
}
process.exitCode = exitCode;
