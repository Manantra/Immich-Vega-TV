// SPDX-License-Identifier: GPL-3.0-only
// Owns both a pending connection and an established connection.
export type ConnectionHandle = {close: () => void | boolean; demo: boolean};
export class ConnectionSlot {
  private current: ConnectionHandle | null = null;
  private failed = false;
  private closing = false;
  private readonly retired = new WeakSet<ConnectionHandle>();
  get hasLiveConnection(): boolean {return this.current !== null && !this.current.demo;}
  get cleanupFailed(): boolean {return this.failed;}
  private dispose(handle: ConnectionHandle): boolean {
    if (this.retired.has(handle)) return !this.failed;
    this.retired.add(handle);
    try {
      const result = handle.close();
      // Native owners must affirm successful cleanup. Demo owners may be void.
      if (result === true || (handle.demo && result === undefined)) return true;
    } catch {}
    this.failed = true;
    return false;
  }
  replace(handle: ConnectionHandle): boolean {
    if (this.retired.has(handle)) return false;
    if (this.current === handle) return !this.failed && !this.closing;
    if (!this.clear()) {
      // The factory may already have returned an unadmitted handle.
      // Do not leak it or allow it to acquire ownership.
      this.dispose(handle);
      return false;
    }
    this.current = handle;
    return true;
  }
  owns(handle: ConnectionHandle): boolean {return this.current === handle;}
  clearIfOwned(handle: ConnectionHandle): boolean {
    return this.owns(handle) ? this.clear() : !this.failed;
  }
  clear(): boolean {
    if (this.closing) {this.failed = true; return false;}
    const handle = this.current;
    this.current = null;
    // Invalidate ownership before invoking external cleanup.
    if (handle) {
      this.closing = true;
      try {this.dispose(handle);}
      finally {this.closing = false;}
    }
    return !this.failed;
  }
}
