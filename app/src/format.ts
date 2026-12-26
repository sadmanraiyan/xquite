// Money arrives as text like "-12.50" and is only turned into a number to show it.
export function money(amount: string | number, currency = 'CAD'): string {
  const text = new Intl.NumberFormat('en-CA', {
    style: 'currency',
    currency,
    currencyDisplay: 'narrowSymbol',
  }).format(Math.abs(Number(amount)));
  return Number(amount) < 0 ? `\u2212${text}` : text;
}

// Dates are plain days. Building them from parts stops time zones shifting them.
function toDate(day: string): Date {
  const [year, month, date] = day.split('-').map(Number);
  return new Date(year, month - 1, date ?? 1);
}

export function dayLabel(day: string): string {
  return toDate(day).toLocaleDateString('en-CA', { weekday: 'short', month: 'short', day: 'numeric' });
}

export function shortDay(day: string): string {
  return toDate(day).toLocaleDateString('en-CA', { month: 'short', day: 'numeric' });
}

export function monthLabel(month: string, withYear = true): string {
  return toDate(month).toLocaleDateString('en-CA', withYear ? { month: 'long', year: 'numeric' } : { month: 'long' });
}

const CATEGORY_NAMES: Record<string, string> = { eating_out: 'Eating out' };

export function shortMonth(month: string): string {
  return toDate(month).toLocaleDateString('en-CA', { month: 'short' }).replace('.', '');
}

export function categoryLabel(category: string): string {
  return CATEGORY_NAMES[category] ?? category.charAt(0).toUpperCase() + category.slice(1);
}

export const KIND_NAMES = { chequing: 'Chequing', savings: 'Savings', credit_card: 'Credit card' };

// "MOVIE STREAMING CO" is hard to read, so show "Movie Streaming Co".
export function niceName(name: string): string {
  if (name !== name.toUpperCase() && name !== name.toLowerCase()) return name;
  return name.toLowerCase().replace(/(^|[\s/.#&-])([a-z])/g, (_, gap, letter) => gap + letter.toUpperCase())
    .replace(/\b(Atm|Bmo|Cibc|Td|Rbc)\b/g, (word) => word.toUpperCase());
}

/** Today on this device, as 2026-12-31. */
export function today(): string {
  const now = new Date();
  return [now.getFullYear(), now.getMonth() + 1, now.getDate()].map((part) => String(part).padStart(2, '0')).join('-');
}

/** The first day of the month this many months after the given one. */
export function addMonths(day: string, count: number): string {
  const [year, month] = day.split('-').map(Number);
  const total = year * 12 + month - 1 + count;
  return `${Math.floor(total / 12)}-${String((total % 12) + 1).padStart(2, '0')}-01`;
}

/** How many months from the first date to the second. Days are ignored. */
export function monthsBetween(from: string, to: string): number {
  const [a, b] = [from, to].map((day) => day.split('-').map(Number));
  return (b[0] - a[0]) * 12 + b[1] - a[1];
}

/** Reads "$1,200.50" as "1200.50". Gives null when it isn't clearly an amount. */
export function readAmount(text: string): string | null {
  const plain = text.replace(/[$\s]/g, '');
  if (!/^(\d+|\d{1,3}(,\d{3})+)?(\.\d{1,2})?$/.test(plain) || !/\d/.test(plain)) return null;
  const amount = plain.replace(/,/g, '').replace(/^\./, '0.');
  return amount.split('.')[0].length > 9 ? null : amount;
}
