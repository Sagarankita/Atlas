export function formatVolume(usd) {
  const n = Number(usd) || 0;
  if (n >= 1_000_000_000) return `$${(n / 1_000_000_000).toFixed(1)}B`;
  if (n >= 1_000_000) return `$${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1_000) return `$${(n / 1_000).toFixed(1)}K`;
  return `$${n.toFixed(0)}`;
}

export function formatNumber(n) {
  return Number(n || 0).toLocaleString('en-US');
}

export function countryFlag(countryCode) {
  if (!countryCode || typeof countryCode !== 'string') return '🌐';
  const cc = countryCode.toUpperCase().trim();
  if (cc.length !== 2 || !/^[A-Z]{2}$/.test(cc)) return '🌐';
  try {
    return String.fromCodePoint(
      ...[...cc].map((c) => 0x1f1e6 - 65 + c.charCodeAt(0)),
    );
  } catch {
    return '🌐';
  }
}

export function timeAgo(iso) {
  if (!iso) return '';
  const then = new Date(iso).getTime();
  if (Number.isNaN(then)) return '';
  const secs = Math.max(1, Math.floor((Date.now() - then) / 1000));
  if (secs < 60) return `${secs}s ago`;
  const m = Math.floor(secs / 60);
  if (m < 60) return `${m}m ago`;
  const h = Math.floor(m / 60);
  if (h < 24) return `${h}h ago`;
  const d = Math.floor(h / 24);
  if (d < 30) return `${d}d ago`;
  const mo = Math.floor(d / 30);
  if (mo < 12) return `${mo}mo ago`;
  return `${Math.floor(mo / 12)}y ago`;
}

export function truncate(str, len) {
  if (!str) return '';
  return str.length > len ? str.slice(0, len - 1) + '…' : str;
}

export function slugify(name) {
  return String(name || '')
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/(^-|-$)/g, '');
}

export function sourceLabel(source) {
  switch (source) {
    case 'importyeti':
      return 'ImportYeti';
    case 'comtrade':
      return 'UN Comtrade';
    case 'inferred':
      return 'Inferred';
    default:
      return source || 'Unknown';
  }
}
