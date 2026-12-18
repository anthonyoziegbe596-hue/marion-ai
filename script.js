async function apiRequest(path, data = {}) {
  const response = await fetch(path, {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    credentials: 'same-origin',
    body: JSON.stringify(data)
  });

  const result = await response.json();
  if (!response.ok) throw new Error(result.error || 'Something went wrong.');
  return result;
}

function showScreen(name) {
  document.querySelectorAll('.screen').forEach(screen => {
    screen.classList.add('hidden');
  });

  const target = document.getElementById(name);
  if (target) target.classList.remove('hidden');

  if (name === 'history') updateHistory();
  if (name === 'chat') loadChatHistory();
  if (name === 'documents') showSavedDocuments();
}

function notify(message) {
  alert(message);
}

async function openDashboard() {
  try {
    const response = await fetch('/api/me', {credentials: 'same-origin'});
    if (response.ok) {
      showScreen('dashboard');
    } else {
      showScreen('signin');
    }
  } catch {
    notify('Marion AI server is not connected. Please start the server.');
  }
}

async function signupUser() {
  const username = document.getElementById('signupUsername').value.trim();
  const password = document.getElementById('signupPassword').value;
  const confirm = document.getElementById('signupConfirm').value;
  const status = document.getElementById('signupStatus');

  if (password !== confirm) {
    status.textContent = 'Your passwords do not match.';
    return;
  }

  status.textContent = 'Creating your account...';

  try {
    await apiRequest('/api/signup', {username, password});
    status.textContent = 'Account created! Welcome to Marion AI.';
    showScreen('dashboard');
  } catch (error) {
    status.textContent = error.message;
  }
}

async function loginUser() {
  const username = document.getElementById('loginUsername').value.trim();
  const password = document.getElementById('loginPassword').value;
  const status = document.getElementById('loginStatus');

  status.textContent = 'Signing in...';

  try {
    await apiRequest('/api/login', {username, password});
    status.textContent = 'Login successful.';
    showScreen('dashboard');
  } catch (error) {
    status.textContent = error.message;
  }
}

async function logoutUser() {
  try {
    await apiRequest('/api/logout');
    showScreen('welcome');
  } catch (error) {
    notify(error.message);
  }
}

function saveLocal(key, value) {
  const items = JSON.parse(localStorage.getItem(key) || '[]');
  items.push(value);
  localStorage.setItem(key, JSON.stringify(items));
}

async function loadChatHistory() {
  const messages = document.getElementById('chatMessages');
  if (!messages) return;

  try {
    const response = await fetch('/api/history', {
      credentials: 'same-origin'
    });

    if (!response.ok) return;

    const result = await response.json();
    messages.replaceChildren();

    result.messages.forEach(item => {
      const bubble = document.createElement('div');
      bubble.className = 'bubble';
      bubble.textContent =
        (item.role === 'user' ? 'You: ' : 'Marion AI: ') + item.content;
      messages.appendChild(bubble);
    });

    messages.scrollTop = messages.scrollHeight;
  } catch (error) {
    console.error('Could not load Marion chat history:', error);
  }
}

document.getElementById('chatForm').addEventListener('submit', async event => {
  event.preventDefault();

  const input = document.getElementById('chatInput');
  const value = input.value.trim();
  if (!value) return;

  const messages = document.getElementById('chatMessages');

  const bubble = document.createElement('div');
  bubble.className = 'bubble';
  bubble.textContent = 'You: ' + value;
  messages.appendChild(bubble);

  saveLocal('marionChats', value);
  input.value = '';

  const notice = document.createElement('p');
  notice.className = 'notice';
  notice.textContent = 'Marion AI is thinking...';
  messages.appendChild(notice);

  try {
    const response = await fetch('/api/chat', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      credentials: 'same-origin',
      body: JSON.stringify({message: value, provider: document.getElementById('aiProvider')?.value || 'gemini'})
    });

    const result = await response.json();

    if (!response.ok) {
      throw new Error(result.error || 'Gemini request failed.');
    }

    notice.className = 'bubble';
    notice.textContent = 'Marion AI: ' + result.reply;
    speakMarionReply(result.reply);

  } catch (error) {
    notice.textContent = 'Marion AI: ' + error.message;
  }
});

function saveNote() {
  const input = document.getElementById('noteInput');
  const value = input.value.trim();
  if (!value) return notify('Write a note first.');

  saveLocal('marionNotes', value);
  input.value = '';
  renderNotes();
}

