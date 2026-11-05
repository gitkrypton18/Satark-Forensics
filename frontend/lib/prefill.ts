/** Text handed from the landing page to the check page through this tab's session storage, never through the address. */
export const PREFILL_KEY = "satark:prefill";

export function readPrefill(): string {
  try {
    return sessionStorage.getItem(PREFILL_KEY) ?? "";
  } catch {
    return "";
  }
}

export function clearPrefill(): void {
  try {
    sessionStorage.removeItem(PREFILL_KEY);
  } catch {
    /* storage unavailable */
  }
}

export function savePrefill(text: string): void {
  try {
    sessionStorage.setItem(PREFILL_KEY, text.slice(0, 5000));
  } catch {
    /* storage unavailable: the check page simply opens empty */
  }
}
