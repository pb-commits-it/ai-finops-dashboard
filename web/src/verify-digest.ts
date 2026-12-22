export async function sha256Hex(
  bytes: Uint8Array,
  subtleImpl: SubtleCrypto,
): Promise<string> {
  const buf = new ArrayBuffer(bytes.byteLength);
  new Uint8Array(buf).set(bytes);
  const hashBuffer = await subtleImpl.digest('SHA-256', buf);
  const hashArray = new Uint8Array(hashBuffer);
  let out = '';
  for (let i = 0; i < hashArray.length; i += 1) {
    out += hashArray[i].toString(16).padStart(2, '0');
  }
  return out;
}

export async function verifySha256Hex(
  bytes: Uint8Array,
  expectedSha256: string,
  ...subtleArgs: [SubtleCrypto | undefined] | []
): Promise<string> {
  if (!/^[0-9a-f]{64}$/.test(expectedSha256)) {
    throw new Error(`Invalid expected SHA-256 pin: ${expectedSha256}`);
  }
  const subtle =
    subtleArgs.length > 0 ? subtleArgs[0] : globalThis.crypto?.subtle;
  if (!subtle) {
    throw new Error(
      'WebCrypto SHA-256 unavailable; refusing unverified JSON hydration',
    );
  }
  const actual = await sha256Hex(bytes, subtle);
  if (actual !== expectedSha256) {
    throw new Error(
      `SHA-256 mismatch: expected ${expectedSha256}, got ${actual}`,
    );
  }
  return actual;
}
