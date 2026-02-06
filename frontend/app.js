const signSelect = document.getElementById("signSelect");
const predLabel = document.getElementById("predLabel");
const confLabel = document.getElementById("confLabel");
const matchStatus = document.getElementById("matchStatus");
const sequenceStatus = document.getElementById("sequenceStatus");
const tutorialTitle = document.getElementById("tutorialTitle");
const tutorialSummary = document.getElementById("tutorialSummary");
const tutorialLink = document.getElementById("tutorialLink");
const tutorialMeta = document.getElementById("tutorialMeta");
const tutorialFrame = document.getElementById("tutorialFrame");
const tutorialUrlInput = document.getElementById("tutorialUrl");
const tutorialApply = document.getElementById("tutorialApply");
const splash = document.getElementById("splash");
const overlay = document.getElementById("successOverlay");
const notes = document.getElementById("notes");
const holdHint = document.getElementById("holdHint");
const overlayCanvas = document.getElementById("overlayCanvas");
const overlayCtx = overlayCanvas.getContext("2d");
const coachingEmpty = document.getElementById("coachingEmpty");
const coachingText = document.getElementById("coachingText");
const settingsBtn = document.getElementById("settingsBtn");
const settingsPanel = document.getElementById("settingsPanel");
const llmBaseUrlInput = document.getElementById("llmBaseUrl");
const llmModelInput = document.getElementById("llmModel");
const llmEnabledToggle = document.getElementById("llmEnabled");
const modelVersionSelectUser = document.getElementById("modelVersionSelectUser");
const modelSelectApplyUser = document.getElementById("modelSelectApplyUser");
const sentenceText = document.getElementById("sentenceText");
const sentenceClear = document.getElementById("sentenceClear");
const sentenceSave = document.getElementById("sentenceSave");
const sentenceSaved = document.getElementById("sentenceSaved");
const feedbackToggle = document.getElementById("feedbackToggle");
const feedbackNow = document.getElementById("feedbackNow");
const modeLearner = document.getElementById("modeLearner");
const modeDeveloper = document.getElementById("modeDeveloper");
const devPanel = document.getElementById("devPanel");
const mainSplit = document.querySelector(".split");
const devVideo = document.getElementById("devVideo");
const devLabel = document.getElementById("devLabel");
const devUpload = document.getElementById("devUpload");
const devUploadStatus = document.getElementById("devUploadStatus");
const devUploadSelect = document.getElementById("devUploadSelect");
const devPredict = document.getElementById("devPredict");
const devPredictStatus = document.getElementById("devPredictStatus");
const devExtract = document.getElementById("devExtract");
const devTrain = document.getElementById("devTrain");
const devTrainLabel = document.getElementById("devTrainLabel");
const devTrainNotes = document.getElementById("devTrainNotes");
const devTrainStatus = document.getElementById("devTrainStatus");
const modelVersionSelect = document.getElementById("modelVersionSelect");
const modelSelectApply = document.getElementById("modelSelectApply");
const modelSelectStatus = document.getElementById("modelSelectStatus");
const devUploadsList = document.getElementById("devUploadsList");

let signs = [];
let currentSign = null;
let overlayTimer = null;
let inFlight = false;
let lastFeedbackAt = 0;
let lastStableSign = null;
let lastStableAt = 0;
let sentenceParts = [];
let llmModel = localStorage.getItem("llm:model") || "qwen2.5:3b";
let llmBaseUrl = localStorage.getItem("llm:baseUrl") || "http://localhost:11434";
let liveFeedbackEnabled = false;
let lastFeedbackSign = null;
let lastPredictionData = null;
let lastWrongSign = null;
let lastWrongAt = 0;
let lastWrongFeedbackAt = 0;

const HAND_CONNECTIONS = [
  [0, 1],[1, 2],[2, 3],[3, 4],
  [0, 5],[5, 6],[6, 7],[7, 8],
  [5, 9],[9,10],[10,11],[11,12],
  [9,13],[13,14],[14,15],[15,16],
  [13,17],[17,18],[18,19],[19,20],
  [0,17],
];

