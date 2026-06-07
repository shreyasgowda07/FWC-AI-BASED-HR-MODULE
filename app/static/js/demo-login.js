(() => {
  const DEMO_PASSWORDS = {
    recruiter: 'recruiter123',
    candidate: 'candidate123',
    admin: 'admin123',
  };

  document.querySelectorAll('.demo-fill').forEach((btn) => {
    btn.addEventListener('click', () => {
      const email = btn.dataset.email;
      const role = btn.dataset.role;
      const form = document.getElementById('login-form');
      if (!form || !email || !role) return;

      form.querySelector('[name="email"]').value = email;
      form.querySelector('[name="password"]').value = DEMO_PASSWORDS[role] || '';
      form.querySelectorAll('[name="role"]').forEach((input) => {
        const label = input.closest('.role-card');
        if (input.value === role) {
          input.checked = true;
          label?.classList.add('active');
        } else {
          label?.classList.remove('active');
        }
      });
      form.submit();
    });
  });
})();
