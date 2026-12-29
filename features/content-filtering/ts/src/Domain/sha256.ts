/**
 * Pure synchronous FIPS 180-4 SHA-256 hex digest over UTF-8 text (PURE-01, Task 044).
 * Keeps snapshot hashing synchronous so virtualized DOM nodes cannot mutate before snapshotting.
 */

const K: readonly number[] = Object.freeze([
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
]);

const H0: readonly number[] = Object.freeze([
  0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
]);

const ROUNDS = Array.from({ length: 64 }, (_, i) => i);
const EXTEND_INDICES = Array.from({ length: 48 }, (_, i) => i + 16);

function rotr(value: number, bits: number): number {
  return (value >>> bits) | (value << (32 - bits));
}

function encodeUtf8Bytes(text: string): readonly number[] {
  return Array.from(text).flatMap((symbol) => {
    const cp = symbol.codePointAt(0) ?? 0;
    if (cp <= 0x7f) return [cp];
    if (cp <= 0x7ff) return [0xc0 | (cp >> 6), 0x80 | (cp & 0x3f)];
    if (cp <= 0xffff) {
      return [0xe0 | (cp >> 12), 0x80 | ((cp >> 6) & 0x3f), 0x80 | (cp & 0x3f)];
    }
    return [
      0xf0 | (cp >> 18),
      0x80 | ((cp >> 12) & 0x3f),
      0x80 | ((cp >> 6) & 0x3f),
      0x80 | (cp & 0x3f),
    ];
  });
}

function padSha256Message(bytes: readonly number[]): readonly number[] {
  const bitLen = bytes.length * 8;
  const zeroPadLen = (55 - (bytes.length % 64) + 64) % 64;
  const highBits = Math.floor(bitLen / 0x100000000);
  const lowBits = bitLen >>> 0;
  return [
    ...bytes,
    0x80,
    ...Array.from({ length: zeroPadLen }, () => 0),
    (highBits >>> 24) & 0xff,
    (highBits >>> 16) & 0xff,
    (highBits >>> 8) & 0xff,
    highBits & 0xff,
    (lowBits >>> 24) & 0xff,
    (lowBits >>> 16) & 0xff,
    (lowBits >>> 8) & 0xff,
    lowBits & 0xff,
  ];
}

function expandBlockWords(padded: readonly number[], offset: number): readonly number[] {
  const initial = Array.from({ length: 16 }, (_, i) => {
    const base = offset + i * 4;
    return (
      (((padded[base] ?? 0) << 24) |
        ((padded[base + 1] ?? 0) << 16) |
        ((padded[base + 2] ?? 0) << 8) |
        (padded[base + 3] ?? 0)) >>>
      0
    );
  });
  return EXTEND_INDICES.reduce<readonly number[]>((words, i) => {
    const w15 = words[i - 15] ?? 0;
    const w2 = words[i - 2] ?? 0;
    const s0 = (rotr(w15, 7) ^ rotr(w15, 18) ^ (w15 >>> 3)) >>> 0;
    const s1 = (rotr(w2, 17) ^ rotr(w2, 19) ^ (w2 >>> 10)) >>> 0;
    const next = ((words[i - 16] ?? 0) + s0 + (words[i - 7] ?? 0) + s1) >>> 0;
    return [...words, next];
  }, initial);
}

function compressBlock(hash: readonly number[], words: readonly number[]): readonly number[] {
  const finalState = ROUNDS.reduce<readonly number[]>((state, i) => {
    const [a = 0, b = 0, c = 0, d = 0, e = 0, f = 0, g = 0, h = 0] = state;
    const s1 = (rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)) >>> 0;
    const ch = ((e & f) ^ (~e & g)) >>> 0;
    const t1 = (h + s1 + ch + (K[i] ?? 0) + (words[i] ?? 0)) >>> 0;
    const s0 = (rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)) >>> 0;
    const maj = ((a & b) ^ (a & c) ^ (b & c)) >>> 0;
    const t2 = (s0 + maj) >>> 0;
    return [(t1 + t2) >>> 0, a, b, c, (d + t1) >>> 0, e, f, g];
  }, hash);

  return hash.map((word, idx) => (word + (finalState[idx] ?? 0)) >>> 0);
}

/** Compute the lowercase 64-character SHA-256 hex digest of a UTF-8 string. */
export function sha256Hex(text: string): string {
  const padded = padSha256Message(encodeUtf8Bytes(text));
  const blockCount = padded.length / 64;
  const blockIndices = Array.from({ length: blockCount }, (_, i) => i);
  const digest = blockIndices.reduce<readonly number[]>(
    (hash, blockIdx) => compressBlock(hash, expandBlockWords(padded, blockIdx * 64)),
    H0,
  );
  return digest.map((word) => word.toString(16).padStart(8, "0")).join("");
}
