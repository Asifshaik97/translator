/**
 * hide.js
 * Handles the "Hide Secret Message" workspace: image source selection
 * (manual upload vs. procedurally auto-generated), drag & drop upload,
 * image preview + capacity estimate, password strength meter, and
 * submission to POST /api/hide, which returns a stego PNG as a binary
 * response.
 *
 * Regardless of which image source is used, the final embedding step
 * always sends a single image file to POST /api/hide -- auto-generated
 * images are simply fetched from POST /api/generate-image first and
 * treated exactly like an uploaded file from that point on.
 */
(function () {
  'use strict';

  /* ---------------------------------------------------------------------
   * Element references
   * ------------------------------------------------------------------- */
  const imageSourceToggle = document.getElementById('imageSourceToggle');
  const uploadSourcePanel = document.getElementById('uploadSourcePanel');
  const generateSourcePanel = document.getElementById('generateSourcePanel');

  const dropzone = document.getElementById('dropzone');
  const imageInput = document.getElementById('imageInput');

  const resolutionChips = document.querySelectorAll('.resolution-chip');
  const generatePlaceholder = document.getElementById('generatePlaceholder');
  const generateBtn = document.getElementById('generateBtn');
  const generateBtnLabel = document.getElementById('generateBtnLabel');

  const previewWrap = document.getElementById('previewWrap');
  const previewImg = document.getElementById('previewImg');
  const previewDims = document.getElementById('previewDims');
  const previewCapacity = document.getElementById('previewCapacity');
  const removeImageBtn = document.getElementById('removeImageBtn');

  const messageInput = document.getElementById('messageInput');
  const messageLength = document.getElementById('messageLength');
  const passwordInput = document.getElementById('passwordInput');
  const togglePassword = document.getElementById('togglePassword');
  const strengthMeter = document.querySelector('.strength-meter');
  const strengthLabel = document.getElementById('strengthLabel');

  const hideForm = document.getElementById('hideForm');
  const hideSubmitBtn = document.getElementById('hideSubmitBtn');
  const hideBtnLabel = document.getElementById('hideBtnLabel');
  const progressTrack = document.getElementById('progressTrack');
  const progressFill = document.getElementById('progressFill');
  const hideErrorHost = document.getElementById('hideError');
  const resultPanel = document.getElementById('resultPanel');
  const resultImg = document.getElementById('resultImg');
  const downloadBtn = document.getElementById('downloadBtn');
  const shareBtn = document.getElementById('shareBtn');

  let imageSource = 'upload';         // 'upload' | 'generate'
  let selectedResolution = 'square';  // 'square' | 'widescreen'
  let selectedFile = null;            // File object used for the final /api/hide call
  let resultBlob = null;
  let hasGeneratedOnce = false;

  /* ---------------------------------------------------------------------
   * Image source toggle (Upload My Image / Auto Generate Image)
   * ------------------------------------------------------------------- */
  imageSourceToggle.addEventListener('click', (e) => {
    const option = e.target.closest('.segmented-option');
    if (!option) return;

    imageSourceToggle.querySelectorAll('.segmented-option').forEach((el) => el.classList.remove('active'));
    option.classList.add('active');
    option.querySelector('input').checked = true;

    imageSource = option.dataset.source;
    clearSelectedImage();

    if (imageSource === 'upload') {
      uploadSourcePanel.style.display = '';
      generateSourcePanel.classList.remove('visible');
    } else {
      uploadSourcePanel.style.display = 'none';
      generateSourcePanel.classList.add('visible');
    }
  });

  function clearSelectedImage() {
    selectedFile = null;
    imageInput.value = '';
    previewWrap.classList.remove('visible');
  }

  /* ---------------------------------------------------------------------
   * Manual upload: drag & drop / file selection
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
    if (file) handleUploadedFile(file);
  });
  imageInput.addEventListener('change', (e) => {
    const file = e.target.files[0];
    if (file) handleUploadedFile(file);
  });

  removeImageBtn.addEventListener('click', () => {
    clearSelectedImage();
    if (imageSource === 'generate') {
      generatePlaceholder.innerHTML = `
        <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" style="margin:0 auto 10px;display:block;"><path d="M12 3v3m0 12v3m9-9h-3M6 12H3m14.24-6.24-2.12 2.12M8.88 15.12l-2.12 2.12m0-10.48 2.12 2.12m6.24 6.24 2.12 2.12"/><circle cx="12" cy="12" r="3"/></svg>
        <p>No image generated yet</p>`;
      generatePlaceholder.style.display = '';
      hasGeneratedOnce = false;
      generateBtnLabel.textContent = 'Generate Preview';
    }
  });

  function handleUploadedFile(file) {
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
    showPreview(file);
  }

  function showPreview(file) {
    const url = URL.createObjectURL(file);
    previewImg.src = url;
    previewImg.onload = () => {
      const w = previewImg.naturalWidth;
      const h = previewImg.naturalHeight;
      previewDims.textContent = `${w} × ${h}px`;
      const capacityBytes = Math.floor((w * h * 3) / 8);
      previewCapacity.textContent = `~${formatBytes(capacityBytes)} capacity`;
    };
    previewWrap.classList.add('visible');
  }

  function formatBytes(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  /* ---------------------------------------------------------------------
   * Auto-generate: resolution chips + Generate/Regenerate
   * ------------------------------------------------------------------- */
  resolutionChips.forEach((chip) => {
    chip.addEventListener('click', () => {
      resolutionChips.forEach((c) => c.classList.remove('active'));
      chip.classList.add('active');
      selectedResolution = chip.dataset.resolution;
    });
  });

  generateBtn.addEventListener('click', async () => {
    generateBtn.disabled = true;
    generateBtnLabel.innerHTML = '<span class="spinner"></span> Generating...';
    generatePlaceholder.innerHTML = `
      <div class="spinner-lg"></div>
      <p>Rendering a unique procedural cover image...</p>`;
    generatePlaceholder.style.display = '';
    previewWrap.classList.remove('visible');

    try {
      const response = await fetch('/api/generate-image', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ resolution: selectedResolution, style: 'random' })
      });

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.error || 'Failed to generate an image.');
      }

      const blob = await response.blob();
      selectedFile = new File([blob], 'generated_cover.png', { type: 'image/png' });

      generatePlaceholder.style.display = 'none';
      showPreview(selectedFile);

      hasGeneratedOnce = true;
      generateBtnLabel.textContent = 'Regenerate';
      window.showToast('New cover image generated.', 'success', 2500);
    } catch (err) {
      generatePlaceholder.innerHTML = `<p>${err.message}</p>`;
      window.showToast(err.message, 'error');
    } finally {
      generateBtn.disabled = false;
      if (!hasGeneratedOnce) generateBtnLabel.textContent = 'Generate Preview';
    }
  });

  /* ---------------------------------------------------------------------
   * Message length counter
   * ------------------------------------------------------------------- */
  messageInput.addEventListener('input', () => {
    messageLength.textContent = messageInput.value.length.toLocaleString();
  });

  /* ---------------------------------------------------------------------
   * Password show/hide + strength meter
   * ------------------------------------------------------------------- */
  togglePassword.addEventListener('click', () => {
    passwordInput.type = passwordInput.type === 'password' ? 'text' : 'password';
  });

  passwordInput.addEventListener('input', () => {
    const value = passwordInput.value;
    const bars = strengthMeter.querySelectorAll('span');
    const score = scorePassword(value);
    const colors = ['var(--channel-r)', 'var(--channel-r)', '#e8a33d', 'var(--channel-g)'];
    const labels = ['Enter a password', 'Weak', 'Fair', 'Strong'];

    bars.forEach((bar, idx) => {
      bar.style.background = idx < score ? colors[Math.min(score - 1, 3)] : 'var(--panel-border)';
    });
    strengthLabel.textContent = value.length === 0 ? labels[0] : labels[Math.min(score, 3)];
  });

  function scorePassword(pw) {
    if (!pw) return 0;
    let score = 0;
    if (pw.length >= 4) score++;
    if (pw.length >= 8) score++;
    if (/[A-Z]/.test(pw) && /[0-9]/.test(pw)) score++;
    if (/[^A-Za-z0-9]/.test(pw) && pw.length >= 10) score++;
    return Math.min(score, 4);
  }

  /* ---------------------------------------------------------------------
   * Submit -> POST /api/hide
   * ------------------------------------------------------------------- */
  hideForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    hideErrorHost.innerHTML = '';

    if (!selectedFile) {
      const msg = imageSource === 'generate'
        ? 'Please generate a cover image first.'
        : 'Please choose an image first.';
      window.showToast(msg, 'error');
      return;
    }
    if (!messageInput.value.trim()) {
      window.showToast('Please enter a secret message.', 'error');
      return;
    }
    if (passwordInput.value.length < 4) {
      window.showToast('Password must be at least 4 characters.', 'error');
      return;
    }

    const formData = new FormData();
    formData.append('image', selectedFile);
    formData.append('message', messageInput.value);
    formData.append('password', passwordInput.value);

    setLoading(true);
    resultPanel.classList.remove('visible');

    try {
      const response = await fetch('/api/hide', { method: 'POST', body: formData });

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.error || 'Something went wrong while hiding your message.');
      }

      resultBlob = await response.blob();
      const url = URL.createObjectURL(resultBlob);
      resultImg.src = url;
      downloadBtn.href = url;

      resultPanel.classList.add('visible');
      window.showToast('Message hidden successfully!', 'success');
      resultPanel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    } catch (err) {
      showInlineError(err.message);
      window.showToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  });

  function setLoading(isLoading) {
    hideSubmitBtn.disabled = isLoading;
    progressTrack.classList.toggle('active', isLoading);
    if (isLoading) {
      progressFill.style.width = '90%';
      hideBtnLabel.innerHTML = '<span class="spinner"></span> Encrypting &amp; Embedding...';
    } else {
      progressFill.style.width = '0%';
      hideBtnLabel.textContent = 'Encrypt & Hide Message';
    }
  }

  function showInlineError(message) {
    hideErrorHost.innerHTML = `
      <div class="alert alert-danger">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="flex-shrink:0;margin-top:2px;"><circle cx="12" cy="12" r="10"/><path d="M15 9l-6 6M9 9l6 6"/></svg>
        <span>${message}</span>
      </div>`;
  }

  /* ---------------------------------------------------------------------
   * Share (Web Share API where available, falls back to a toast hint)
   * ------------------------------------------------------------------- */
  shareBtn.addEventListener('click', async () => {
    if (!resultBlob) return;
    const file = new File([resultBlob], 'stego_image.png', { type: 'image/png' });

    if (navigator.canShare && navigator.canShare({ files: [file] })) {
      try {
        await navigator.share({ files: [file], title: 'Stego Image' });
      } catch (err) {
        // user cancelled share sheet -- no action needed
      }
    } else {
      window.showToast('Sharing isn\u2019t supported on this browser — use Download instead.', 'info');
    }
  });
})();
