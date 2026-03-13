const incomingOffersEl = document.getElementById('incomingOffers');
const outgoingOffersEl = document.getElementById('outgoingOffers');
const transactionListEl = document.getElementById('transactionList');

const statusLabels = {
  pending: 'Pending',
  accepted: 'Accepted',
  countered: 'Countered',
  rejected: 'Rejected',
  canceled: 'Canceled',
  completed: 'Completed',
};

function statusPill(status) {
  const safe = statusLabels[status] ? status : 'pending';
  const label = statusLabels[safe] || 'Pending';
  return `<span class="status-pill ${safe}">${label}</span>`;
}

function offerRow(offer, role) {
  const row = document.createElement('article');
  row.className = 'compact-item offer-row';

  const isSeller = role === 'seller';
  const isBuyer = role === 'buyer';
  const isCreator = offer.created_by === (isBuyer ? offer.buyer_id : offer.seller_id);
  const isReceiver = !isCreator;
  const messageLine = offer.message ? `<small>${offer.message}</small>` : '<small class="muted-text">No message provided.</small>';

  row.innerHTML = `
    <div class="offer-top">
      <strong>${offer.listing_title}</strong>
      ${statusPill(offer.status)}
    </div>
    <p class="offer-price">${window.BazeHub.formatMoney(offer.offered_price)} offer</p>
    <small>${isSeller ? `Buyer: ${offer.buyer_name}` : `Seller: ${offer.seller_name}`}</small>
    <small>Listing price: ${window.BazeHub.formatMoney(offer.listing_price)} • ${offer.listing_status}</small>
    ${messageLine}
    <div class="row-actions">
      <a class="btn ghost" href="/listing/${offer.listing_id}">View Listing</a>
    </div>
  `;

  const actions = row.querySelector('.row-actions');

  if (offer.status === 'pending' && isReceiver) {
    const acceptBtn = document.createElement('button');
    acceptBtn.className = 'btn';
    acceptBtn.type = 'button';
    acceptBtn.textContent = 'Accept';
    acceptBtn.addEventListener('click', async () => {
      try {
        await window.BazeHub.api(`/offers/${offer.id}/status`, {
          method: 'PATCH',
          body: JSON.stringify({ status: 'accepted' }),
        });
        window.BazeHub.showToast('Offer accepted.');
        await loadAll();
      } catch (error) {
        window.BazeHub.showToast(error.message, true);
      }
    });

    const rejectBtn = document.createElement('button');
    rejectBtn.className = 'btn ghost';
    rejectBtn.type = 'button';
    rejectBtn.textContent = 'Reject';
    rejectBtn.addEventListener('click', async () => {
      try {
        await window.BazeHub.api(`/offers/${offer.id}/status`, {
          method: 'PATCH',
          body: JSON.stringify({ status: 'rejected' }),
        });
        window.BazeHub.showToast('Offer rejected.');
        await loadAll();
      } catch (error) {
        window.BazeHub.showToast(error.message, true);
      }
    });

    const counterBtn = document.createElement('button');
    counterBtn.className = 'btn ghost';
    counterBtn.type = 'button';
    counterBtn.textContent = 'Counter';
    counterBtn.addEventListener('click', async () => {
      const offeredPrice = window.prompt('Counter-offer price (NGN):', String(offer.offered_price));
      if (!offeredPrice) return;
      const offeredValue = Number(offeredPrice);
      if (!Number.isFinite(offeredValue) || offeredValue <= 0) {
        window.BazeHub.showToast('Please enter a valid offer amount.', true);
        return;
      }
      const message = window.prompt('Add a message (optional):', '') || '';
      try {
        await window.BazeHub.api(`/offers/${offer.id}/counter`, {
          method: 'POST',
          body: JSON.stringify({ offered_price: offeredValue, message }),
        });
        window.BazeHub.showToast('Counter-offer sent.');
        await loadAll();
      } catch (error) {
        window.BazeHub.showToast(error.message, true);
      }
    });

    actions.appendChild(acceptBtn);
    actions.appendChild(rejectBtn);
    actions.appendChild(counterBtn);
  }

  if (offer.status === 'accepted' && offer.accepted_by === offer.seller_id && isBuyer) {
    const confirmBtn = document.createElement('button');
    confirmBtn.className = 'btn';
    confirmBtn.type = 'button';
    confirmBtn.textContent = 'Confirm Purchase';
    confirmBtn.addEventListener('click', async () => {
      try {
        await window.BazeHub.api('/transactions', {
          method: 'POST',
          body: JSON.stringify({ offer_id: offer.id }),
        });
        window.BazeHub.showToast('Purchase confirmed.');
        await loadAll();
      } catch (error) {
        window.BazeHub.showToast(error.message, true);
      }
    });

    const declineBtn = document.createElement('button');
    declineBtn.className = 'btn ghost';
    declineBtn.type = 'button';
    declineBtn.textContent = 'Decline';
    declineBtn.addEventListener('click', async () => {
      try {
        await window.BazeHub.api(`/offers/${offer.id}/status`, {
          method: 'PATCH',
          body: JSON.stringify({ status: 'canceled' }),
        });
        window.BazeHub.showToast('Offer declined.');
        await loadAll();
      } catch (error) {
        window.BazeHub.showToast(error.message, true);
      }
    });

    actions.appendChild(confirmBtn);
    actions.appendChild(declineBtn);
  }

  if (offer.status === 'pending' && isCreator) {
    const cancelBtn = document.createElement('button');
    cancelBtn.className = 'btn ghost';
    cancelBtn.type = 'button';
    cancelBtn.textContent = 'Cancel';
    cancelBtn.addEventListener('click', async () => {
      try {
        await window.BazeHub.api(`/offers/${offer.id}/status`, {
          method: 'PATCH',
          body: JSON.stringify({ status: 'canceled' }),
        });
        window.BazeHub.showToast('Offer canceled.');
        await loadAll();
      } catch (error) {
        window.BazeHub.showToast(error.message, true);
      }
    });

    actions.appendChild(cancelBtn);
  }

  return row;
}

