const registerForm = document.getElementById('registerForm');
const loginForm = document.getElementById('loginForm');
const logoutBtn = document.getElementById('logoutBtn');
const mePanel = document.getElementById('mePanel');
const profileForm = document.getElementById('profileForm');

function renderMePanel() {
  const { user } = window.BazeHub.state;
  if (!mePanel) return;

  if (!user) {
    mePanel.textContent = 'Not signed in.';
    return;
  }

  mePanel.innerHTML = `
    <strong>${user.full_name}</strong><br />
    ${user.email}<br />
    ${user.department || 'No department'} • ${user.level || 'No level'}<br />
    Badge: ${user.trust_badge || 'New User'}<br />
    ${user.seller_bio ? `Bio: ${user.seller_bio}` : 'Bio: Not set'}
  `;

  if (profileForm) {
    profileForm.elements.avatar_url.value = user.avatar_url || '';
    profileForm.elements.seller_bio.value = user.seller_bio || '';
    profileForm.elements.department.value = user.department || '';
    profileForm.elements.level.value = user.level || '';
  }
}

window.BazeHub.onReady(() => {
  renderMePanel();

  registerForm?.addEventListener('submit', async (event) => {
    event.preventDefault();
    const form = new FormData(registerForm);
    const payload = Object.fromEntries(form.entries());

    try {
      const result = await window.BazeHub.api('/auth/register', {
        method: 'POST',
        body: JSON.stringify(payload),
      });

      window.BazeHub.setToken(result.token);
      await window.BazeHub.loadMe();
      renderMePanel();
      window.BazeHub.showToast('Account created and logged in.');
      registerForm.reset();
    } catch (error) {
      window.BazeHub.showToast(error.message, true);
    }
  });

  loginForm?.addEventListener('submit', async (event) => {
    event.preventDefault();
    const form = new FormData(loginForm);
    const payload = Object.fromEntries(form.entries());

    try {
      const result = await window.BazeHub.api('/auth/login', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      window.BazeHub.setToken(result.token);
      await window.BazeHub.loadMe();
      renderMePanel();
      window.BazeHub.showToast('Logged in successfully.');
      loginForm.reset();
    } catch (error) {
      window.BazeHub.showToast(error.message, true);
    }
  });

  logoutBtn?.addEventListener('click', () => {
    window.BazeHub.setToken('');
    window.BazeHub.state.user = null;
    window.BazeHub.loadMe();
    renderMePanel();
    window.BazeHub.showToast('Logged out.');
  });

  profileForm?.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (!window.BazeHub.state.user) {
      window.BazeHub.showToast('Login first before updating profile.', true);
      return;
    }

    const form = new FormData(profileForm);
    const payload = Object.fromEntries(form.entries());
    try {
      const result = await window.BazeHub.api('/profile', {
        method: 'PATCH',
        body: JSON.stringify(payload),
      });
      window.BazeHub.state.user = result.user;
      renderMePanel();
      window.BazeHub.showToast('Profile updated.');
    } catch (error) {
      window.BazeHub.showToast(error.message, true);
    }
  });
});
