const chatListEl = document.getElementById('chatList');
const messageListEl = document.getElementById('messageList');
const messageForm = document.getElementById('messageForm');

let activeChatId = null;

function renderMessages(messages) {
  messageListEl.innerHTML = '';
  if (!messages.length) {
    messageListEl.innerHTML = '<p class="muted-text">No messages yet.</p>';
    return;
  }

  messages.forEach((message) => {
    const row = document.createElement('div');
    row.className = 'message';
    row.innerHTML = `
      <strong>${message.sender_name}</strong>
      <small>${new Date(message.created_at).toLocaleString()}</small>
      <p>${message.body}</p>
    `;
    messageListEl.appendChild(row);
  });
}

async function openChat(chatId) {
  activeChatId = chatId;
  const result = await window.BazeHub.api(`/chats/${chatId}/messages`);
  renderMessages(result.messages);
}

async function loadChats() {
  chatListEl.innerHTML = '';
  messageListEl.innerHTML = '';

  if (!window.BazeHub.state.user) {
    chatListEl.innerHTML = '<p class="muted-text">Please login to view chats.</p>';
    return;
  }

  const result = await window.BazeHub.api('/chats');
  if (!result.chats.length) {
    chatListEl.innerHTML = '<p class="muted-text">No chats yet.</p>';
    return;
  }

  result.chats.forEach((chat) => {
    const row = document.createElement('div');
    row.className = 'compact-item';
    row.innerHTML = `
      <strong>${chat.other_user_name}</strong>
      <p>${chat.listing_title || 'General chat'}</p>
      <small>${chat.last_message || 'No message yet'}</small>
    `;
    row.addEventListener('click', () => {
      openChat(chat.id).catch((error) => window.BazeHub.showToast(error.message, true));
    });
    chatListEl.appendChild(row);
  });

  const queryChatId = Number(new URLSearchParams(window.location.search).get('chat_id'));
  const initialChatId = queryChatId || result.chats[0].id;
  if (initialChatId) {
    await openChat(initialChatId);
  }
}

window.BazeHub.onReady(() => {
  loadChats().catch((error) => window.BazeHub.showToast(error.message, true));

  messageForm?.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (!activeChatId) {
      window.BazeHub.showToast('Select a chat first.', true);
      return;
    }

    const form = new FormData(messageForm);
    const body = String(form.get('body') || '').trim();
    if (!body) return;

    try {
      await window.BazeHub.api(`/chats/${activeChatId}/messages`, {
        method: 'POST',
        body: JSON.stringify({ body }),
      });
      messageForm.reset();
      await openChat(activeChatId);
      await loadChats();
    } catch (error) {
      window.BazeHub.showToast(error.message, true);
    }
  });
});
