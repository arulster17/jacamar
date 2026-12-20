"use client";

import { useActionState, useState } from "react";

import { btn, btnDanger, btnSecondary, input, label } from "@/components/ui";
import { copyButtonLabel, copyLabel, type CopyResult } from "@/lib/clipboard";

import { createKeyAction, revokeKeyAction } from "./actions";

export function CreateKeyForm() {
  const [state, action, pending] = useActionState(createKeyAction, undefined);
  // Keyed by the key it copied: a newly created key shows "Copy" again (copyButtonLabel).
  const [lastCopy, setLastCopy] = useState<CopyResult>(null);

  return (
    <div className="space-y-4">
      <form action={action} className="grid gap-3 sm:grid-cols-[1fr_12rem_auto] sm:items-end">
        <div>
          <label htmlFor="name" className={label}>
            Name
          </label>
          <input id="name" name="name" maxLength={100} placeholder="e.g. production backend" className={`${input} mt-1`} />
        </div>
        <div>
          <label htmlFor="spend_limit" className={label}>
            Spend limit (USD, optional)
          </label>
          <input id="spend_limit" name="spend_limit" inputMode="decimal" placeholder="no limit" className={`${input} mt-1`} />
        </div>
        <button type="submit" disabled={pending} className={btn}>
          {pending ? "Creating…" : "Create key"}
        </button>
      </form>
      {state && !state.ok ? <p className="text-sm text-home-danger">{state.error}</p> : null}
      {state?.ok ? (
        <div className="rounded-[3px] border border-home-gold/60 bg-home-gold/10 p-4">
          <p className="text-sm font-medium text-home-gold">
            Copy your new key{state.name ? ` “${state.name}”` : ""} now. It will not be shown again.
          </p>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <code className="break-all rounded-[3px] bg-home-ground px-2 py-1 font-code text-xs text-home-text ring-1 ring-home-gold/40" data-testid="new-key">
              {state.plaintext}
            </code>
            <button
              type="button"
              className={btnSecondary}
              onClick={() => {
                const text = state.plaintext;
                void copyLabel(text, (s) => navigator.clipboard.writeText(s)).then((l) => setLastCopy({ text, label: l }));
              }}
            >
              <span aria-live="polite">{copyButtonLabel(lastCopy, state.plaintext)}</span>
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}

export function RevokeKeyButton({ keyId, keyLabel }: { keyId: string; keyLabel: string }) {
  const [state, action, pending] = useActionState(revokeKeyAction, undefined);
  return (
    <form
      action={action}
      onSubmit={(e) => {
        if (!confirm(`Revoke ${keyLabel}? Requests with it will fail within a few seconds. This cannot be undone.`)) {
          e.preventDefault();
        }
      }}
    >
      <input type="hidden" name="key_id" value={keyId} />
      <button type="submit" disabled={pending} className={btnDanger}>
        {pending ? "Revoking…" : "Revoke"}
      </button>
      {state?.error ? <p className="mt-1 text-xs text-home-danger">{state.error}</p> : null}
    </form>
  );
}
