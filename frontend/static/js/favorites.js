const favoritesEl = document.getElementById('favorites');

async function loadFavorites() {
  favoritesEl.innerHTML = '';

  if (!window.BazeHub.state.user) {
    favoritesEl.innerHTML = '<p class="muted-text">Please login to view favorites.</p>';
    return;
  }

  const result = await window.BazeHub.api('/favorites');
  if (!result.favorites.length) {
    favoritesEl.innerHTML = '<p class="muted-text">No favorites yet.</p>';
    return;
  }

  result.favorites.forEach((item) => {
    const row = document.createElement('div');
    row.className = 'compact-item';
    row.innerHTML = `
      <strong>${item.title}</strong>
      <p>${window.BazeHub.formatMoney(item.price)} • ${item.category}</p>
      <small>Seller: ${item.seller_name}</small>
      <div class="actions">
        <button class="btn ghost" type="button">Remove</button>
        <a class="btn" href="/marketplace">View Marketplace</a>
      </div>
    `;

    row.querySelector('button').addEventListener('click', async () => {
      try {
        await window.BazeHub.api(`/favorites/${item.id}`, { method: 'DELETE' });
        window.BazeHub.showToast('Removed from favorites.');
        await loadFavorites();
      } catch (error) {
        window.BazeHub.showToast(error.message, true);
      }
    });

    favoritesEl.appendChild(row);
  });
}

window.BazeHub.onReady(() => {
  loadFavorites().catch((error) => window.BazeHub.showToast(error.message, true));
});