async function loadSigns() {
  const res = await fetch("/api/signs");
  signs = await res.json();

  signSelect.innerHTML = "";
  signs.forEach((sign) => {
    const option = document.createElement("option");
    option.value = sign.name;
    option.textContent = sign.name;
    signSelect.appendChild(option);
  });

  currentSign = signs[0] || null;
  llmModelInput.value = llmModel;
  llmBaseUrlInput.value = llmBaseUrl;
  updateTutorial();
  await loadModelVersions();
  await loadUploads();
}

function updateTutorial() {
  if (!currentSign) {
    tutorialTitle.textContent = "Select a sign to view guidance.";
    tutorialSummary.textContent = "";
    tutorialLink.href = "#";
    tutorialLink.textContent = "Open tutorial in new tab";
    tutorialFrame.src = "";
    tutorialMeta.textContent = "";
    return;
  }

  const tutorial = currentSign.tutorial;
  tutorialTitle.textContent = currentSign.name;

  if (tutorial) {
    tutorialSummary.textContent = tutorial.summary;
    tutorialLink.href = tutorial.url;
    tutorialLink.textContent = "Open tutorial in new tab";
    const storedUrl = localStorage.getItem(`video:${currentSign.name}`);
    const urlToUse = storedUrl || "";
    tutorialUrlInput.value = storedUrl || "";
    tutorialFrame.src = toEmbedUrl(urlToUse);
    tutorialMeta.textContent = `Source: ${tutorial.source}`;
  } else {
    tutorialSummary.textContent = "Tutorial coming soon. Add a reference for this sign.";
    tutorialLink.href = "#";
    tutorialLink.textContent = "Add tutorial";
    tutorialFrame.src = "";
    tutorialUrlInput.value = "";
    tutorialMeta.textContent = "";
  }

  coachingEmpty.style.display = "block";
  coachingText.textContent = "";

  const saved = localStorage.getItem(`notes:${currentSign.name}`) || "";
  notes.value = saved;
}

function showOverlay() {
  overlay.classList.add("active");
  if (overlayTimer) {
    clearTimeout(overlayTimer);
  }
  overlayTimer = setTimeout(() => overlay.classList.remove("active"), 3000);
}

function toEmbedUrl(url) {
  if (!url) return "";
  if (url.includes("youtube.com/watch")) {
    const id = new URL(url).searchParams.get("v");
    return id ? `https://www.youtube.com/embed/${id}` : url;
  }
  if (url.includes("youtu.be/")) {
    const id = url.split("youtu.be/")[1].split("?")[0];
    return `https://www.youtube.com/embed/${id}`;
  }
  return url;
}

async function pollPrediction() {
  if (inFlight) return;
  inFlight = true;
  try {
    const video = document.getElementById("camera");
    if (!video || video.readyState < 2) {
      holdHint.textContent = "Waiting for camera…";
      return;
    }

    const canvas = document.createElement("canvas");
    canvas.width = 640;
    canvas.height = 480;
    const ctx = canvas.getContext("2d");
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

    const image = canvas.toDataURL("image/jpeg", 0.9);
    const res = await fetch("/api/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ image, target: currentSign?.name || null }),
    });
    const data = await res.json();
    lastPredictionData = data;

    predLabel.textContent = `Pred: ${data.sign || "--"}`;
    confLabel.textContent = `Conf: ${data.confidence?.toFixed(2) ?? "--"}`;
    sequenceStatus.textContent = `Seq: ${data.seq_count ?? "--"}/${data.seq_len ?? "--"}`;
    holdHint.textContent = `Hold 5–10s • ${data.seq_count ?? "--"}/${data.seq_len ?? "--"}`;

    drawLandmarks(data.landmarks);
    maybeTriggerFeedback(data);
    updateSentence(data);

    const target = currentSign?.name || null;
    const isTarget = data.sign && target && data.sign.toLowerCase() === target.toLowerCase();
    const strong = data.sign && data.confidence >= 0.8;
    const mid = data.sign && data.confidence >= 0.5;

    if (isTarget && strong) {
      matchStatus.textContent = `Recognized: ${data.sign}`;
      matchStatus.style.color = "#2be38d";
      showOverlay();
    } else if (mid && data.sign && !isTarget) {
      matchStatus.textContent = `You are doing: ${data.sign}`;
      matchStatus.style.color = "#f8c33b";
      if (shouldTriggerWrongFeedback(data.sign)) {
        updateCoachTips(data);
      }
    } else {
      matchStatus.textContent = "Waiting for match…";
      matchStatus.style.color = "#37d0ff";
    }

  } catch (err) {
    console.error(err);
  } finally {
    inFlight = false;
  }
}

