const registerForm = document.getElementById('registerForm');
const loginForm = document.getElementById('loginForm');
const logoutBtn = document.getElementById('logoutBtn');
const mePanel = document.getElementById('mePanel');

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
    ${user.department || 'No department'} • ${user.level || 'No level'}
  `;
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
});
