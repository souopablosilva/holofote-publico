/** Shared mock chrome helpers (static mockups only). */
export const CHEV = `<svg class="chev" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 4.5 6 7.5 9 4.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>`;

export const ICONS = {
  home: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/></svg>`,
  map: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="10" height="11" rx="1.5"/><rect x="15" y="3" width="6" height="6" rx="1.5"/><rect x="15" y="11" width="6" height="10" rx="1.5"/><rect x="3" y="16" width="10" height="5" rx="1.5"/></svg>`,
  search: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></svg>`,
  alert: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18h.01"/></svg>`,
  trend: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 16l5-5 4 4 7-8"/><path d="M14 7h6v6"/></svg>`,
};

export function topNav(active, { comparar = true } = {}) {
  const items = [
    ['inicio', 'Início'],
    ['explorar', 'Explorar'],
    ['buscar', 'Buscar'],
    ['holofote', 'No holofote'],
  ];
  if (comparar) items.push(['comparar', 'Comparar anos']);
  return items
    .map(([id, label]) => `<a href="#" ${id === active ? 'aria-current="page"' : ''}>${label}</a>`)
    .join('');
}

export function tabBar(active, { comparar = true } = {}) {
  const items = [
    ['inicio', 'Início', ICONS.home],
    ['explorar', 'Explorar', ICONS.map],
    ['buscar', 'Buscar', ICONS.search],
    ['holofote', 'Holofote', ICONS.alert],
  ];
  if (comparar) items.push(['comparar', 'Comparar', ICONS.trend]);
  const cols = items.length;
  return `<nav class="tabbar" style="grid-template-columns:repeat(${cols},1fr)" aria-label="Atalhos">${items
    .map(([id, label, icon]) => `<a href="#" ${id === active ? 'aria-current="page"' : ''}>${icon}${label}</a>`)
    .join('')}</nav>`;
}

export const YEARS = [
  { ano: 2026, tot: 'R$ 2,56 bi', parcial: 'até 10/12', atual: true },
  { ano: 2025, tot: 'R$ 2,41 bi' },
  { ano: 2024, tot: 'R$ 2,18 bi' },
  { ano: 2023, tot: 'R$ 1,97 bi' },
];

export function yearPopover(open) {
  return `<div class="popover" id="anoPop" role="listbox" aria-label="Escolher ano" ${open ? '' : 'hidden'}>
    ${YEARS.map(
      (y) => `<button type="button" class="opcao" role="option" ${y.atual ? 'aria-current="true"' : ''}>
        <span>${y.ano}${y.parcial ? ` · ${y.parcial}` : ''}</span>
        <span class="tot">${y.tot}</span>
      </button>`
    ).join('')}
    <p class="hint">2026 ainda em curso. Os totais mudam a cada atualização.</p>
  </div>`;
}