function drawLandmarks(landmarks) {
  if (!landmarks) {
    overlayCtx.clearRect(0, 0, overlayCanvas.width, overlayCanvas.height);
    return;
  }

  const { width, height } = overlayCanvas.getBoundingClientRect();
  overlayCanvas.width = Math.floor(width * window.devicePixelRatio);
  overlayCanvas.height = Math.floor(height * window.devicePixelRatio);
  overlayCtx.setTransform(1, 0, 0, 1, 0, 0);
  overlayCtx.scale(window.devicePixelRatio, window.devicePixelRatio);

  overlayCtx.clearRect(0, 0, width, height);
  overlayCtx.strokeStyle = "rgba(120, 240, 255, 0.9)";
  overlayCtx.fillStyle = "rgba(120, 240, 255, 0.9)";
  overlayCtx.lineWidth = 1.2;

  const drawPoints = (pts) => {
    pts.forEach(([x, y]) => {
      overlayCtx.beginPath();
      overlayCtx.arc(x * width, y * height, 2.2, 0, Math.PI * 2);
      overlayCtx.fill();
    });
  };

  const drawHandConnections = (pts) => {
    HAND_CONNECTIONS.forEach(([a, b]) => {
      const p1 = pts[a];
      const p2 = pts[b];
      if (!p1 || !p2) return;
      overlayCtx.beginPath();
      overlayCtx.moveTo(p1[0] * width, p1[1] * height);
      overlayCtx.lineTo(p2[0] * width, p2[1] * height);
      overlayCtx.stroke();
    });
  };

  if (landmarks.face?.length) {
    drawPoints(landmarks.face);
  }
  if (landmarks.left_hand?.length) {
    drawHandConnections(landmarks.left_hand);
    drawPoints(landmarks.left_hand);
  }
  if (landmarks.right_hand?.length) {
    drawHandConnections(landmarks.right_hand);
    drawPoints(landmarks.right_hand);
  }
}

async function initCamera() {
  const video = document.getElementById("camera");
  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      video: {
        width: { ideal: 640 },
        height: { ideal: 480 },
        frameRate: { ideal: 30, max: 30 },
      },
      audio: false,
    });
    video.srcObject = stream;
  } catch (err) {
    console.error("Camera access failed", err);
  }
}

function updateCoachTips(data) {
  if (!llmEnabledToggle.checked) {
    coachingEmpty.style.display = "block";
    coachingText.textContent = "";
    coachingEmpty.textContent = "Live feedback disabled.";
    return;
  }
  const now = Date.now();
  if (now - lastFeedbackAt < 1800) return;
  if (!data.sign) return;

  coachingEmpty.style.display = "block";
  coachingEmpty.textContent = "Fetching feedback…";
  lastFeedbackAt = now;
  lastWrongFeedbackAt = now;
  fetchFeedback(data).catch((err) => console.error(err));
}

function shouldTriggerWrongFeedback(sign) {
  const now = Date.now();
  if (sign !== lastWrongSign) {
    lastWrongSign = sign;
    lastWrongAt = now;
    lastWrongFeedbackAt = 0;
    return true;
  }
  if (now - lastWrongAt >= 30000 && now - lastWrongFeedbackAt >= 30000) {
    lastWrongFeedbackAt = now;
    return true;
  }
  return false;
}

function setMode(mode) {
  if (mode === "developer") {
    devPanel.classList.add("active");
    mainSplit.style.display = "none";
  } else {
    devPanel.classList.remove("active");
    mainSplit.style.display = "grid";
  }
}

async function loadUploads() {
  const res = await fetch("/api/dev/uploads");
  const items = await res.json();
  devUploadSelect.innerHTML = "";
  devUploadsList.innerHTML = "";
  items.forEach((item) => {
    const opt = document.createElement("option");
    opt.value = item.id;
    opt.textContent = `${item.id} • ${item.label || "unlabeled"}`;
    devUploadSelect.appendChild(opt);

    const row = document.createElement("div");
    row.textContent = `${item.id} | ${item.label || "unlabeled"} | ${item.file_path}`;
    devUploadsList.appendChild(row);
  });
}

