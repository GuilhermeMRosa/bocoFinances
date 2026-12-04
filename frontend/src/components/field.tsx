import type { ComponentProps, ReactNode } from 'react'
import { Label } from '@/components/ui/label'

export function Field({ id, label, children }: { id: string; label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      {children}
    </div>
  )
}

export function Select(props: ComponentProps<'select'>) {
  return (
    <select
      {...props}
      className="h-8 w-full rounded-lg border border-input bg-card px-2 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
    />
  )
}

export function ErrorMessage({ children }: { children: string }) {
  return (
    <p role="alert" className="text-sm text-destructive empty:hidden">
      {children}
    </p>
  )
}
