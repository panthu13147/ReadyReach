const ACRONYMS = new Map<string, string>([
  ['ct', 'CT'],
  ['icu', 'ICU'],
  ['picu', 'PICU'],
  ['ot', 'OT'],
  ['pci', 'PCI'],
  ['rosc', 'ROSC'],
  ['lkw', 'LKW'],
  ['o', 'O'],
  ['bp', 'BP'],
  ['hr', 'HR'],
  ['bpm', 'bpm'],
  ['spo2', 'SpO₂'],
  ['pct', '%'],
]);

export function humanizeKey(raw: string): string {
  return raw
    .split('_')
    .map((word) => {
      const lower = word.toLowerCase();
      return ACRONYMS.get(lower) ?? lower.charAt(0).toUpperCase() + lower.slice(1);
    })
    .join(' ');
}

export function formatMinutes(value: number): string {
  return Number.isInteger(value) ? `${value}` : value.toFixed(1);
}

export function formatSimTime(isoUtc: string): string {
  const date = new Date(isoUtc);
  if (Number.isNaN(date.getTime())) return isoUtc;
  const ist = new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    day: '2-digit',
    month: 'short',
  }).format(date);
  return `${ist} IST`;
}

export function formatShortTime(isoUtc: string): string {
  const date = new Date(isoUtc);
  if (Number.isNaN(date.getTime())) return isoUtc;
  return new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  }).format(date);
}
