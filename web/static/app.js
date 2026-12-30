(() => {
  const LANGUAGE_LABELS = {
    en: "English",
    it: "Italiano",
  };

  let currentLang = "en";
  let strings = {};
  let hasServerApiKey = false;
  let selectedFile = null;
  let activeEventSource = null;
  let activePollTimer = null;
  let seenEventCount = 0;

  const langSelect = document.getElementById("lang-select");
  const form = document.getElementById("story-form");
  const demoCheckbox = document.getElementById("demo-mode");
  const dropzone = document.getElementById("dropzone");
  const photoInput = document.getElementById("photo-input");
  const dropzoneEmpty = document.getElementById("dropzone-empty");
  const dropzonePreview = document.getElementById("dropzone-preview");
  const photoPreview = document.getElementById("photo-preview");
  const photoName = document.getElementById("photo-name");
  const clearPhotoBtn = document.getElementById("clear-photo");
  const uploadHint = document.getElementById("upload-hint");
  const apiKeyGroup = document.getElementById("api-key-group");
  const apiKeyInput = document.getElementById("api-key");
  const apiKeyStatus = document.getElementById("api-key-status");
  const formError = document.getElementById("form-error");
  const generateBtn = document.getElementById("generate-btn");
  const generateBtnLabel = document.getElementById("generate-btn-label");
  const agentLog = document.getElementById("agent-log");
  const statusBadge = document.getElementById("job-status-badge");
  const previewSection = document.getElementById("preview-section");
  const previewFrame = document.getElementById("book-preview-frame");
  const downloadPdfBtn = document.getElementById("download-pdf-btn");
  const downloadHtmlBtn = document.getElementById("download-html-btn");
  const printBtn = document.getElementById("print-btn");

  function tr(key) {
    return strings[key] || key;
  }

  function applyTranslations() {
    document.documentElement.lang = currentLang;
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (key && strings[key]) {
        el.textContent = strings[key];
      }
    });
    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      const key = el.getAttribute("data-i18n-placeholder");
      if (key && strings[key]) {
        el.setAttribute("placeholder", strings[key]);
      }
    });
    updateModeHints();
  }

  function updateModeHints() {
    const isDemo = demoCheckbox.checked;
    apiKeyGroup.classList.toggle("muted", isDemo);
    apiKeyInput.disabled = isDemo;
    uploadHint.textContent = isDemo ? tr("web_upload_optional_demo") : tr("web_upload_formats");
    apiKeyStatus.textContent = hasServerApiKey
      ? tr("web_api_key_server_ok")
      : tr("web_api_key_server_missing");
  }

  async function loadLanguage(lang) {
    const response = await fetch(`/api/i18n/${encodeURIComponent(lang)}`);
    if (!response.ok) return;
    const data = await response.json();
    currentLang = data.language;
    strings = data.strings || {};
    localStorage.setItem("storierebus_lang", currentLang);
    langSelect.value = currentLang;
    applyTranslations();
  }

  async function init() {
    const storedLang = localStorage.getItem("storierebus_lang");
    const urlLang = new URLSearchParams(window.location.search).get("lang");
    const requestedLang = urlLang || storedLang || "";

    const configUrl = requestedLang
      ? `/api/config?lang=${encodeURIComponent(requestedLang)}`
      : "/api/config";
    const configRes = await fetch(configUrl);
    const config = await configRes.json();

    hasServerApiKey = Boolean(config.has_server_api_key);
    langSelect.innerHTML = "";
    (config.available_languages || ["en", "it"]).forEach((code) => {
      const option = document.createElement("option");
      option.value = code;
      option.textContent = LANGUAGE_LABELS[code] || code.toUpperCase();
      langSelect.appendChild(option);
    });

    if (!hasServerApiKey) {
      demoCheckbox.checked = true;
    }

    await loadLanguage(config.detected_language || "en");
  }

  function setError(message) {
    if (!message) {
      formError.classList.add("hidden");
      formError.textContent = "";
      return;
    }
    formError.textContent = message;
    formError.classList.remove("hidden");
  }

  function setStatus(kind, text) {
    statusBadge.className = "status-badge";
    if (!kind) {
      statusBadge.classList.add("hidden");
      return;
    }
    statusBadge.classList.add(`status-${kind}`);
    statusBadge.textContent = text;
  }

  function setBusy(busy) {
    generateBtn.disabled = busy;
    generateBtnLabel.textContent = busy ? tr("web_btn_generating") : tr("web_btn_generate");
  }

  function setSelectedPhoto(file) {
    selectedFile = file;
    if (!file) {
      photoInput.value = "";
      photoPreview.removeAttribute("src");
      photoName.textContent = "";
      dropzonePreview.classList.add("hidden");
      dropzoneEmpty.classList.remove("hidden");
      return;
    }

    const reader = new FileReader();
    reader.onload = (evt) => {
      photoPreview.src = evt.target.result;
      photoName.textContent = file.name;
      dropzoneEmpty.classList.add("hidden");
      dropzonePreview.classList.remove("hidden");
    };
    reader.readAsDataURL(file);
  }

  function appendAgentEvent(event) {
    const item = document.createElement("div");
    item.className = `log-item agent-${event.color || "default"} log-${event.kind}`;

    if (event.kind === "start") {
      const heading = document.createElement("strong");
      heading.textContent = `${event.icon || ""} ${event.title || event.agent}`;
      const body = document.createElement("div");
      body.textContent = event.message || "";
      item.appendChild(heading);
      item.appendChild(body);
    } else if (event.kind === "result") {
      const details = document.createElement("details");
      details.open = true;
      const summary = document.createElement("summary");
      summary.textContent = `${event.icon || ""} ${event.title || event.agent}`;
      const pre = document.createElement("pre");
      pre.textContent = event.content || "";
      details.appendChild(summary);
      details.appendChild(pre);
      item.appendChild(details);
    } else {
      item.textContent = `${event.icon || ""} ${event.message || ""}`;
    }

    agentLog.appendChild(item);
    agentLog.scrollTop = agentLog.scrollHeight;
  }

  function closeStream() {
    if (activeEventSource) {
      activeEventSource.close();
      activeEventSource = null;
    }
    if (activePollTimer) {
      clearTimeout(activePollTimer);
      activePollTimer = null;
    }
  }

  function handleCompleted(payload) {
    closeStream();
    setBusy(false);
    setStatus("completed", tr("web_status_completed"));
    previewFrame.src = payload.preview_url;
    downloadPdfBtn.href = payload.pdf_url;
    downloadHtmlBtn.href = payload.html_url;
    previewSection.classList.remove("hidden");
    previewSection.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function handleJobError(message) {
    closeStream();
    setBusy(false);
    setStatus("error", tr("web_status_error"));
    setError(message || tr("web_status_error"));
  }

  function processEventPayload(payload) {
    seenEventCount += 1;
    if (payload.type === "agent") {
      appendAgentEvent(payload);
    } else if (payload.type === "completed") {
      handleCompleted(payload);
    } else if (payload.type === "error") {
      handleJobError(payload.message);
    }
  }

  async function pollJobUntilDone(jobId, failures = 0) {
    try {
      const res = await fetch(`/api/jobs/${encodeURIComponent(jobId)}?after=${seenEventCount}`);
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      const statusData = await res.json();
      if (Array.isArray(statusData.events)) {
        statusData.events.forEach(processEventPayload);
      }
      if (statusData.status === "completed") {
        if (generateBtn.disabled) {
          handleCompleted(statusData);
        }
        return;
      }
      if (statusData.status === "failed") {
        if (generateBtn.disabled) {
          handleJobError(statusData.error);
        }
        return;
      }
      activePollTimer = setTimeout(() => pollJobUntilDone(jobId, 0), 2000);
    } catch (_err) {
      if (failures >= 4) {
        handleJobError(tr("web_err_connection"));
        return;
      }
      activePollTimer = setTimeout(() => pollJobUntilDone(jobId, failures + 1), 2500);
    }
  }

  langSelect.addEventListener("change", () => {
    loadLanguage(langSelect.value);
  });

  demoCheckbox.addEventListener("change", updateModeHints);

  dropzone.addEventListener("click", (evt) => {
    if (evt.target === clearPhotoBtn) return;
    photoInput.click();
  });

  dropzone.addEventListener("keydown", (evt) => {
    if (evt.key === "Enter" || evt.key === " ") {
      evt.preventDefault();
      photoInput.click();
    }
  });

  photoInput.addEventListener("change", () => {
    if (photoInput.files && photoInput.files[0]) {
      setSelectedPhoto(photoInput.files[0]);
      setError("");
    }
  });

  clearPhotoBtn.addEventListener("click", (evt) => {
    evt.stopPropagation();
    setSelectedPhoto(null);
  });

  dropzone.addEventListener("dragover", (evt) => {
    evt.preventDefault();
    dropzone.classList.add("dragover");
  });

  dropzone.addEventListener("dragleave", () => {
    dropzone.classList.remove("dragover");
  });

  dropzone.addEventListener("drop", (evt) => {
    evt.preventDefault();
    dropzone.classList.remove("dragover");
    if (evt.dataTransfer && evt.dataTransfer.files && evt.dataTransfer.files[0]) {
      setSelectedPhoto(evt.dataTransfer.files[0]);
      setError("");
    }
  });

  printBtn.addEventListener("click", () => {
    if (previewFrame.contentWindow) {
      previewFrame.contentWindow.focus();
      previewFrame.contentWindow.print();
    }
  });

  form.addEventListener("submit", async (evt) => {
    evt.preventDefault();
    setError("");
    closeStream();

    const isDemo = demoCheckbox.checked;
    if (!isDemo && !selectedFile) {
      setError(tr("web_err_photo_required"));
      return;
    }

    const formData = new FormData();
    formData.append("demo_mode", isDemo ? "true" : "false");
    formData.append("image_mode", document.getElementById("image-mode").value);
    formData.append("book_language", document.getElementById("book-language").value);
    formData.append("ui_language", currentLang);
    if (selectedFile) {
      formData.append("photo", selectedFile);
    }
    if (!isDemo && apiKeyInput.value.trim()) {
      formData.append("api_key", apiKeyInput.value.trim());
    }

    setBusy(true);
    setStatus("running", tr("web_status_running"));
    agentLog.innerHTML = "";
    previewSection.classList.add("hidden");

    try {
      const response = await fetch("/api/jobs", {
        method: "POST",
        body: formData,
      });
      const data = await response.json();
      if (!response.ok) {
        setBusy(false);
        setStatus("error", tr("web_status_error"));
        setError(data.detail || tr("web_status_error"));
        return;
      }

      seenEventCount = 0;
      const jobId = data.job_id;
      activeEventSource = new EventSource(data.events_url);
      activeEventSource.onmessage = (msg) => {
        const payload = JSON.parse(msg.data);
        processEventPayload(payload);
      };

      activeEventSource.onerror = () => {
        // Gracefully fall back to polling /api/jobs/{id} if SSE disconnects mid-run
        if (activeEventSource) {
          activeEventSource.close();
          activeEventSource = null;
        }
        if (generateBtn.disabled) {
          pollJobUntilDone(jobId, 0);
        }
      };
    } catch (err) {
      setBusy(false);
      setStatus("error", tr("web_status_error"));
      setError(err.message || tr("web_err_connection"));
    }
  });

  init();
})();
