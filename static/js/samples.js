// Example samples section: shows the panel of one training stage at a time,
// and opens or closes long samples.

const stageTabs = [...document.querySelectorAll('.stage-tab')];

function selectStage(chosenTab) {
  for (const tab of stageTabs) {
    const isChosen = tab === chosenTab;
    tab.setAttribute('aria-selected', String(isChosen));
    tab.tabIndex = isChosen ? 0 : -1;
    document.getElementById(tab.getAttribute('aria-controls')).hidden = !isChosen;
  }
  // Stop a recording that is still playing in the panel we leave
  for (const audio of document.querySelectorAll('#samples audio')) {
    audio.pause();
  }
}

const ARROW_STEPS = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 };

stageTabs.forEach((tab, index) => {
  tab.addEventListener('click', () => selectStage(tab));
  tab.addEventListener('keydown', (event) => {
    const step = ARROW_STEPS[event.key];
    if (!step) return;
    event.preventDefault();
    const nextTab = stageTabs[(index + step + stageTabs.length) % stageTabs.length];
    nextTab.focus();
    selectStage(nextTab);
  });
});

for (const button of document.querySelectorAll('.clamp-toggle')) {
  button.addEventListener('click', () => {
    const box = document.getElementById(button.getAttribute('aria-controls'));
    const isOpen = box.classList.toggle('is-open');
    button.setAttribute('aria-expanded', String(isOpen));
    button.textContent = isOpen ? button.dataset.less : button.dataset.more;
  });
}