function renderNotes() {
  const list = document.getElementById('noteList');
  list.replaceChildren();

  const notes = JSON.parse(localStorage.getItem('marionNotes') || '[]');
  notes.forEach(note => {
    const item = document.createElement('div');
    item.className = 'setting-card';
    item.textContent = note;
    list.appendChild(item);
  });
}

async function generateDocument() {
  const prompt = document.getElementById("docPrompt").value.trim();
  const status = document.getElementById("docAiStatus");
  const content = document.getElementById("docContent");

  if (!prompt) {
    status.textContent = "Describe the document first.";
    return;
  }

  status.textContent = "Gemini is writing your document...";

  try {
    const response = await fetch("/api/document", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      credentials: "same-origin",
      body: JSON.stringify({prompt})
    });

    const result = await response.json();

    if (!response.ok) {
      throw new Error(result.error || "Document generation failed.");
    }

    content.value = result.reply;
    status.textContent = "Your document is ready! You can edit, save or download it.";
  } catch (error) {
    status.textContent = error.message;
  }
}



async function generateMarionApp() {
  const name = document.getElementById("appName").value.trim();
  const platform = document.getElementById("appPlatform").value;
  const prompt = document.getElementById("appPrompt").value.trim();
  const status = document.getElementById("appBuilderStatus");
  const output = document.getElementById("appCodeOutput");
  const preview = document.getElementById("appPreview");
  const button = document.getElementById("generateAppButton");
  const buildStatus = document.getElementById("appBuildStatus");

  if (!name || !prompt) {
    status.textContent = "Enter an app name and describe the app first.";
    return;
  }

  button.disabled = true;
  status.textContent = "Marion AI is designing and building your app...";
  output.textContent = "Generating app code...";
  preview.textContent = "Your preview will appear here when generation finishes.";
  buildStatus.textContent = "Saving your installable app...";

  try {
    const response = await fetch("/api/app-builder", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      credentials: "same-origin",
      body: JSON.stringify({
        app_name: name,
        platform: platform,
        prompt: prompt
      })
    });

    const result = await response.json();

    if (!response.ok) {
      throw new Error(result.error || "App generation failed.");
    }

    if (!result.app_url) {
      throw new Error("The app was generated, but its install address is missing.");
    }

    output.textContent = result.code;

    const frame = document.createElement("iframe");
    frame.title = name + " preview";
    frame.style.width = "100%";
    frame.style.height = "520px";
    frame.style.border = "1px solid #555";
    frame.style.borderRadius = "12px";
    frame.setAttribute("sandbox", "allow-scripts");
    frame.srcdoc = result.code;
    preview.replaceChildren(frame);

    const heading = document.createElement("p");
    heading.textContent = name + " is ready!";

    const openLink = document.createElement("a");
    openLink.href = result.app_url;
    openLink.target = "_blank";
    openLink.rel = "noopener noreferrer";
    openLink.textContent = "Open Your App";
    openLink.style.cssText =
      "display:inline-block;padding:13px 20px;margin:8px;" +
      "border-radius:12px;background:#7045c5;color:white;" +
      "text-decoration:none;font-weight:bold;";

    const address = document.createElement("p");
    address.textContent = result.app_url;
    address.style.cssText = "overflow-wrap:anywhere;";

    buildStatus.replaceChildren(heading, openLink, address);
    status.textContent = "Your app has been generated and saved!";
  } catch (error) {
    status.textContent = error.message;
    output.textContent = "No app code was generated.";
    buildStatus.textContent = "App generation or saving failed.";
  } finally {
    button.disabled = false;
  }
}

function saveDocument() {
  const title = document.getElementById('docTitle').value.trim();
  const content = document.getElementById('docContent').value.trim();

  if (!title || !content) return notify('Enter a title and document content.');

  saveLocal('marionDocuments', {title, content});
  document.getElementById('docStatus').textContent = 'Document saved on this device.';
}

function saveMeeting() {
  const title = document.getElementById('meetingTitle').value.trim();
  const date = document.getElementById('meetingDate').value;
  const notes = document.getElementById('meetingNotes').value.trim();

  if (!title) return notify('Enter a meeting title.');

  saveLocal('marionMeetings', {title, date, notes});
  document.getElementById('meetingStatus').textContent = 'Meeting plan saved on this device.';
}

