"use strict";
// WebAuthn PRF output stays in the browser. A vault passphrase remains the recovery path.
const deviceKey = (() => {
  const random = (n) => crypto.getRandomValues(new Uint8Array(n));
  const enc = new TextEncoder();
  const b64 = (bytes) => btoa(String.fromCharCode(...new Uint8Array(bytes)));
  const raw = (value) => Uint8Array.from(atob(value), (c) => c.charCodeAt(0));
  async function key(id, salt) {
    const response = await navigator.credentials.get({
      publicKey: {
        challenge: random(32),
        userVerification: "required",
        allowCredentials: [{ type: "public-key", id: raw(id) }],
        extensions: { prf: { eval: { first: raw(salt) } } },
      },
    });
    const bits = response.getClientExtensionResults().prf?.results?.first;
    if (!bits)
      throw Error("This device does not support PRF. Use your passphrase.");
    return crypto.subtle.importKey("raw", bits, "AES-GCM", false, [
      "encrypt",
      "decrypt",
    ]);
  }
  return {
    async enable(name, password) {
      const credential = await navigator.credentials.create({
        publicKey: {
          rp: { name: "Ternvault" },
          user: { id: random(32), name, displayName: name },
          challenge: random(32),
          pubKeyCredParams: [
            { alg: -7, type: "public-key" },
            { alg: -257, type: "public-key" },
          ],
          authenticatorSelection: {
            authenticatorAttachment: "platform",
            userVerification: "required",
          },
          extensions: { prf: {} },
        },
      });
      if (!credential.getClientExtensionResults().prf?.enabled)
        throw Error("Your authenticator does not support PRF.");
      const id = b64(credential.rawId),
        salt = b64(random(32)),
        iv = random(12);
      const box = await crypto.subtle.encrypt(
        { name: "AES-GCM", iv, additionalData: enc.encode(name) },
        await key(id, salt),
        enc.encode(password),
      );
      return JSON.stringify({ id, salt, iv: b64(iv), box: b64(box) });
    },
    async unlock(name, wrapped) {
      const { id, salt, iv, box } = JSON.parse(wrapped);
      const bytes = await crypto.subtle.decrypt(
        { name: "AES-GCM", iv: raw(iv), additionalData: enc.encode(name) },
        await key(id, salt),
        raw(box),
      );
      return new TextDecoder().decode(bytes);
    },
  };
})();
