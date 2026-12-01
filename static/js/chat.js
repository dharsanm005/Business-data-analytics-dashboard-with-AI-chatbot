(function () {
  const panel = document.getElementById('chatMessages');
  if (!panel) return;

  const form = document.getElementById('chatForm');
  const textarea = document.getElementById('chatInput');
  const sendBtn = document.getElementById('chatSendBtn');
  const emptyState = document.getElementById('chatEmptyState');
  const sendUrl = panel.dataset.sendUrl;
  const csrfToken = document.querySelector('input[name="csrfmiddlewaretoken"]').value;

  const historyDataEl = document.getElementById('chat-history-data');
  const initialHistory = historyDataEl ? JSON.parse(historyDataEl.textContent) : [];

  function initials(role) {
    return role === 'user' ? 'You' : 'AI';
  }

  function appendMessage(role, content) {
    if (emptyState) emptyState.style.display = 'none';
    const row = document.createElement('div');
    row.className = `msg-row ${role}`;
    row.innerHTML = `
      <div class="msg-avatar">${initials(role)}</div>
      <div class="msg-bubble"></div>
    `;
    row.querySelector('.msg-bubble').textContent = content;
    panel.appendChild(row);
    panel.scrollTop = panel.scrollHeight;
    return row;
  }

  function appendTyping() {
    const row = document.createElement('div');
    row.className = 'msg-row assistant typing';
    row.id = 'typingIndicator';
    row.innerHTML = `
      <div class="msg-avatar">AI</div>
      <div class="msg-bubble">
        <span class="typing-dot"></span><span class="typing-dot"></span><span class="typing-dot"></span>
      </div>
    `;
    panel.appendChild(row);
    panel.scrollTop = panel.scrollHeight;
  }

  function removeTyping() {
    const el = document.getElementById('typingIndicator');
    if (el) el.remove();
  }

  initialHistory.forEach((m) => appendMessage(m.role, m.content));

  async function sendMessage(text) {
    appendMessage('user', text);
    appendTyping();
    sendBtn.disabled = true;

    try {
      const resp = await fetch(sendUrl, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': csrfToken,
        },
        body: JSON.stringify({ message: text }),
      });
      const data = await resp.json();
      removeTyping();
      if (resp.ok) {
        appendMessage('assistant', data.reply);
      } else {
        appendMessage('assistant', data.error || "Sorry, something went wrong. Please try again.");
      }
    } catch (err) {
      removeTyping();
      appendMessage('assistant', "I couldn't reach the server. Please check your connection and try again.");
    } finally {
      sendBtn.disabled = false;
    }
  }

  if (form) {
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      const text = textarea.value.trim();
      if (!text) return;
      textarea.value = '';
      textarea.style.height = 'auto';
      sendMessage(text);
    });
  }

  if (textarea) {
    textarea.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        form.requestSubmit();
      }
    });
    textarea.addEventListener('input', () => {
      textarea.style.height = 'auto';
      textarea.style.height = Math.min(textarea.scrollHeight, 100) + 'px';
    });
  }

  document.querySelectorAll('.chip').forEach((chip) => {
    chip.addEventListener('click', () => sendMessage(chip.dataset.question));
  });
})();
