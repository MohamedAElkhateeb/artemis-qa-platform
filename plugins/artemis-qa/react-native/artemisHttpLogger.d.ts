export interface ArtemisHttpLoggerOptions {
  /** Default true. Pass __DEV__ so it never runs in a release build. */
  enabled?: boolean;
  /** Characters kept per request or response body. Default 65536. */
  maxBody?: number;
  /** Also print uncaught JS errors. Default true. */
  errors?: boolean;
  /** Also wrap a global fetch() that does not use XMLHttpRequest (Expo SDK 56+). Default true. */
  fetch?: boolean;
}
/** Patch XMLHttpRequest (used by fetch and axios in React Native), and a native fetch(), once. Returns false when it did nothing. */
export function installArtemisHttpLogger(options?: ArtemisHttpLoggerOptions): boolean;
