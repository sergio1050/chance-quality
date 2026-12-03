export function formatLoss(value: number): string {
  return value.toFixed(3)
}

export function formatSigned(value: number): string {
  const text = value.toFixed(3)
  return value > 0 ? `+${text}` : text
}

export function formatPercent(value: number): string {
  return `${(value * 100).toFixed(1)}%`
}

export function formatDate(iso: string): string {
  const [year, month, day] = iso.split("-").map(Number)
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
  if (!year || !month || !day) return iso
  return `${day} ${months[month - 1]} ${year}`
}
