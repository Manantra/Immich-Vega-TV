// SPDX-License-Identifier: GPL-3.0-only
// Owns both a pending connection and an established connection.
export type ConnectionHandle = {close: () => void; demo: boolean};
export class ConnectionSlot {
  private current: ConnectionHandle | null = null;
  get hasLiveConnection(): boolean {return this.current !== null && !this.current.demo;}
  replace(handle: ConnectionHandle): void {
    this.clear();
    this.current = handle;
  }
  owns(handle: ConnectionHandle): boolean {return this.current === handle;}
  clearIfOwned(handle: ConnectionHandle): void {
    if (this.owns(handle)) this.clear();
  }
  clear(): void {
    const handle = this.current;
    this.current = null;
    // Invalidate ownership before invoking external cleanup.
    if (handle) handle.close();
  }
}
