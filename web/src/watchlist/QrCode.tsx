import { useMemo } from 'react'
import { cn } from '@/lib/utils'
import { modules } from './qr'

/**
 * A QR code of `text`, drawn as SVG. Always black on white, whatever the theme:
 * scanners need the contrast.
 */
export function QrCode({
  text,
  label,
  className,
}: {
  text: string
  label: string
  className?: string
}) {
  const data = useMemo(() => modules(text), [text])
  const path = data
    .flatMap((row, y) =>
      row.map((dark, x) => (dark ? `M${x} ${y}h1v1h-1z` : '')),
    )
    .join('')
  return (
    <svg
      viewBox={`0 0 ${data.length} ${data.length}`}
      role="img"
      aria-label={label}
      shapeRendering="crispEdges"
      className={cn('bg-white', className)}
    >
      <path d={path} fill="#000" />
    </svg>
  )
}
