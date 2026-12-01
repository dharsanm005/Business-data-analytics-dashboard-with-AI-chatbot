(function () {
  const dropzone = document.getElementById('dropzone');
  if (!dropzone) return;

  const input = document.getElementById('fileInput');
  const filenameTag = document.getElementById('dzFilename');
  const submitBtn = document.getElementById('uploadSubmitBtn');

  function showFile(file) {
    if (!file) return;
    filenameTag.style.display = 'inline-flex';
    filenameTag.querySelector('span').textContent = file.name;
    submitBtn.disabled = false;
  }

  dropzone.addEventListener('click', () => input.click());

  input.addEventListener('change', () => {
    if (input.files.length) showFile(input.files[0]);
  });

  ['dragenter', 'dragover'].forEach((evt) => {
    dropzone.addEventListener(evt, (e) => {
      e.preventDefault();
      dropzone.classList.add('drag-over');
    });
  });

  ['dragleave', 'drop'].forEach((evt) => {
    dropzone.addEventListener(evt, (e) => {
      e.preventDefault();
      dropzone.classList.remove('drag-over');
    });
  });

  dropzone.addEventListener('drop', (e) => {
    const file = e.dataTransfer.files[0];
    if (file) {
      input.files = e.dataTransfer.files;
      showFile(file);
    }
  });
})();
