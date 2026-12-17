import { useEffect, useState } from 'react';
const read = () => { const h = location.hash.replace(/^#/, ''); const [path, qs] = h.split('?'); return { path: path && path.startsWith('/') ? path : '/', query: new URLSearchParams(qs || '') }; };
export function useRoute() {
  const [r, setR] = useState(read);
  useEffect(() => { const h = () => { setR(read()); window.scrollTo(0, 0); }; window.addEventListener('hashchange', h); return () => window.removeEventListener('hashchange', h); }, []);
  return r;
}
export const navigate = (p) => { location.hash = '#' + p; };
export function Link({ to, children, ...rest }) { return <a href={'#' + to} {...rest}>{children}</a>; }
export function matchRoute(routes, path) {
  const segs = path.split('/').filter(Boolean);
  for (const route of routes) {
    const pat = route.path.split('/').filter(Boolean); if (pat.length !== segs.length) continue;
    const params = {}; let ok = true;
    pat.forEach((p, i) => { if (p.startsWith(':')) params[p.slice(1)] = decodeURIComponent(segs[i]); else if (p !== segs[i]) ok = false; });
    if (ok) return { route, params };
  }
  return null;
}
