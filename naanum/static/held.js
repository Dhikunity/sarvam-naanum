// A voice on its way from the page it was recorded on to the page where it is posted. It stays on this phone.

const PLACE = 'voice-on-its-way', PATH = '/voice-on-its-way';

export async function carry(blob, store = globalThis.caches) {
  const box = await store.open(PLACE);
  await box.put(PATH, new Response(blob, { headers: { 'Content-Type': blob.type } }));
}

/** The voice that was carried here, or null. It can be picked up once. */
export async function carried(store = globalThis.caches) {
  try {
    const reply = await (await store.open(PLACE)).match(PATH), blob = reply ? await reply.blob() : null;
    await store.delete(PLACE);
    return blob;
  } catch { return null; } // some phones keep nothing in private windows
}

export async function forgetCarried(store = globalThis.caches) {
  try { await store.delete(PLACE); } catch { /* nothing was kept */ }
}
