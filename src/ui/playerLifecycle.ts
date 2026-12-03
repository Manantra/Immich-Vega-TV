// SPDX-License-Identifier: GPL-3.0-only
// Reserve a player slot until asynchronous initialization and cleanup finish.
// A rejected cleanup leaves resource ownership uncertain: fail closed until
// the application process is restarted rather than create another player.
export function createPlayerLifecycleQueue() {
  let tail: Promise<boolean> = Promise.resolve(true);
  return {
    acquire(start: () => Promise<void>, stop: () => Promise<void>) {
      const previous = tail;
      let closed = false;
      let attempted = false;
      let signalClose!: () => void;
      const closing = new Promise<void>(resolve => {signalClose = resolve;});
      const ready = previous.then(async allowed => {
        if (!allowed) throw new Error('Previous player cleanup failed');
        if (closed) return;
        attempted = true;
        await start();
      });
      const settled = ready.then(() => undefined, () => undefined);
      const released = previous.then(async allowed => {
        await settled;
        await closing;
        if (!allowed) return false;
        if (!attempted) return true;
        try {
          await stop();
          return true;
        } catch {
          return false;
        }
      });
      tail = released;
      return {
        ready,
        close() {
          closed = true;
          signalClose();
          return released;
        },
      };
    },
  };
}
