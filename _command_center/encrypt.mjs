// Usage: CC_PASSWORD=... node _command_center/encrypt.mjs /path/outside/repo/content.json
// Writes command-center/data.json (ciphertext only). Never commit the plaintext file.
import { readFileSync, writeFileSync } from 'node:fs';
import { webcrypto as c } from 'node:crypto';
const [, , input] = process.argv;
const password = process.env.CC_PASSWORD;
if (!input || !password || password.length < 20) throw new Error('need a content file and CC_PASSWORD of 20+ characters');
const plain = JSON.stringify(JSON.parse(readFileSync(input, 'utf8')));
const salt = c.getRandomValues(new Uint8Array(16));
const iv = c.getRandomValues(new Uint8Array(12));
const iterations = 600000;
const base = await c.subtle.importKey('raw', new TextEncoder().encode(password), 'PBKDF2', false, ['deriveKey']);
const key = await c.subtle.deriveKey({ name: 'PBKDF2', salt, iterations, hash: 'SHA-256' }, base, { name: 'AES-GCM', length: 256 }, false, ['encrypt']);
const ct = new Uint8Array(await c.subtle.encrypt({ name: 'AES-GCM', iv }, key, new TextEncoder().encode(plain)));
const b64 = (u) => Buffer.from(u).toString('base64');
writeFileSync(new URL('../command-center/data.json', import.meta.url), JSON.stringify({ iterations, salt: b64(salt), iv: b64(iv), ct: b64(ct) }) + '\n');
