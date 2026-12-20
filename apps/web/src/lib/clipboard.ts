// Copy-to-clipboard outcomes, shared by the home page's code sample button and the API
// keys page. Pure, so it is unit tested without a DOM.

export type CopyLabel = "Copy" | "Copied" | "Copy failed";

/**
 * Writes `text` with `write` and gives the label to show: "Copied", or "Copy failed" when
 * the write rejects or throws (no clipboard in an insecure context, permission denied).
 */
export async function copyLabel(text: string, write: (s: string) => Promise<void>): Promise<CopyLabel> {
  try {
    await write(text);
    return "Copied";
  } catch {
    return "Copy failed";
  }
}

/** The outcome of the last copy, with the text it was for. */
export type CopyResult = { text: string; label: CopyLabel } | null;

/**
 * The label for a copy button beside `shown`: the last copy's outcome only if it was a copy
 * of `shown`. A newly shown text (a new API key) therefore reads "Copy" again, and a write
 * that finishes after the text changed never marks the new text as copied.
 */
export function copyButtonLabel(last: CopyResult, shown: string): CopyLabel {
  return last !== null && last.text === shown ? last.label : "Copy";
}