async function loadModelVersions() {
  const res = await fetch("/api/models");
  const data = await res.json();
  modelVersionSelect.innerHTML = "";
  modelVersionSelectUser.innerHTML = "";
  data.versions.forEach((v) => {
    const opt = document.createElement("option");
    opt.value = v.id;
    opt.textContent = `${v.label} (${v.id})`;
    if (data.active && v.id === data.active) {
      opt.selected = true;
    }
    modelVersionSelect.appendChild(opt);

    const opt2 = document.createElement("option");
    opt2.value = v.id;
    opt2.textContent = `${v.label} (${v.id})`;
    if (data.active && v.id === data.active) {
      opt2.selected = true;
    }
    modelVersionSelectUser.appendChild(opt2);
  });
}

function maybeTriggerFeedback(data) {
  if (!liveFeedbackEnabled) return;
  if (!data.sign) return;

  const changed = data.sign !== lastFeedbackSign;
  if (changed) {
    lastFeedbackSign = data.sign;
    updateCoachTips(data);
    liveFeedbackEnabled = false;
    feedbackToggle.textContent = "Start live feedback";
    coachingEmpty.textContent = "Live feedback paused.";
  }
}

async function fetchFeedback(data) {
  const payload = {
    target: currentSign?.name || null,
    prediction: data.sign,
    confidence: data.confidence,
    seq_count: data.seq_count,
    seq_len: data.seq_len,
    summary: summarizeLandmarks(data.landmarks),
    model: llmModelInput.value || null,
    base_url: llmBaseUrlInput.value || null,
  };

  const res = await fetch("/api/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const out = await res.json();
  if (out && out.text) {
    coachingEmpty.style.display = "none";
    coachingText.textContent = out.text;
  }
}

function summarizeLandmarks(landmarks) {
  if (!landmarks) return null;
  const handPoints = [
    ...(landmarks.left_hand || []),
    ...(landmarks.right_hand || []),
  ];
  if (!handPoints.length) return { hands: 0 };

  const xs = handPoints.map((p) => p[0]);
  const ys = handPoints.map((p) => p[1]);
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  const minY = Math.min(...ys);
  const maxY = Math.max(...ys);
  return {
    hands: handPoints.length ? 1 : 0,
    bbox: {
      minX,
      minY,
      maxX,
      maxY,
      width: maxX - minX,
      height: maxY - minY,
    },
  };
}

function updateSentence(data) {
  if (!data.sign || data.confidence < 0.75) return;
  const now = Date.now();
  if (data.sign !== lastStableSign) {
    lastStableSign = data.sign;
    lastStableAt = now;
    return;
  }
  if (now - lastStableAt < 900) return;
  const lastWord = sentenceParts[sentenceParts.length - 1];
  if (lastWord === data.sign) return;
  sentenceParts.push(data.sign);
  sentenceText.textContent = sentenceParts.join(" ");
  lastStableAt = now;
}

function renderSavedSentences() {
  const keys = Object.keys(localStorage).filter((k) => k.startsWith("sentence:")).sort();
  if (!keys.length) {
    sentenceSaved.textContent = "Saved phrases will appear here.";
    return;
  }
  sentenceSaved.textContent = "";
  keys.slice(-5).forEach((key) => {
    const line = document.createElement("div");
    line.textContent = localStorage.getItem(key);
    sentenceSaved.appendChild(line);
  });
}

settingsBtn.addEventListener("click", () => {
  settingsPanel.classList.toggle("active");
});

llmModelInput.addEventListener("change", () => {
  llmModel = llmModelInput.value.trim() || "qwen2.5:3b";
  llmModelInput.value = llmModel;
  localStorage.setItem("llm:model", llmModel);
});

llmBaseUrlInput.addEventListener("change", () => {
  llmBaseUrl = llmBaseUrlInput.value.trim() || "http://localhost:11434";
  llmBaseUrlInput.value = llmBaseUrl;
  localStorage.setItem("llm:baseUrl", llmBaseUrl);
});

splash.addEventListener("click", () => {
  splash.classList.add("hidden");
});

tutorialApply.addEventListener("click", () => {
  if (!currentSign) return;
  const url = tutorialUrlInput.value.trim();
  if (!url) return;
  localStorage.setItem(`video:${currentSign.name}`, url);
  tutorialFrame.src = toEmbedUrl(url);
  tutorialLink.href = url;
});

sentenceClear.addEventListener("click", () => {
  sentenceParts = [];
  sentenceText.textContent = "—";
});

sentenceSave.addEventListener("click", () => {
  if (!sentenceParts.length) return;
  const key = `sentence:${Date.now()}`;
  localStorage.setItem(key, sentenceParts.join(" "));
  renderSavedSentences();
});

modeLearner.addEventListener("click", () => setMode("learner"));
modeDeveloper.addEventListener("click", () => setMode("developer"));

devUpload.addEventListener("click", async () => {
  if (!devVideo.files.length) return;
  const form = new FormData();
  form.append("file", devVideo.files[0]);
  form.append("label", devLabel.value || "");
  devUploadStatus.textContent = "Uploading...";
  const res = await fetch("/api/dev/upload", { method: "POST", body: form });
  const data = await res.json();
  devUploadStatus.textContent = `Uploaded: ${data.id}`;
  await loadUploads();
});

devPredict.addEventListener("click", async () => {
  const id = Number(devUploadSelect.value);
  if (!id) return;
  devPredictStatus.textContent = "Predicting...";
  const res = await fetch("/api/dev/predict_video", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ upload_id: id }),
  });
  const data = await res.json();
  devPredictStatus.textContent = data.error ? data.error : `Pred: ${data.prediction} (${data.confidence?.toFixed(2) ?? "--"})`;
});

