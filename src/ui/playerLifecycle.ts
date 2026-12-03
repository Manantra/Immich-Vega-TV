// SPDX-License-Identifier: GPL-3.0-only
// Reserve a player slot until asynchronous initialization and cleanup finish.
// A rejected cleanup leaves resource ownership uncertain: fail closed until
// the application process is restarted rather than create another player.
export function createPlayerLifecycleQueue() {
  let tail: Promise<boolean> = Promise.resolve(true);
  return {
    acquire(start: (isOpen: () => boolean) => Promise<void>, stop: () => Promise<void>) {
      const previous = tail;
      let closed = false;
      let attempted = false;
      let signalClose!: () => void;
      const closing = new Promise<void>(resolve => {signalClose = resolve;});
      const ready = previous.then(async allowed => {
        if (!allowed) throw new Error('Previous player cleanup failed');
        if (closed) return;
        attempted = true;
        // The owner must recheck after asynchronous initialization before
        // attaching a surface, source or event handlers.
        await start(() => !closed);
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

// Both normal unmount and the synchronous background callback own the same
// release. Never issue another native destruction after a failed/uncertain one.
export function createPlayerRelease(stopAsync: () => Promise<void>, stopSync: () => boolean) {
  let state: 'open'|'async'|'success'|'failed' = 'open';
  let pending: Promise<void> | undefined;
  return {
    releaseNow(): boolean {
      if (state !== 'open') return state === 'success';
      state = 'failed';
      try {
        if (stopSync()) { state = 'success'; return true; }
      } catch {}
      return false;
    },
    async release(): Promise<void> {
      if (state === 'success') return;
      if (state === 'failed') throw new Error('Player release failed');
      if (pending) return pending;
      state = 'async';
      pending = Promise.resolve().then(stopAsync).then(
        () => { state = 'success'; },
        () => { state = 'failed'; throw new Error('Player release failed'); },
      );
      return pending;
    },
  };
}
