export const GAP = '…';

export function pageNumbers(page, pageCount) {
  const pages = new Set([1, pageCount, page - 1, page, page + 1].filter(number => number >= 1 && number <= pageCount));
  const sorted = [...pages].sort((a, b) => a - b);
  return sorted.flatMap((number, index) => (index > 0 && number - sorted[index - 1] > 1 ? [GAP, number] : [number]));
}