devExtract.addEventListener("click", async () => {
  const id = Number(devUploadSelect.value);
  if (!id) return;
  devPredictStatus.textContent = "Extracting landmarks...";
  const res = await fetch("/api/dev/extract_landmarks", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ upload_id: id }),
  });
  const data = await res.json();
  devPredictStatus.textContent = data.error ? data.error : `Extracted ${data.frames} frames`;
  await loadUploads();
});

devTrain.addEventListener("click", async () => {
  devTrainStatus.textContent = "Starting training...";
  const res = await fetch("/api/dev/train", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ label: devTrainLabel.value || "Custom fine-tune", notes: devTrainNotes.value || "" }),
  });
  const data = await res.json();
  devTrainStatus.textContent = `Status: ${data.status}`;
  await loadModelVersions();
});

modelSelectApply.addEventListener("click", async () => {
  const id = modelVersionSelect.value;
  modelSelectStatus.textContent = "Switching model...";
  const res = await fetch("/api/models/select", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id }),
  });
  const data = await res.json();
  modelSelectStatus.textContent = `Active: ${data.active}`;
});

modelSelectApplyUser.addEventListener("click", async () => {
  const id = modelVersionSelectUser.value;
  const res = await fetch("/api/models/select", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id }),
  });
  const data = await res.json();
  modelSelectStatus.textContent = `Active: ${data.active}`;
});

feedbackToggle.addEventListener("click", () => {
  liveFeedbackEnabled = !liveFeedbackEnabled;
  feedbackToggle.textContent = liveFeedbackEnabled ? "Stop live feedback" : "Start live feedback";
  coachingEmpty.textContent = liveFeedbackEnabled ? "Waiting for sign change…" : "Live feedback paused.";
});

feedbackNow.addEventListener("click", () => {
  if (!liveFeedbackEnabled) {
    liveFeedbackEnabled = true;
    feedbackToggle.textContent = "Stop live feedback";
  }
  if (!lastPredictionData || !lastPredictionData.sign) {
    coachingEmpty.textContent = "Show a sign first, then click for feedback.";
    return;
  }
  updateCoachTips(lastPredictionData);
});

signSelect.addEventListener("change", (event) => {
  const name = event.target.value;
  currentSign = signs.find((s) => s.name === name) || null;
  updateTutorial();
});

notes.addEventListener("input", () => {
  if (!currentSign) return;
  localStorage.setItem(`notes:${currentSign.name}`, notes.value);
});

loadSigns();
initCamera();
renderSavedSentences();
setMode("learner");
setInterval(pollPrediction, 600);
