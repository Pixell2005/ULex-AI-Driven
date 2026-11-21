// Test/build preload: forbid actual outbound HTTP while allowing mocked calls.
const blocked = () => { throw new Error("Offline stabilization: outbound HTTP forbidden"); };
globalThis.fetch = blocked;
for (const name of ["node:http", "node:https"]) {
  const protocol = require(name);
  protocol.request = blocked;
  protocol.get = blocked;
}
