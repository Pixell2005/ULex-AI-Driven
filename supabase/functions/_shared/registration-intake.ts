export type RegistrationFields = {
  name: string;
  email: string;
  nim: string;
  phone: string;
};

export type RegistrationIntake = {
  signal: AbortSignal;
  bodySignal: AbortSignal;
  claim: (fields: RegistrationFields, proof: File) => Promise<"allowed" | "replay" | "limited">;
};

export async function beforeDeadline<T>(signal: AbortSignal, operation: () => PromiseLike<T>): Promise<T> {
  signal.throwIfAborted();
  let abort: () => void = () => {};
  const expired = new Promise<never>((_, reject) => {
    abort = () => reject(signal.reason);
    signal.addEventListener("abort", abort, { once: true });
  });
  try {
    return await Promise.race([expired, Promise.resolve().then(() => {
      signal.throwIfAborted();
      return operation();
    })]);
  } finally {
    signal.removeEventListener("abort", abort);
  }
}

function hex(buffer: ArrayBuffer) {
  return Array.from(new Uint8Array(buffer), byte => byte.toString(16).padStart(2, "0")).join("");
}

export async function registrationFingerprints(secret: string, fields: RegistrationFields, proof: File) {
  const keyBytes = Uint8Array.from(secret.match(/../g)!, byte => Number.parseInt(byte, 16));
  const key = await crypto.subtle.importKey("raw", keyBytes, { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const proofHash = hex(await crypto.subtle.digest("SHA-256", await proof.arrayBuffer()));
  const sign = async (parts: string[]) => hex(await crypto.subtle.sign(
    "HMAC", key, new TextEncoder().encode(JSON.stringify(parts)),
  ));
  const [payload, email, nim] = await Promise.all([
    sign(["registration-v1", fields.name, fields.email, fields.nim, fields.phone, proof.type, proofHash]),
    sign(["email-v1", fields.email]),
    sign(["nim-v1", fields.nim]),
  ]);
  return { p_payload: payload, p_email: email, p_nim: nim };
}
