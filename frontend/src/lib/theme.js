import { useEffect, useState } from 'react';
import { store } from './utils.js';
const get = () => { const t = store.get('lla_theme'); return t === 'dark' || t === 'light' ? t : (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'); };
export function useTheme() {
  const [theme, setTheme] = useState(get);
  useEffect(() => { document.documentElement.setAttribute('data-theme', theme); }, [theme]);
  return [theme, () => { const n = theme === 'dark' ? 'light' : 'dark'; store.set('lla_theme', n); setTheme(n); }];
}
