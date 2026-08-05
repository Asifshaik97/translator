/**
 * extract.js
 * Handles the "Extract Secret Message" workspace: drag & drop upload,
 * image preview, submission to POST /api/extract (JSON response), and
 * copy/download actions for the revealed message.
 */
(function () {
  'use strict';

  const dropzone = document.getElementById('dropzone');
  const imageInput = document.getElementById('imageInput');
  const previewWrap = document.getElementById('previewWrap');
  const previewImg = document.getElementById('previewImg');
  const previewDims = document.getElementById('previewDims');
  const previewName = document.getElementById('previewName');
  const removeImageBtn = document.getElementById('removeImageBtn');

  const passwordInput = document.getElementById('passwordInput');
  const togglePassword = document.getElementById('togglePassword');

  const extractForm = document.getElementById('extractForm');
  const extractSubmitBtn = document.getElementById('extractSubmitBtn');
  const extractBtnLabel = document.getElementById('extractBtnLabel');
  const progressTrack = document.getElementById('progressTrack');
  const progressFill = document.getElementById('progressFill');
  const extractErrorHost = document.getElementById('extractError');
  const resultPanel = document.getElementById('resultPanel');
  const messageOutput = document.getElementById('messageOutput');
  const copyBtn = document.getElementById('copyBtn');
  const downloadTxtBtn = document.getElementById('downloadTxtBtn');

  let selectedFile = null;
  let extractedMessage = '';

  /* ---------------------------------------------------------------------
   * Drag & drop / file selection
   * ------------------------------------------------------------------- */
  dropzone.addEventListener('click', () => imageInput.click());

  ['dragenter', 'dragover'].forEach((evt) =>
    dropzone.addEventListener(evt, (e) => {
      e.preventDefault();
      dropzone.classList.add('drag-over');
    })
  );
  ['dragleave', 'drop'].forEach((evt) =>
    dropzone.addEventListener(evt, (e) => {
      e.preventDefault();
      dropzone.classList.remove('drag-over');
    })
  );
  dropzone.addEventListener('drop', (e) => {
    const file = e.dataTransfer.files[0];
    if (file) handleFile(file);
  });
  imageInput.addEventListener('change', (e) => {
    const file = e.target.files[0];
    if (file) handleFile(file);
  });

  removeImageBtn.addEventListener('click', () => {
    selectedFile = null;
    imageInput.value = '';
    previewWrap.classList.remove('visible');
  });

  function handleFile(file) {
    const validExt = /\.(png|bmp)$/i.test(file.name);
    if (!validExt) {
      window.showToast('Only PNG and BMP images are supported.', 'error');
      return;
    }
    if (file.size > 16 * 1024 * 1024) {
      window.showToast('Image exceeds the 16 MB size limit.', 'error');
      return;
    }
    selectedFile = file;

    const url = URL.createObjectURL(file);
    previewImg.src = url;
    previewImg.onload = () => {
      previewDims.textContent = `${previewImg.naturalWidth} × ${previewImg.naturalHeight}px`;
    };
    previewName.textContent = file.name;
    previewWrap.classList.add('visible');
  }

  /* ---------------------------------------------------------------------
   * Password show/hide
   * ------------------------------------------------------------------- */
  togglePassword.addEventListener('click', () => {
    passwordInput.type = passwordInput.type === 'password' ? 'text' : 'password';
  });

  /* ---------------------------------------------------------------------
   * Submit -> POST /api/extract
   * ------------------------------------------------------------------- */
  extractForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    extractErrorHost.innerHTML = '';

    if (!selectedFile) {
      window.showToast('Please choose a stego image first.', 'error');
      return;
    }
    if (!passwordInput.value) {
      window.showToast('Please enter the password.', 'error');
      return;
    }

    const formData = new FormData();
    formData.append('image', selectedFile);
    formData.append('password', passwordInput.value);

    setLoading(true);
    resultPanel.classList.remove('visible');

    try {
      const response = await fetch('/api/extract', { method: 'POST', body: formData });
      const data = await response.json();

      if (!response.ok || !data.success) {
        throw new Error(data.error || 'Something went wrong while extracting the message.');
      }

      extractedMessage = data.message;
      messageOutput.textContent = extractedMessage;
      resultPanel.classList.add('visible');
      window.showToast('Message extracted successfully!', 'success');
      resultPanel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    } catch (err) {
      const isWrongPassword = /incorrect password/i.test(err.message);
      showInlineError(isWrongPassword ? 'Incorrect Password' : err.message);
      window.showToast(isWrongPassword ? 'Incorrect Password' : err.message, 'error');
    } finally {
      setLoading(false);
    }
  });

  function setLoading(isLoading) {
    extractSubmitBtn.disabled = isLoading;
    progressTrack.classList.toggle('active', isLoading);
    if (isLoading) {
      progressFill.style.width = '90%';
      extractBtnLabel.innerHTML = '<span class="spinner"></span> Extracting &amp; Decrypting...';
    } else {
      progressFill.style.width = '0%';
      extractBtnLabel.textContent = 'Extract & Decrypt Message';
    }
  }

  function showInlineError(message) {
    extractErrorHost.innerHTML = `
      <div class="alert alert-danger">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="flex-shrink:0;margin-top:2px;"><circle cx="12" cy="12" r="10"/><path d="M15 9l-6 6M9 9l6 6"/></svg>
        <span>${message}</span>
      </div>`;
  }

  /* ---------------------------------------------------------------------
   * Copy / download the revealed message
   * ------------------------------------------------------------------- */
  copyBtn.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(extractedMessage);
      window.showToast('Message copied to clipboard.', 'success', 2200);
    } catch (err) {
      window.showToast('Could not copy automatically — please select and copy manually.', 'error');
    }
  });

  downloadTxtBtn.addEventListener('click', () => {
    const blob = new Blob([extractedMessage], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'extracted_message.txt';
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  });
})();
