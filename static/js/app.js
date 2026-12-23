document.addEventListener("DOMContentLoaded", () => {
  setupColourPicker();
  setupPhotoEditor();
});

function setupColourPicker() {
  const tabs = document.getElementById("palette-tabs");
  if (!tabs) return;
  const groups = Array.from(document.querySelectorAll(".palette-group"));
  const buttons = Array.from(tabs.querySelectorAll("button"));
  const summary = document.getElementById("selected-colours");

  function showGroup(name) {
    groups.forEach(group => { group.hidden = group.dataset.palette !== name; });
    buttons.forEach(button => {
      const active = button.dataset.target === name;
      button.classList.toggle("active", active);
      button.setAttribute("aria-pressed", String(active));
    });
  }

  function updateColours() {
    summary.replaceChildren();
    groups.forEach(group => {
      const picked = Array.from(group.querySelectorAll("input:checked")).filter(input => input.value);
      const groupName = group.querySelector("legend").textContent;
      group.querySelector(".colour-summary").textContent = picked.length
        ? "Selected: " + picked.map(input => input.value).join(", ")
        : "No colour selected";
      picked.forEach(input => {
        const chip = document.createElement("span");
        chip.className = "colour-pill";
        const dot = document.createElement("span");
        dot.className = "colour-dot";
        dot.style.backgroundColor = getComputedStyle(input.nextElementSibling).backgroundColor;
        chip.append(dot, document.createTextNode(groupName + ": " + input.value));
        summary.append(chip);
      });
    });
    summary.hidden = !summary.childElementCount;
  }

  tabs.hidden = false;
  buttons.forEach(button => button.addEventListener("click", () => showGroup(button.dataset.target)));
  groups.forEach(group => group.addEventListener("change", updateColours));
  showGroup("color_main_1");
  updateColours();
}