async function deleteAllHistory() {
  if (!confirm("Delete all your chat history permanently?")) return;

  try {
    const response = await fetch("/api/history/clear", {
      method: "POST",
      credentials: "same-origin"
    });

    const result = await response.json();

    if (!response.ok) {
      throw new Error(result.error || "Could not delete history.");
    }

    localStorage.removeItem("marionChats");

    const chatMessages = document.getElementById("chatMessages");
    if (chatMessages) chatMessages.replaceChildren();

    updateHistory();
    notify("All chat history deleted successfully.");
  } catch (error) {
    notify(error.message);
  }
}

function updateHistory() {
  const list = document.getElementById('historyList');
  list.replaceChildren();

  const chats = JSON.parse(localStorage.getItem('marionChats') || '[]');

  if (!chats.length) {
    list.textContent = 'No saved conversations yet.';
    return;
  }

  chats.forEach(message => {
    const item = document.createElement('div');
    item.className = 'setting-card';
    item.textContent = 'You: ' + message;
    list.appendChild(item);
  });
}

renderNotes();

/* Marion floating assistant panel */
function toggleMarionAssistant() {
  const panel = document.getElementById('marionAssistantPanel');
  if (!panel) return;
  panel.classList.toggle('hidden');
}

/* Marion Assistant: Gemini chat and voice */
(function () {
  const form = document.getElementById('marionVoiceForm');
  const input = document.getElementById('marionVoiceInput');
  const messages = document.getElementById('marionVoiceMessages');
  const mic = document.getElementById('marionMicButton');

  if (!form || !input || !messages || !mic) return;

  function addMessage(label, content) {
    const bubble = document.createElement('div');
    bubble.className = 'bubble';
    bubble.textContent = label + ': ' + content;
    messages.appendChild(bubble);
    messages.scrollTop = messages.scrollHeight;
    return bubble;
  }

  async function askMarion(message) {
    const appCommand = message.trim().match(
      /^(?:(?:hey|hi)\s+)?(?:marion[,\s]+)?(?:please\s+)?(?:open|launch|start)\s+(?:my\s+)?(whatsapp|youtube|you tube|chrome|google)(?:\s+app)?[.!?]*$/i
    );

    if (appCommand) {
      const app = appCommand[1].toLowerCase().replace(/\s+/g, '');
      addMessage('You', message);
      addMessage('Marion', 'Opening ' + appCommand[1] + '...');
      marionOpenApp(app);
      return;
    }

    addMessage('You', message);

    const waiting = addMessage('Marion', 'Thinking...');

    try {
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        credentials: 'same-origin',
        body: JSON.stringify({message, provider: document.getElementById('aiProvider')?.value || 'gemini'})
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.error || 'Marion could not respond.');
      }

      waiting.textContent = 'Marion: ' + result.reply;

      speakMarionReply(result.reply);

    } catch (error) {
      waiting.textContent = 'Marion: ' + error.message;
    }
  }

  form.addEventListener('submit', function (event) {
    event.preventDefault();
    const message = input.value.trim();
    if (!message) return;

    input.value = '';
    askMarion(message);
  });

  const SpeechRecognition =
    window.SpeechRecognition || window.webkitSpeechRecognition;

  if (SpeechRecognition) {
    const recognition = new SpeechRecognition();
    recognition.lang = 'en-US';
    recognition.continuous = false;
    recognition.interimResults = false;

    mic.addEventListener('click', function () {
      try {
        recognition.start();
        mic.textContent = '⏳';
      } catch (error) {
        addMessage('Marion', 'Please wait before trying the microphone again.');
      }
    });

    recognition.onresult = function (event) {
      input.value = event.results[0][0].transcript;
      form.requestSubmit();
    };

    recognition.onend = function () {
      mic.textContent = '🎙️';
    };

    recognition.onerror = function () {
      mic.textContent = '🎙️';
      addMessage('Marion', 'I could not hear you. Please try again.');
    };

  } else {
    mic.addEventListener('click', function () {
      addMessage('Marion', 'Voice input is not supported by this browser. You can type instead.');
    });
  }
})();


// Marion: approved Android app launch actions
function marionOpenApp(name) {
  const apps = {
    whatsapp: 'https://wa.me/',
    youtube: 'https://www.youtube.com/',
    google: 'https://www.google.com/',
    chrome: 'intent://www.google.com/#Intent;scheme=https;package=com.android.chrome;S.browser_fallback_url=https%3A%2F%2Fwww.google.com;end'
  };

  const destination = apps[String(name).toLowerCase()];

  if (!destination) {
    alert('That app is not configured yet.');
    return;
  }

  window.location.href = destination;
}

