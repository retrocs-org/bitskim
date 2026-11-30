'use strict';
// Progressive enhancement only: direct downloads and FAQ stay usable without JS.
const chooser = document.querySelector('[data-chooser]');
if (chooser) {
  chooser.hidden = false;
  const os = document.querySelector('#client-os');
  const cpu = document.querySelector('#client-cpu');
  const cards = [...chooser.querySelectorAll('[data-choice]')];
  function filterClients() {
    let count = 0;
    for (const card of cards) {
      card.hidden = !os.value || card.dataset.os !== os.value || (cpu.value && card.dataset.cpu !== cpu.value);
      if (!card.hidden) count++;
    }
    document.querySelector('#chooser-status').textContent = !os.value ? 'Choose a system to see matching published downloads.' : `${count} matching published ${count === 1 ? 'download' : 'downloads'}.`;
    chooser.querySelector('.chooser-help').hidden = !os.value || count !== 0;
  }
  os.addEventListener('change', filterClients);
  cpu.addEventListener('change', filterClients);
}
const faqSearch = document.querySelector('#faq-search');
if (faqSearch) {
  document.querySelector('[data-faq-search]').hidden = false;
  const items = [...document.querySelectorAll('.faq-answers > details')];
  const previous = new Map();
  const parent = document.querySelector('.faq-disclosure');
  let wasSearching = false;
  faqSearch.addEventListener('input', () => {
    const words = faqSearch.value.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean);
    if (words.length && !wasSearching) for (const item of items) previous.set(item, item.open);
    let count = 0;
    for (const item of items) {
      const text = (item.textContent + ' ' + (item.dataset.keywords || '')).toLocaleLowerCase();
      item.hidden = words.length > 0 && !words.every(word => text.includes(word));
      if (!item.hidden) count++;
      if (words.length) item.open = !item.hidden;
      else if (previous.has(item)) item.open = previous.get(item);
    }
    if (words.length) parent.open = true;
    document.querySelector('#faq-search-status').textContent = words.length ? `${count} matching ${count === 1 ? 'answer' : 'answers'}.` : 'Search questions and answers.';
    wasSearching = words.length > 0;
  });
}