function setupPhotoEditor() {
  const editor = document.getElementById("photo-editor");
  if (!editor) return;

  const upload = document.getElementById("image-upload");
  const cameraFile = document.getElementById("camera-file");
  const cameraButton = document.getElementById("camera-button");
  const photo = document.getElementById("preview-image");
  const placeholder = document.getElementById("photo-placeholder");
  const removeButton = document.getElementById("remove-bg");
  const restoreButton = document.getElementById("restore-photo");
  const clearButton = document.getElementById("clear-photo");
  const status = document.getElementById("photo-status");
  const save = document.getElementById("save-item");
  const form = document.getElementById("item-form");
  const dialog = document.getElementById("camera-dialog");
  const video = document.getElementById("camera-video");
  const cameraMessage = document.getElementById("camera-message");
  const capture = document.getElementById("take-photo");
  const maxBytes = 5 * 1024 * 1024;
  const savedPhoto = editor.dataset.original || "";
  const leftButton = document.getElementById("rotate-left");
  const rightButton = document.getElementById("rotate-right");
  const tidyButton = document.getElementById("tidy-photo");
  let originalFile = null;
  let processedFile = null;
  let backgroundRemoved = false;
  let previewUrl = null;
  let processing = false;
  let stream = null;

  function message(text) { status.textContent = text; }

  function setUpload(file) {
    // The chosen preview is submitted as a normal multipart upload.
    if (file) {
      const transfer = new DataTransfer();
      transfer.items.add(file);
      upload.files = transfer.files;
    } else {
      upload.value = "";
    }
    cameraFile.value = "";
  }

  function showPreview(file) {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = file ? URL.createObjectURL(file) : null;
    const source = previewUrl || savedPhoto;
    if (source) photo.src = source;
    else photo.removeAttribute("src");
    photo.hidden = !source;
    placeholder.hidden = !!source;
  }

  function updateButtons() {
    const hasPhoto = !!(processedFile || originalFile || savedPhoto);
    removeButton.disabled = processing || !hasPhoto || backgroundRemoved;
    [leftButton, rightButton, tidyButton].forEach(button => {
      button.disabled = processing || !hasPhoto;
    });
    restoreButton.hidden = !processedFile;
    clearButton.hidden = !(originalFile || processedFile);
    restoreButton.disabled = processing;
    clearButton.disabled = processing;
    cameraButton.disabled = processing;
    upload.disabled = processing;
    save.disabled = processing;
  }

  function validate(file) {
    if (!file || !/\.(jpe?g|png|webp)$/i.test(file.name) ||
        (file.type && !["image/jpeg", "image/png", "image/webp"].includes(file.type))) {
      return "Choose a JPG, PNG or WebP photo.";
    }
    if (!file.size || file.size > maxBytes) return "Choose an image smaller than 5 MB.";
    return "";
  }

  function chooseFile(file) {
    if (!file) return;
    const error = validate(file);
    if (error) {
      setUpload(processedFile || originalFile);
      message(error);
      return;
    }
    originalFile = file;
    processedFile = null;
    backgroundRemoved = false;
    setUpload(file);
    showPreview(file);
    updateButtons();
    message("Photo selected. Turn it upright, remove the background or trim empty edges.");
  }

  upload.addEventListener("change", () => chooseFile(upload.files[0]));
  cameraFile.addEventListener("change", () => chooseFile(cameraFile.files[0]));

  restoreButton.addEventListener("click", () => {
    processedFile = null;
    backgroundRemoved = false;
    setUpload(originalFile);
    showPreview(originalFile);
    updateButtons();
    message("Original photo restored.");
  });

  clearButton.addEventListener("click", () => {
    originalFile = null;
    processedFile = null;
    backgroundRemoved = false;
    setUpload(null);
    showPreview(null);
    updateButtons();
    message(savedPhoto ? "Current saved photo restored." : "No new photo selected.");
  });

  async function adjustPhoto(action, rotation = 0) {
    if (processing || (!processedFile && !originalFile && !savedPhoto)) return;
    const body = new FormData();
    const input = processedFile || originalFile;
    if (input) body.append("image", input);
    else body.append("item_id", editor.dataset.itemId);
    body.append("rotation", rotation);
    processing = true;
    updateButtons();
    message(action === "background"
      ? "Removing the background on your Flask server. The first use may need to download the model. Please wait."
      : "Preparing your photo…");
    try {
      const response = await fetch(action === "background" ? editor.dataset.removeUrl : editor.dataset.adjustUrl, {
        method: "POST",
        headers: {"X-ClosetIQ-Photo": "preview"},
        body,
        credentials: "same-origin"
      });
      const type = response.headers.get("content-type") || "";
      if (!response.ok || !type.startsWith("image/")) {
        let error = "Could not adjust the photo. Your original photo is still available.";
        if (type.includes("application/json")) {
          error = (await response.json()).error || error;
        } else if (response.redirected) {
          error = "Your login expired. Log in again, then try the photo editor.";
        }
        throw new Error(error);
      }
      const blob = await response.blob();
      const extension = type.includes("png") ? "png" : type.includes("webp") ? "webp" : "jpg";
      const file = new File([blob], "clothing-adjusted." + extension, {type: blob.type});
      if (validate(file)) throw new Error("The adjusted photo is invalid or too large.");
      setUpload(file);
      processedFile = file;
      if (action === "background") backgroundRemoved = true;
      showPreview(file);
      message(action === "background" ? "Background removed and edges trimmed. Save to keep this cutout."
        : rotation ? "Photo rotated. Save changes to keep it upright."
        : "Transparent edges trimmed. Opaque backgrounds are kept; remove the background first if needed.");
    } catch (error) {
      message(error.message || "Photo adjustment failed. Your original photo is still available.");
    } finally {
      processing = false;
      updateButtons();
    }
  }

  removeButton.addEventListener("click", () => adjustPhoto("background"));
  leftButton.addEventListener("click", () => adjustPhoto("adjust", -90));
  rightButton.addEventListener("click", () => adjustPhoto("adjust", 90));
  tidyButton.addEventListener("click", () => adjustPhoto("adjust"));

  form.addEventListener("submit", event => {
    if (processing) {
      event.preventDefault();
      message("Wait for the photo adjustment to finish before saving.");
    }
  });

  function stopCamera() {
    if (stream) stream.getTracks().forEach(track => track.stop());
    stream = null;
    video.srcObject = null;
    capture.disabled = true;
  }

  function openNativeCamera() {
    if (dialog.open) dialog.close();
    cameraFile.click();
  }

  cameraButton.addEventListener("click", async () => {
    if (!navigator.mediaDevices?.getUserMedia || !dialog.showModal) {
      openNativeCamera();
      return;
    }
    dialog.showModal();
    capture.disabled = true;
    cameraMessage.textContent = "Allow camera access to take a photo.";
    try {
      const activeStream = await navigator.mediaDevices.getUserMedia({
        video: {facingMode: {ideal: "environment"}, width: {ideal: 1600}},
        audio: false
      });
      if (!dialog.open) {
        activeStream.getTracks().forEach(track => track.stop());
        return;
      }
      stream = activeStream;
      video.srcObject = stream;
      await video.play();
      if (!dialog.open) { stopCamera(); return; }
      capture.disabled = false;
      cameraMessage.textContent = "Position the garment in the frame, then take a photo.";
    } catch {
      stopCamera();
      cameraMessage.textContent = "Camera access is unavailable. Allow permission or use the device camera picker below.";
    }
  });

  capture.addEventListener("click", () => {
    if (!video.videoWidth || !video.videoHeight) return;
    const scale = Math.min(1, 1600 / Math.max(video.videoWidth, video.videoHeight));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(video.videoWidth * scale);
    canvas.height = Math.round(video.videoHeight * scale);
    canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
    capture.disabled = true;
    canvas.toBlob(blob => {
      if (!blob) {
        cameraMessage.textContent = "Could not capture the photo. Please try again.";
        capture.disabled = false;
        return;
      }
      if (!dialog.open) return;
      chooseFile(new File([blob], "clothing-camera.jpg", {type: "image/jpeg"}));
      dialog.close();
    }, "image/jpeg", 0.9);
  });

  document.getElementById("camera-cancel").addEventListener("click", () => dialog.close());
  document.getElementById("camera-fallback").addEventListener("click", openNativeCamera);
  dialog.addEventListener("close", stopCamera);
  window.addEventListener("pagehide", stopCamera);
  updateButtons();
}