/* Marion shared voice-reply setting */
const MARION_VOICE_REPLY_KEY = 'marionVoiceRepliesEnabled';

function isMarionVoiceReplyEnabled() {
  return localStorage.getItem(MARION_VOICE_REPLY_KEY) !== 'false';
}

function speakMarionReply(message) {
  if (!isMarionVoiceReplyEnabled()) return;
  if (!('speechSynthesis' in window)) return;

  window.speechSynthesis.cancel();

  const speech = new SpeechSynthesisUtterance(message);
  speech.lang = 'en-US';
  window.speechSynthesis.speak(speech);
}

function setMarionVoiceReplies(enabled) {
  localStorage.setItem(MARION_VOICE_REPLY_KEY, String(enabled));

  document.querySelectorAll('.marion-voice-reply-toggle').forEach(toggle => {
    toggle.checked = enabled;
  });

  if (!enabled && 'speechSynthesis' in window) {
    window.speechSynthesis.cancel();
  }
}

document.querySelectorAll('.marion-voice-reply-toggle').forEach(toggle => {
  toggle.checked = isMarionVoiceReplyEnabled();

  toggle.addEventListener('change', () => {
    setMarionVoiceReplies(toggle.checked);
  });
});


/* Main Marion chat microphone */
(function () {
  const mic = document.getElementById('chatMicButton');
  const input = document.getElementById('chatInput');
  const form = document.getElementById('chatForm');

  if (!mic || !input || !form) return;

  const SpeechRecognition =
    window.SpeechRecognition || window.webkitSpeechRecognition;

  if (!SpeechRecognition) {
    mic.addEventListener('click', () => {
      alert('Voice input is not supported by this browser.');
    });
    return;
  }

  const recognition = new SpeechRecognition();
  recognition.lang = 'en-US';
  recognition.continuous = false;
  recognition.interimResults = false;

  mic.addEventListener('click', () => {
    try {
      recognition.start();
      mic.textContent = '⏳';
    } catch (error) {
      mic.textContent = '🎙️';
    }
  });

  recognition.onresult = event => {
    input.value = event.results[0][0].transcript;
    form.requestSubmit();
  };

  recognition.onend = () => {
    mic.textContent = '🎙️';
  };

  recognition.onerror = () => {
    mic.textContent = '🎙️';
  };
})();

function downloadDocument() {
  const title = document.getElementById('docTitle').value.trim();
  const content = document.getElementById('docContent').value.trim();

  if (!title || !content) {
    return notify('Enter a title and document content first.');
  }

  const file = new Blob([content], {type: 'text/plain;charset=utf-8'});
  const url = URL.createObjectURL(file);
  const link = document.createElement('a');

  link.href = url;
  link.download = title.replace(/[^a-z0-9_-]/gi, '_') + '.txt';
  document.body.appendChild(link);
  link.click();
  link.remove();

  URL.revokeObjectURL(url);
  document.getElementById('docStatus').textContent = 'Document downloaded.';
}

function showSavedDocuments() {
  const list = document.getElementById('savedDocuments');
  if (!list) return;

  list.replaceChildren();
  const documents = JSON.parse(localStorage.getItem('marionDocuments') || '[]');

  if (!documents.length) {
    list.textContent = 'No saved documents yet.';
    return;
  }

  documents.forEach((doc, index) => {
    const card = document.createElement('div');
    card.className = 'setting-card';

    const heading = document.createElement('strong');
    heading.textContent = doc.title;

    const open = document.createElement('button');
    open.className = 'secondary';
    open.textContent = 'Open Document';
    open.onclick = () => {
      document.getElementById('docTitle').value = doc.title;
      document.getElementById('docContent').value = doc.content;
      document.getElementById('docStatus').textContent = 'Document opened.';
    };

    card.append(heading, open);
    list.appendChild(card);
  });
}

