/* Manual outfit composition. No AI, external libraries or image uploads. */
document.addEventListener("DOMContentLoaded", () => {
  const root = document.getElementById("style-studio");
  if (!root) return;
  const data = JSON.parse(document.getElementById("studio-data").textContent);
  const items = new Map(data.items.map(item => [item.id, item]));
  const $ = id => document.getElementById(id);
  const board = $("studio-board");
  const layer = $("canvas-pieces");
  const form = $("outfit-form");
  const sizeInput = $("piece-size");
  const rotationInput = $("piece-rotation");
  let pieces = data.initial.pieces.filter(piece => items.has(piece.id));
  let background = data.initial.background;
  let selected = null;
  let drag = null;
  let saving = false;
  let dirty = false;
  const backgrounds = ["ivory", "blush", "sand", "lilac"];
  const clamp = (n, min, max) => Math.max(min, Math.min(max, n));
  const currentPiece = () => pieces.find(piece => piece.id === selected);
  const markChanged = () => { dirty = true; $("studio-status").textContent = ""; };
  $("outfit-name").value = data.initial.name;
  $("outfit-occasion").value = data.initial.occasion;

  function constrain(piece) {
    piece.x = clamp(piece.x, piece.width / 2, 100 - piece.width / 2);
    piece.y = clamp(piece.y, piece.width * .4, 100 - piece.width * .4);
    return piece;
  }

  function setBackground(colour) {
    background = colour;
    board.classList.remove(...backgrounds.map(bg => "board-" + bg));
    board.classList.add("board-" + colour);
    document.querySelectorAll('input[name="board-background"]').forEach(input => {
      input.checked = input.value === colour;
    });
  }
  setBackground(background);

  function makeVisual(item) {
    if (item.image_url) {
      const image = document.createElement("img");
      image.src = item.image_url;
      image.alt = item.name;
      image.draggable = false;
      image.addEventListener("error", () => {
        const fallback = document.createElement("span");
        fallback.className = "piece-fallback";
        fallback.textContent = item.name;
        image.replaceWith(fallback);
      }, {once: true});
      return image;
    }
    const text = document.createElement("span");
    text.className = "piece-fallback";
    text.textContent = item.name;
    return text;
  }

  function renderPicker() {
    const term = $("picker-search").value.trim().toLowerCase();
    const category = $("picker-category").value;
    const occasion = $("picker-occasion").value;
    const shown = [...items.values()].filter(item => {
      const search = [item.name, item.category, item.color_main_1, item.color_main_2,
        ...(item.accent_colors || [])].join(" ").toLowerCase();
      return (!term || search.includes(term)) && (!category || item.category === category)
        && (!occasion || (item.occasion || []).includes(occasion));
    });
    const picker = $("picker-items");
    picker.replaceChildren();
    for (const item of shown) {
      const added = pieces.some(piece => piece.id === item.id);
      const button = document.createElement("button");
      button.type = "button";
      button.className = "picker-item" + (added ? " in-outfit" : "");
      button.draggable = !added;
      button.setAttribute("aria-label", (added ? "Select " : "Add ") + item.name);
      const photo = document.createElement("div");
      photo.className = "picker-photo";
      photo.append(makeVisual(item));
      const status = document.createElement("span");
      status.className = "picker-add";
      status.textContent = added ? "✓" : "+";
      photo.append(status);
      const name = document.createElement("span");
      name.className = "picker-name";
      name.textContent = item.name;
      button.append(photo, name);
      button.addEventListener("click", () => addPiece(item.id));
      button.addEventListener("dragstart", event => {
        if (added) { event.preventDefault(); return; }
        event.dataTransfer.setData("text/plain", String(item.id));
        event.dataTransfer.effectAllowed = "copy";
      });
      picker.append(button);
    }
    $("picker-count").textContent = shown.length + " pieces";
    $("picker-empty").hidden = shown.length !== 0;
  }

  function updatePosition(element, piece) {
    element.style.left = piece.x + "%";
    element.style.top = piece.y + "%";
    element.style.width = piece.width + "%";
    element.firstElementChild.style.transform = "rotate(" + piece.rotation + "deg)";
  }

  function selectPiece(id) {
    selected = id;
    for (const element of layer.children) {
      const active = Number(element.dataset.id) === selected;
      element.classList.toggle("selected", active);
      element.setAttribute("aria-pressed", String(active));
    }
    refreshControls();
  }

  function refreshControls() {
    const piece = currentPiece();
    $("selected-name").textContent = piece ? items.get(piece.id).name : "Select a piece";
    $("selection-controls").hidden = !piece;
    $("selection-hint").hidden = !!piece;
    if (!piece) return;
    sizeInput.value = piece.width;
    rotationInput.value = piece.rotation;
    $("size-value").textContent = Math.round(piece.width) + "%";
    $("rotation-value").textContent = piece.rotation + "°";
    $("piece-front").disabled = pieces.at(-1) === piece;
    $("piece-back").disabled = pieces[0] === piece;
  }

  function renderCanvas() {
    layer.replaceChildren();
    pieces.forEach((piece, index) => {
      const item = items.get(piece.id);
      const element = document.createElement("button");
      element.type = "button";
      element.className = "canvas-piece";
      element.dataset.id = piece.id;
      element.style.zIndex = index + 1;
      element.setAttribute("aria-label", item.name + ", move with arrow keys");
      element.append(makeVisual(item));
      updatePosition(element, piece);
      element.addEventListener("pointerdown", event => {
        if (event.button !== 0 || saving) return;
        event.preventDefault();
        element.focus({preventScroll: true});
        selectPiece(piece.id);
        const rect = board.getBoundingClientRect();
        drag = {id: event.pointerId, element, piece, startX: event.clientX,
          startY: event.clientY, x: piece.x, y: piece.y, rect};
        element.setPointerCapture(event.pointerId);
      });
      element.addEventListener("pointermove", event => {
        if (!drag || drag.id !== event.pointerId || drag.element !== element) return;
        const nextX = drag.x + (event.clientX - drag.startX) / drag.rect.width * 100;
        const nextY = drag.y + (event.clientY - drag.startY) / drag.rect.height * 100;
        if (Math.abs(nextX - drag.x) + Math.abs(nextY - drag.y) > .1) markChanged();
        piece.x = nextX; piece.y = nextY;
        updatePosition(element, constrain(piece));
      });
      const stop = event => { if (drag && drag.id === event.pointerId) drag = null; };
      element.addEventListener("pointerup", stop);
      element.addEventListener("pointercancel", stop);
      element.addEventListener("lostpointercapture", stop);
      element.addEventListener("click", () => selectPiece(piece.id));
      element.addEventListener("keydown", event => {
        if (saving) return;
        const movement = {ArrowLeft: [-2, 0], ArrowRight: [2, 0],
          ArrowUp: [0, -2], ArrowDown: [0, 2]}[event.key];
        if (!movement) return;
        event.preventDefault();
        selectPiece(piece.id);
        piece.x += movement[0]; piece.y += movement[1];
        updatePosition(element, constrain(piece));
        markChanged();
      });
      layer.append(element);
    });
    $("canvas-empty").hidden = pieces.length > 0;
    $("piece-count").textContent = pieces.length + (pieces.length === 1 ? " piece" : " pieces");
    $("save-outfit").disabled = saving || !pieces.length;
    $("clear-board").disabled = saving || !pieces.length;
    selectPiece(selected);
  }

  // These are only initial canvas positions, not outfit recommendations.
  function startingPosition(item) {
    const presets = {
      Tops: [34, 26, 49], Bottoms: [36, 65, 48],
      Dresses: [35, 43, 65], Sets: [35, 43, 65],
      Shoes: [76, 83, 33], Footwear: [76, 83, 33],
      Accessories: [76, 22, 32], Bags: [76, 22, 33], Outerwear: [74, 48, 39]
    };
    const [x, y, width] = presets[item.category] || [73, 54, 35];
    const same = pieces.filter(piece => items.get(piece.id).category === item.category).length;
    return constrain({id: item.id, x: x + same * 7, y: y + same * 8, width, rotation: 0});
  }

  function addPiece(id, position) {
    if (saving || !items.has(id)) return;
    if (pieces.some(piece => piece.id === id)) {
      selectPiece(id);
      return;
    }
    if (pieces.length >= 20) {
      $("studio-status").textContent = "Up to 20 pieces can be saved in one outfit.";
      return;
    }
    const piece = startingPosition(items.get(id));
    if (position) {
      piece.x = position.x; piece.y = position.y;
      constrain(piece);
    }
    pieces.push(piece);
    selected = id;
    renderCanvas();
    renderPicker();
    markChanged();
  }

  function changeSelected(callback) {
    const piece = currentPiece();
    if (!piece || saving) return;
    callback(piece);
    constrain(piece);
    const element = layer.querySelector('[data-id="' + piece.id + '"]');
    if (element) updatePosition(element, piece);
    refreshControls();
    markChanged();
  }

  for (const control of ["picker-search", "picker-category", "picker-occasion"]) {
    $(control).addEventListener("input", renderPicker);
  }
  board.addEventListener("dragover", event => {
    event.preventDefault();
    event.dataTransfer.dropEffect = "copy";
    board.classList.add("dragging");
  });
  board.addEventListener("dragleave", event => {
    if (!board.contains(event.relatedTarget)) board.classList.remove("dragging");
  });
  board.addEventListener("drop", event => {
    event.preventDefault();
    board.classList.remove("dragging");
    const rect = board.getBoundingClientRect();
    addPiece(Number(event.dataTransfer.getData("text/plain")), {
      x: (event.clientX - rect.left) / rect.width * 100,
      y: (event.clientY - rect.top) / rect.height * 100
    });
  });
  board.addEventListener("click", event => {
    if (!event.target.closest(".canvas-piece")) selectPiece(null);
  });
  sizeInput.addEventListener("input", () => changeSelected(piece => { piece.width = Number(sizeInput.value); }));
  rotationInput.addEventListener("input", () => changeSelected(piece => { piece.rotation = Number(rotationInput.value); }));
  const rotateBy = degrees => changeSelected(piece => {
    piece.rotation = ((piece.rotation + degrees + 540) % 360) - 180;
  });
  $("piece-left").addEventListener("click", () => rotateBy(-90));
  $("piece-right").addEventListener("click", () => rotateBy(90));

  function changeLayer(front) {
    const piece = currentPiece();
    if (!piece || saving) return;
    pieces = pieces.filter(p => p.id !== piece.id);
    if (front) pieces.push(piece); else pieces.unshift(piece);
    markChanged(); renderCanvas();
  }
  $("piece-front").addEventListener("click", () => changeLayer(true));
  $("piece-back").addEventListener("click", () => changeLayer(false));
  $("piece-remove").addEventListener("click", () => {
    if (saving) return;
    pieces = pieces.filter(piece => piece.id !== selected);
    selected = null; markChanged(); renderCanvas(); renderPicker();
  });
  $("clear-board").addEventListener("click", () => {
    if (saving || !confirm("Remove all pieces from this canvas?")) return;
    pieces = []; selected = null; markChanged(); renderCanvas(); renderPicker();
  });
  document.querySelectorAll('input[name="board-background"]').forEach(input => {
    input.addEventListener("change", () => { setBackground(input.value); markChanged(); });
  });
  $("outfit-name").addEventListener("input", markChanged);
  $("outfit-occasion").addEventListener("change", markChanged);

  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (saving || !pieces.length) return;
    const payload = { name: $("outfit-name").value.trim(), occasion: $("outfit-occasion").value,
      background, pieces };
    saving = true;
    const controls = [...form.querySelectorAll("button, input, select")];
    controls.forEach(control => { control.disabled = true; });
    $("save-outfit").textContent = "Saving…";
    $("studio-status").textContent = "Saving your outfit…";
    try {
      const response = await fetch(root.dataset.saveUrl, {
        method: "POST", credentials: "same-origin",
        headers: {"Content-Type": "application/json", "X-ClosetIQ-Studio": "save"},
        body: JSON.stringify(payload)
      });
      if (response.redirected) throw new Error("Your session expired. Log in again in another tab, then retry.");
      const result = await response.json();
      if (!response.ok || !result.url) throw new Error(result.error || "Could not save this outfit.");
      dirty = false;
      location.assign(result.url);
    } catch (error) {
      $("studio-status").textContent = error.message || "Couldn't save. Please try again.";
      saving = false;
      controls.forEach(control => { control.disabled = false; });
      $("save-outfit").textContent = "♡ Save outfit";
      renderCanvas();
    }
  });
  window.addEventListener("beforeunload", event => {
    if (dirty) { event.preventDefault(); event.returnValue = ""; }
  });

  renderPicker();
  renderCanvas();
  if (data.start_id && items.has(data.start_id)) addPiece(data.start_id);
  dirty = false;
});
