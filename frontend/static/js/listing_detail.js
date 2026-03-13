const detailPanel = document.getElementById('listingDetailPanel');

async function loadListingDetail() {
  const listingId = Number(detailPanel?.dataset.listingId || 0);
  if (!listingId) {
    detailPanel.innerHTML = '<p class="muted-text">Invalid listing ID.</p>';
    return;
  }

  const result = await window.BazeHub.api(`/listings/${listingId}`);
  const listing = result.listing;
  const images = Array.isArray(listing.images) ? listing.images : [];
  const gallery = images.length
    ? `
      <div class="detail-gallery">
        <img id="mainImage" class="main-image" src="${images[0].image_url}" alt="${listing.title}" />
        <div class="thumb-row">
          ${images
            .map(
              (img, index) => `
                <button class="thumb-btn ${index === 0 ? 'active' : ''}" type="button" data-src="${img.image_url}">
                  <img src="${img.image_url}" alt="Listing image ${index + 1}" />
                </button>
              `
            )
            .join('')}
        </div>
      </div>
    `
    : '<div class="image-empty">No image uploaded for this listing yet.</div>';

  detailPanel.innerHTML = `
    <div class="detail-header">
      <h2>${listing.title}</h2>
      <div class="price">${window.BazeHub.formatMoney(listing.price)}</div>
    </div>
    ${gallery}
    <p>${listing.description}</p>
    <div class="detail-meta">
      <span><strong>Category:</strong> ${listing.category}</span>
      <span><strong>Condition:</strong> ${listing.item_condition}</span>
      <span><strong>Location:</strong> ${listing.location}</span>
      <span><strong>Status:</strong> ${listing.status}</span>
    </div>
    <div class="seller-card">
      <h3>Seller</h3>
      ${listing.avatar_url ? `<img class="seller-avatar" src="${listing.avatar_url}" alt="${listing.seller_name}" />` : ''}
      <p><strong>${listing.seller_name}</strong></p>
      <p>${listing.department || 'N/A'} • ${listing.level || 'N/A'}</p>
      <p>Badge: ${listing.seller_trust_badge || 'New User'}</p>
      <p>${listing.seller_bio || 'No seller bio yet.'}</p>
      <p>${listing.seller_email}</p>
    </div>
    <div class="actions">
      <button type="button" class="btn" id="saveBtn">Save</button>
      <button type="button" class="btn" id="offerBtn">I'm Interested</button>
      <button type="button" class="btn ghost" id="chatBtn">Chat Seller</button>
      <button type="button" class="btn ghost" id="reportBtn">Report</button>
      <a class="btn ghost" href="/marketplace">Back to Marketplace</a>
    </div>
  `;

  const mainImage = document.getElementById('mainImage');
  const thumbButtons = Array.from(detailPanel.querySelectorAll('.thumb-btn'));
  thumbButtons.forEach((button) => {
    button.addEventListener('click', () => {
      const src = button.dataset.src;
      if (!src || !mainImage) return;
      mainImage.src = src;
      thumbButtons.forEach((other) => other.classList.remove('active'));
      button.classList.add('active');
    });
  });

  document.getElementById('saveBtn')?.addEventListener('click', async () => {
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

  document.getElementById('chatBtn')?.addEventListener('click', async () => {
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
      const created = await window.BazeHub.api('/chats', {
        method: 'POST',
        body: JSON.stringify({ listing_id: listing.id, seller_id: listing.seller_id }),
      });
      window.location.href = `/chats?chat_id=${created.chat_id}`;
    } catch (error) {
      window.BazeHub.showToast(error.message, true);
    }
  });

  document.getElementById('offerBtn')?.addEventListener('click', async () => {
    const user = window.BazeHub.state.user;
    if (!user) {
      window.BazeHub.showToast('Please login first.', true);
      return;
    }
    if (user.id === listing.seller_id) {
      window.BazeHub.showToast('This is your listing.', true);
      return;
    }
    if (listing.status !== 'active') {
      window.BazeHub.showToast('This listing is no longer active.', true);
      return;
    }

    const offeredPrice = window.prompt('Offer price (NGN):', String(listing.price));
    if (!offeredPrice) return;

    const offeredValue = Number(offeredPrice);
    if (!Number.isFinite(offeredValue) || offeredValue <= 0) {
      window.BazeHub.showToast('Please enter a valid offer amount.', true);
      return;
    }

    const message = window.prompt('Add a short message (optional):', '') || '';

    try {
      await window.BazeHub.api('/offers', {
        method: 'POST',
        body: JSON.stringify({
          listing_id: listing.id,
          offered_price: offeredValue,
          message,
        }),
      });
      window.BazeHub.showToast('Offer sent successfully.');
    } catch (error) {
      window.BazeHub.showToast(error.message, true);
    }
  });

  document.getElementById('reportBtn')?.addEventListener('click', async () => {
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
}

window.BazeHub.onReady(() => {
  loadListingDetail().catch((error) => {
    detailPanel.innerHTML = `<p class="muted-text">${error.message}</p>`;
  });
});