// Marion Video Creator: display selected media
(function () {
  const picker = document.getElementById('videoFiles');
  const list = document.getElementById('videoMediaList');

  if (!picker || !list) return;

  picker.addEventListener('change', function () {
    list.replaceChildren();

    if (!picker.files.length) {
      list.textContent = 'No media selected yet.';
      return;
    }

    Array.from(picker.files).forEach(file => {
      const item = document.createElement('p');
      const size = (file.size / (1024 * 1024)).toFixed(2);
      item.textContent = `${file.name} — ${file.type || 'Unknown type'} — ${size} MB`;
      list.appendChild(item);
    });
  });
})();

// Marion Video Creator: media preview
function previewVideoMedia() {
  const picker = document.getElementById('videoFiles');
  const preview = document.getElementById('videoPreview');

  if (!picker || !preview) return;

  preview.replaceChildren();

  if (!picker.files.length) {
    preview.textContent = 'Select some media files first.';
    return;
  }

  Array.from(picker.files).forEach(file => {
    const url = URL.createObjectURL(file);
    const item = document.createElement('div');
    item.className = 'setting-card';

    const heading = document.createElement('p');
    heading.textContent = file.name;
    item.appendChild(heading);

    let media;

    if (file.type.startsWith('video/')) {
      media = document.createElement('video');
      media.controls = true;
      media.src = url;
      media.style.width = '100%';
      media.style.maxHeight = '320px';
    } else if (file.type.startsWith('image/')) {
      media = document.createElement('img');
      media.src = url;
      media.alt = file.name;
      media.style.maxWidth = '100%';
      media.style.maxHeight = '320px';
    } else if (file.type.startsWith('audio/')) {
      media = document.createElement('audio');
      media.controls = true;
      media.src = url;
      media.style.width = '100%';
    } else {
      URL.revokeObjectURL(url);
      heading.textContent += ' — Unsupported media type';
      preview.appendChild(item);
      return;
    }

    media.addEventListener('error', () => {
      heading.textContent += ' — Preview unavailable for this file';
    }, {once: true});

    item.appendChild(media);
    preview.appendChild(item);
  });
}


async function generateMarionImage() {
  const prompt = document.getElementById("imagePrompt").value.trim();
  const status = document.getElementById("imageStatus");
  const result = document.getElementById("imageResult");
  const button = document.getElementById("generateImageButton");

  if (!prompt) {
    status.textContent = "Describe the image first.";
    return;
  }

  status.textContent = "Marion AI is creating your image...";
  result.textContent = "Generating image. Please wait...";
  button.disabled = true;

  try {
    const response = await fetch("/api/image", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      credentials: "same-origin",
      body: JSON.stringify({prompt})
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.error || "Image generation failed.");
    }

    if (!data.image || !data.image.startsWith("data:image/")) {
      throw new Error("No valid image was returned.");
    }

    const img = document.createElement("img");
    img.src = data.image;
    img.alt = "Image generated by Marion AI";
    img.style.maxWidth = "100%";
    img.style.height = "auto";
    img.style.borderRadius = "14px";

    result.replaceChildren(img);
    status.textContent = "Your image is ready!";
  } catch (error) {
    result.textContent = "Image could not be displayed.";
    status.textContent = error.message;
  } finally {
    button.disabled = false;
  }
}


