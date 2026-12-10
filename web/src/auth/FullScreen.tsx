import type { ReactNode } from 'react'

/** A centered page without the navigation: sign-in, onboarding, messages. */
export function FullScreen({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-svh items-center justify-center bg-background px-4 py-10 text-foreground">
      <div className="w-full max-w-md">{children}</div>
    </div>
  )
}
