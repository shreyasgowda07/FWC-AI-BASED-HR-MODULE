(() => {
  document.querySelectorAll('[data-range-label]').forEach((label) => {
    const input = label.querySelector('input[type="range"]');
    const span = label.querySelector('[data-value]');
    if (!input || !span) return;
    const suffix = span.dataset.suffix || '';
    const update = () => {
      span.textContent = `${input.value}${suffix}`;
    };
    input.addEventListener('input', update);
    update();
  });
})();
