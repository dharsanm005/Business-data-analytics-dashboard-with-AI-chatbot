(function () {
  const sidebar = document.querySelector('.sidebar');
  const chatPanel = document.querySelector('.chat-panel');
  const scrim = document.querySelector('.scrim');
  const menuToggle = document.querySelector('.menu-toggle');
  const chatToggle = document.querySelector('.chat-toggle-btn');
  const chatClose = document.querySelector('.chat-close-btn');

  function closeAll() {
    if (sidebar) sidebar.classList.remove('open');
    if (chatPanel) chatPanel.classList.remove('open');
    if (scrim) scrim.classList.remove('show');
  }

  if (menuToggle && sidebar) {
    menuToggle.addEventListener('click', () => {
      sidebar.classList.add('open');
      if (scrim) scrim.classList.add('show');
    });
  }

  if (chatToggle && chatPanel) {
    chatToggle.addEventListener('click', () => {
      chatPanel.classList.add('open');
      if (scrim) scrim.classList.add('show');
    });
  }

  if (chatClose) chatClose.addEventListener('click', closeAll);
  if (scrim) scrim.addEventListener('click', closeAll);
})();