function transactionRow(transaction) {
  const row = document.createElement('article');
  row.className = 'compact-item offer-row';
  row.innerHTML = `
    <div class="offer-top">
      <strong>${transaction.listing_title}</strong>
      ${statusPill(transaction.status)}
    </div>
    <p class="offer-price">Final price: ${window.BazeHub.formatMoney(transaction.final_price)}</p>
    <small>Buyer: ${transaction.buyer_name} • Seller: ${transaction.seller_name}</small>
    <small>Listing: ${transaction.category} • ${transaction.location}</small>
    <div class="row-actions">
      <a class="btn ghost" href="/listing/${transaction.listing_id}">View Listing</a>
    </div>
  `;
  return row;
}

async function loadOffers() {
  const result = await window.BazeHub.api('/offers');
  const incoming = result.offers.filter((offer) => offer.role === 'seller');
  const outgoing = result.offers.filter((offer) => offer.role === 'buyer');

  incomingOffersEl.innerHTML = '';
  outgoingOffersEl.innerHTML = '';

  if (!incoming.length) {
    incomingOffersEl.innerHTML = '<p class="muted-text">No offers on your listings yet.</p>';
  } else {
    incoming.forEach((offer) => incomingOffersEl.appendChild(offerRow(offer, 'seller')));
  }

  if (!outgoing.length) {
    outgoingOffersEl.innerHTML = '<p class="muted-text">You have not sent any offers yet.</p>';
  } else {
    outgoing.forEach((offer) => outgoingOffersEl.appendChild(offerRow(offer, 'buyer')));
  }
}

async function loadTransactions() {
  const result = await window.BazeHub.api('/transactions');
  transactionListEl.innerHTML = '';

  if (!result.transactions.length) {
    transactionListEl.innerHTML = '<p class="muted-text">No completed transactions yet.</p>';
    return;
  }

  result.transactions.forEach((transaction) => transactionListEl.appendChild(transactionRow(transaction)));
}

async function loadAll() {
  await Promise.all([loadOffers(), loadTransactions()]);
}

window.BazeHub.onReady(async () => {
  if (!window.BazeHub.state.user) {
    incomingOffersEl.innerHTML = '<p class="muted-text">Please login to view offers.</p>';
    outgoingOffersEl.innerHTML = '<p class="muted-text">Please login to view offers.</p>';
    transactionListEl.innerHTML = '<p class="muted-text">Please login to view transactions.</p>';
    return;
  }

  try {
    await loadAll();
  } catch (error) {
    window.BazeHub.showToast(error.message, true);
  }
});
