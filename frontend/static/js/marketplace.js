const listingForm = document.getElementById('listingForm');
const searchForm = document.getElementById('searchForm');
const clearSearchBtn = document.getElementById('clearSearch');
const listingsEl = document.getElementById('listings');

function listingCard(listing) {
  const card = document.createElement('article');
  card.className = 'listing-card';
  const thumbnail = listing.thumbnail_url
    ? `<img class="listing-thumb" src="${listing.thumbnail_url}" alt="${listing.title}" />`
    : '<div class="listing-thumb placeholder">No image</div>';
  card.innerHTML = `
    ${thumbnail}
    <h3>${listing.title}</h3>
    <div class="price">${window.BazeHub.formatMoney(listing.price)}</div>
    <p>${listing.description}</p>
    <small>${listing.category} • ${listing.item_condition} • ${listing.location}</small>
    <small>Seller: ${listing.seller_name} • ${listing.seller_trust_badge || 'New User'}</small>
    <div class="actions">
      <button type="button" class="btn" data-action="favorite">Save</button>
      <button type="button" class="btn ghost" data-action="chat">Chat Seller</button>
      <button type="button" class="btn ghost" data-action="report">Report</button>
      <a class="btn ghost" href="/listing/${listing.id}">View Detail</a>
    </div>
  `;

  card.querySelector('[data-action="favorite"]').addEventListener('click', async () => {
    if (!window.BazeHub.state.user) {
      window.BazeHub.showToast('Please login first.', true);
      return;
    }

    try {
      await window.BazeHub.api(`/favorites/${listing.id}`, { method: 'POST' });
      window.BazeHub.showToast('Saved to favorites.');
    } catch (error) {
      window.BazeHub.showToast(error.message, true);
    }
  });

  card.querySelector('[data-action="chat"]').addEventListener('click', async () => {
    const user = window.BazeHub.state.user;
    if (!user) {
      window.BazeHub.showToast('Please login first.', true);
      return;
    }
    if (user.id === listing.seller_id) {
      window.BazeHub.showToast('This is your listing.', true);
      return;
    }

    try {
      const result = await window.BazeHub.api('/chats', {
        method: 'POST',
        body: JSON.stringify({ listing_id: listing.id, seller_id: listing.seller_id }),
      });
      window.BazeHub.showToast(result.existing ? 'Opened existing chat.' : 'New chat created.');
      window.location.href = `/chats?chat_id=${result.chat_id}`;
    } catch (error) {
      window.BazeHub.showToast(error.message, true);
    }
  });

  card.querySelector('[data-action="report"]').addEventListener('click', async () => {
    if (!window.BazeHub.state.user) {
      window.BazeHub.showToast('Please login first.', true);
      return;
    }

    const reason = window.prompt('Reason for report (minimum 5 characters):');
    if (!reason) return;

    try {
      await window.BazeHub.api('/reports', {
        method: 'POST',
        body: JSON.stringify({ target_type: 'listing', target_id: listing.id, reason }),
      });
      window.BazeHub.showToast('Report submitted.');
    } catch (error) {
      window.BazeHub.showToast(error.message, true);
    }
  });

  return card;
}

async function loadListings(query = {}) {
  const params = new URLSearchParams();
  Object.entries(query).forEach(([key, value]) => {
    if (value !== '' && value !== null && value !== undefined) {
      params.set(key, value);
    }
  });

  const response = await window.BazeHub.api(`/listings?${params.toString()}`);
  listingsEl.innerHTML = '';

  if (!response.listings.length) {
    listingsEl.innerHTML = '<p class="muted-text">No listings found.</p>';
    return;
  }

  response.listings.forEach((listing) => listingsEl.appendChild(listingCard(listing)));
}

window.BazeHub.onReady(() => {
  loadListings().catch((error) => window.BazeHub.showToast(error.message, true));

  searchForm?.addEventListener('submit', async (event) => {
    event.preventDefault();
    const form = new FormData(searchForm);
    const query = Object.fromEntries(form.entries());
    try {
      await loadListings(query);
    } catch (error) {
      window.BazeHub.showToast(error.message, true);
    }
  });

  clearSearchBtn?.addEventListener('click', async () => {
    searchForm.reset();
    await loadListings();
  });

  listingForm?.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (!window.BazeHub.state.user) {
      window.BazeHub.showToast('Please login before posting.', true);
      return;
    }

    const form = new FormData(listingForm);
    const selectedImages = Array.from(form.getAll('images')).filter((file) => file && file.name);
    const payload = Object.fromEntries(form.entries());
    delete payload.images;

    try {
      const created = await window.BazeHub.api('/listings', {
        method: 'POST',
        body: JSON.stringify(payload),
      });

      let uploadWarning = '';
      if (selectedImages.length > 0) {
        const imageForm = new FormData();
        selectedImages.slice(0, 8).forEach((image) => imageForm.append('images', image));
        try {
          await window.BazeHub.api(`/listings/${created.listing_id}/images`, {
            method: 'POST',
            body: imageForm,
          });
        } catch (error) {
          uploadWarning = error.message || 'Image upload failed';
        }
      }

      listingForm.reset();
      if (uploadWarning) {
        window.BazeHub.showToast(`Listing posted, but image upload failed: ${uploadWarning}`, true);
      } else {
        window.BazeHub.showToast('Listing posted successfully.');
      }
      await loadListings();
    } catch (error) {
      window.BazeHub.showToast(error.message, true);
    }
  });
});
