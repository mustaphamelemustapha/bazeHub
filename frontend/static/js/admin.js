const adminGateEl = document.getElementById('adminGate');
const adminContentEl = document.getElementById('adminContent');
const metricsGridEl = document.getElementById('metricsGrid');
const reportsListEl = document.getElementById('reportsList');
const adminListingsEl = document.getElementById('adminListings');
const adminListingSearchEl = document.getElementById('adminListingSearch');
const clearAdminSearchEl = document.getElementById('clearAdminSearch');

function showGate(message, asError = false) {
  adminGateEl.innerHTML = `<p class="${asError ? 'danger-text' : 'muted-text'}">${message}</p>`;
}

function renderMetrics(metrics) {
  metricsGridEl.innerHTML = `
    <article class="metric-tile">
      <span>Total Users</span>
      <strong>${metrics.users}</strong>
    </article>
    <article class="metric-tile">
      <span>Total Listings</span>
      <strong>${metrics.listings}</strong>
    </article>
    <article class="metric-tile">
      <span>Total Chats</span>
      <strong>${metrics.chats}</strong>
    </article>
    <article class="metric-tile">
      <span>Open Reports</span>
      <strong>${metrics.open_reports}</strong>
    </article>
  `;
}

function reportRow(report) {
  const row = document.createElement('article');
  row.className = 'compact-item admin-row';
  row.innerHTML = `
    <div>
      <strong>Report #${report.id}</strong>
      <p>${report.reason}</p>
      <small>${report.target_type} #${report.target_id} • by ${report.reporter_name}</small>
    </div>
    <div class="admin-actions">
      <select>
        <option value="open" ${report.status === 'open' ? 'selected' : ''}>open</option>
        <option value="resolved" ${report.status === 'resolved' ? 'selected' : ''}>resolved</option>
      </select>
      <button type="button" class="btn">Save</button>
    </div>
  `;

  const select = row.querySelector('select');
  const button = row.querySelector('button');
  button.addEventListener('click', async () => {
    try {
      await window.BazeHub.api(`/admin/reports/${report.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ status: select.value }),
      });
      window.BazeHub.showToast(`Report #${report.id} updated.`);
      await loadReports();
      await loadMetrics();
    } catch (error) {
      window.BazeHub.showToast(error.message, true);
    }
  });

  return row;
}

function listingRow(listing) {
  const row = document.createElement('article');
  row.className = 'compact-item admin-row';
  row.innerHTML = `
    <div>
      <strong>${listing.title}</strong>
      <p>${window.BazeHub.formatMoney(listing.price)} • ${listing.category}</p>
      <small>Listing #${listing.id} • Seller: ${listing.seller_name}</small>
    </div>
    <div class="admin-actions">
      <select>
        <option value="active" ${listing.status === 'active' ? 'selected' : ''}>active</option>
        <option value="sold" ${listing.status === 'sold' ? 'selected' : ''}>sold</option>
        <option value="archived" ${listing.status === 'archived' ? 'selected' : ''}>archived</option>
      </select>
      <button type="button" class="btn">Update</button>
    </div>
  `;

  const select = row.querySelector('select');
  const button = row.querySelector('button');
  button.addEventListener('click', async () => {
    try {
      await window.BazeHub.api(`/admin/listings/${listing.id}/status`, {
        method: 'PATCH',
        body: JSON.stringify({ status: select.value }),
      });
      window.BazeHub.showToast(`Listing #${listing.id} status updated.`);
      await loadListings(getListingSearchValue());
      await loadMetrics();
    } catch (error) {
      window.BazeHub.showToast(error.message, true);
    }
  });

  return row;
}

async function loadMetrics() {
  const result = await window.BazeHub.api('/admin/metrics');
  renderMetrics(result.metrics);
}

async function loadReports() {
  const result = await window.BazeHub.api('/admin/reports');
  reportsListEl.innerHTML = '';

  if (!result.reports.length) {
    reportsListEl.innerHTML = '<p class="muted-text">No reports currently.</p>';
    return;
  }

  result.reports.forEach((report) => reportsListEl.appendChild(reportRow(report)));
}

function getListingSearchValue() {
  const form = new FormData(adminListingSearchEl);
  return String(form.get('search') || '').trim();
}

async function loadListings(search = '') {
  const query = search ? `?search=${encodeURIComponent(search)}` : '';
  const result = await window.BazeHub.api(`/listings${query}`);
  adminListingsEl.innerHTML = '';

  if (!result.listings.length) {
    adminListingsEl.innerHTML = '<p class="muted-text">No listings found.</p>';
    return;
  }

  result.listings.forEach((listing) => adminListingsEl.appendChild(listingRow(listing)));
}

window.BazeHub.onReady(async () => {
  const user = window.BazeHub.state.user;
  if (!user) {
    showGate('You must login as admin on the Account page first.', true);
    return;
  }

  if (!user.is_admin) {
    showGate('Access denied. Your account is not an admin account.', true);
    return;
  }

  showGate('Admin access confirmed. Loading dashboard...');
  adminContentEl.hidden = false;

  try {
    await Promise.all([loadMetrics(), loadReports(), loadListings()]);
    showGate('Admin tools ready.');
  } catch (error) {
    showGate(error.message, true);
  }

  adminListingSearchEl?.addEventListener('submit', async (event) => {
    event.preventDefault();
    try {
      await loadListings(getListingSearchValue());
    } catch (error) {
      window.BazeHub.showToast(error.message, true);
    }
  });

  clearAdminSearchEl?.addEventListener('click', async () => {
    adminListingSearchEl.reset();
    await loadListings();
  });
});
