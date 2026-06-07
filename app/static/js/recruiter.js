(() => {
  const search = document.getElementById('candidate-search');
  const list = document.getElementById('candidate-list');
  if (search && list) {
    search.addEventListener('input', () => {
      const q = search.value.toLowerCase();
      list.querySelectorAll('[data-candidate]').forEach((row) => {
        const text = row.getAttribute('data-candidate') || '';
        row.style.display = text.includes(q) ? '' : 'none';
      });
    });
  }

  const uploadForm = document.getElementById('upload-form');
  const uploadInput = document.getElementById('resume-files');
  const uploadBtn = document.getElementById('upload-btn');
  const uploadStatus = document.getElementById('upload-status');

  uploadBtn?.addEventListener('click', () => uploadInput?.click());
  uploadInput?.addEventListener('change', () => {
    if (!uploadInput.files?.length) return;
    if (uploadStatus) {
      uploadStatus.textContent = `Uploading ${uploadInput.files.length} file(s)...`;
      uploadStatus.style.color = 'var(--primary)';
    }
    uploadForm?.submit();
  });
})();