async function createMarionFilm() {
  const prompt = document.getElementById("aiFilmPrompt").value.trim();
  const status = document.getElementById("filmStatus");
  const result = document.getElementById("filmResult");
  const button = document.getElementById("createFilmButton");

  if (!prompt) {
    status.textContent = "Describe the film you want to create first.";
    return;
  }

  button.disabled = true;
  result.replaceChildren();

  try {
    status.textContent = "Marion AI is planning your three film scenes...";

    const storyboardResponse = await fetch("/api/film/storyboard", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      credentials: "same-origin",
      body: JSON.stringify({prompt})
    });

    const storyboard = await storyboardResponse.json();

    if (!storyboardResponse.ok) {
      throw new Error(storyboard.error || "Storyboard generation failed.");
    }

    if (!Array.isArray(storyboard.scenes) || storyboard.scenes.length !== 3) {
      throw new Error("Marion AI did not return exactly three scenes.");
    }

    const heading = document.createElement("h2");
    heading.textContent = storyboard.title || "Your Marion AI Film";
    result.appendChild(heading);

    const sceneImages = [];

    for (let i = 0; i < storyboard.scenes.length; i++) {
      const scene = storyboard.scenes[i];

      status.textContent =
        "Generating image for scene " + (i + 1) + " of 3...";

      const imageResponse = await fetch("/api/image", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        credentials: "same-origin",
        body: JSON.stringify({
          prompt: scene.image_prompt || scene.description || scene.title
        })
      });

      const imageData = await imageResponse.json();

      if (!imageResponse.ok || !imageData.image ||
          !imageData.image.startsWith("data:image/")) {
        throw new Error(
          imageData.error || "Could not generate image for scene " + (i + 1) + "."
        );
      }

      sceneImages.push(imageData.image);

      const card = document.createElement("section");
      card.className = "setting-card";

      const title = document.createElement("h3");
      title.textContent = "Scene " + (i + 1) + ": " + (scene.title || "Untitled");

      const description = document.createElement("p");
      description.textContent = scene.description || "";

      const image = document.createElement("img");
      image.src = imageData.image;
      image.alt = "Generated image for scene " + (i + 1);
      image.style.width = "100%";
      image.style.maxHeight = "320px";
      image.style.objectFit = "contain";
      image.style.borderRadius = "12px";

      card.append(title, description, image);
      result.appendChild(card);
    }

    status.textContent = "All scene images are ready. Rendering your MP4...";

    const renderResponse = await fetch("/api/film/render", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      credentials: "same-origin",
      body: JSON.stringify({images: sceneImages})
    });

    const renderData = await renderResponse.json();

    if (!renderResponse.ok || !renderData.video_url) {
      throw new Error(renderData.error || "MP4 rendering failed.");
    }

    const videoCard = document.createElement("section");
    videoCard.className = "setting-card";

    const videoTitle = document.createElement("h2");
    videoTitle.textContent = "Your Finished Marion AI Film";

    const readyMessage = document.createElement("p");
    readyMessage.textContent = "Your 9-second MP4 video is ready!";

    const video = document.createElement("video");
    video.src = renderData.video_url;
    video.controls = true;
    video.playsInline = true;
    video.preload = "auto";
    video.style.width = "100%";
    video.style.maxHeight = "360px";
    video.style.borderRadius = "12px";

    const watch = document.createElement("button");
    watch.type = "button";
    watch.textContent = "▶ WATCH YOUR MP4";
    watch.className = "primary";
    watch.style.display = "block";
    watch.style.width = "100%";
    watch.style.marginTop = "14px";

    watch.addEventListener("click", async () => {
      try {
        await video.play();
        readyMessage.textContent = "Playing your Marion AI film.";
      } catch (error) {
        readyMessage.textContent =
          "Playback failed. Try downloading the MP4.";
      }
    });

    const download = document.createElement("a");
    download.href = renderData.video_url;
    download.download = renderData.filename || "marion-film.mp4";
    download.textContent = "⬇ DOWNLOAD MP4";
    download.className = "primary";
    download.style.display = "block";
    download.style.textAlign = "center";
    download.style.padding = "14px";
    download.style.marginTop = "12px";
    download.style.textDecoration = "none";

    video.addEventListener("error", () => {
      readyMessage.textContent =
        "The video could not play in this browser. Try downloading it.";
    });

    videoCard.append(videoTitle, readyMessage, video, watch, download);
    result.appendChild(videoCard);

    status.textContent = "Your film is ready! You can watch or download the MP4.";
  } catch (error) {
    status.textContent = error.message || "Film creation failed. Please try again.";
  } finally {
    button.disabled = false;
  }
}


// Marion AI Progressive Web App registration
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/service-worker.js")
      .then(() => console.log("Marion AI PWA is ready."))
      .catch(error => console.error("PWA registration failed:", error));
  });
}

// Marion AI website installation button
(() => {
  let installPrompt = null;

  if (window.matchMedia("(display-mode: standalone)").matches ||
      window.navigator.standalone === true) {
    return;
  }

  const button = document.createElement("button");
  button.id = "marion-install-button";
  button.textContent = "Install Marion AI";
  button.type = "button";

  document.addEventListener("DOMContentLoaded", () => {
    document.body.appendChild(button);
  });

  window.addEventListener("beforeinstallprompt", event => {
    event.preventDefault();
    installPrompt = event;
    button.textContent = "Install Marion AI";
  });

  button.addEventListener("click", async () => {
    if (!installPrompt) {
      alert("To install Marion AI, open Chrome's menu (three dots) and choose Install app or Add to Home screen.");
      return;
    }

    installPrompt.prompt();
    await installPrompt.userChoice;
    installPrompt = null;
  });

  window.addEventListener("appinstalled", () => {
    button.remove();
  });
})();
