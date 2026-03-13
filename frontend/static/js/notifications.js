const notificationsListEl = document.getElementById('notificationsList');
const notifMetaEl = document.getElementById('notifMeta');
const markAllReadBtn = document.getElementById('markAllReadBtn');

function notificationItem(notification) {
  const row = document.createElement('article');
  row.className = `compact-item notification-item ${notification.is_read ? '' : 'unread'}`;
  row.innerHTML = `
    <div class="notification-main">
      <strong>${notification.title}</strong>
      <p>${notification.body}</p>
      <small>${notification.notif_type} • ${new Date(notification.created_at).toLocaleString()}</small>
    </div>
    <div class="notification-actions">
      ${notification.is_read ? '<span class="muted-text">Read</span>' : '<button type="button" class="btn ghost">Mark read</button>'}
    </div>
  `;

  const markBtn = row.querySelector('button');
  if (markBtn) {
    markBtn.addEventListener('click', async () => {
      try {
        await window.BazeHub.api(`/notifications/${notification.id}/read`, { method: 'PATCH' });
        await loadNotifications();
      } catch (error) {
        window.BazeHub.showToast(error.message, true);
      }
    });
  }

  return row;
}

async function loadNotifications() {
  if (!window.BazeHub.state.user) {
    notifMetaEl.textContent = 'Please login first to view notifications.';
    notificationsListEl.innerHTML = '';
    return;
  }

  const result = await window.BazeHub.api('/notifications');
  const items = result.notifications;
  notifMetaEl.textContent = `${result.unread_count} unread notification(s)`;

  notificationsListEl.innerHTML = '';
  if (!items.length) {
    notificationsListEl.innerHTML = '<p class="muted-text">No notifications yet.</p>';
    return;
  }

  items.forEach((item) => notificationsListEl.appendChild(notificationItem(item)));
}

window.BazeHub.onReady(() => {
  loadNotifications().catch((error) => window.BazeHub.showToast(error.message, true));

  markAllReadBtn?.addEventListener('click', async () => {
    if (!window.BazeHub.state.user) {
      window.BazeHub.showToast('Please login first.', true);
      return;
    }
    try {
      await window.BazeHub.api('/notifications/read-all', { method: 'PATCH' });
      window.BazeHub.showToast('All notifications marked as read.');
      await loadNotifications();
    } catch (error) {
      window.BazeHub.showToast(error.message, true);
    }
  });
});
