import { signOutAction } from "@/app/actions";
import { focusRing } from "@/app/_home/styles";

const defaultClass = `inline-flex min-h-11 cursor-pointer items-center text-sm text-home-muted transition-colors hover:text-home-gold ${focusRing}`;

export function SignOutButton({ className = defaultClass }: { className?: string }) {
  return (
    <form action={signOutAction}>
      <button type="submit" className={className}>
        Sign out
      </button>
    </form>
  );
}
