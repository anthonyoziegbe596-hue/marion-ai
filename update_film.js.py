from pathlib import Path

p = Path("script.js")
s = p.read_text()

old = r'''async function createMarionFilm() {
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
  status.textContent = "Marion AI is planning your three film scenes...";

  try {
    const response = await fetch("/api/film/storyboard", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      credentials: "same-origin",
      body: JSON.stringify({prompt})
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.error || "Storyboard generation failed.");
    }

    const heading = document.createElement("h2");
    heading.textContent = data.title || "Your Marion AI Film";
    result.appendChild(heading);

    for (let i = 0; i < data.scenes.length; i++) {
      const scene = data.scenes[i];
      const card = document.createElement("section");
      card.className = "setting-card";

      const title = document.createElement("h3");
      title.textContent = "Scene " + (i + 1) + ": " + scene.title;

      const description = document.createElement("p");
      description.textContent = scene.description;

      card.append(title, description);
      result.appendChild(card);
    }

    status.textContent =
      "Storyboard ready! Next we'll generate the scene images and MP4.";
  } catch (error) {
    status.textContent = error.message;
  } finally {
    button.disabled = false;
  }
}'''

new = r'''async function createMarionFilm() {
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
    videoTitle.textContent = "Your Marion AI Film";

    const video = document.createElement("video");
    video.src = renderData.video_url;
    video.controls = true;
    video.playsInline = true;
    video.style.width = "100%";
    video.style.maxHeight = "360px";
    video.style.borderRadius = "12px";

    const download = document.createElement("a");
    download.href = renderData.video_url;
    download.download = renderData.filename || "marion-film.mp4";
    download.textContent = "Download MP4";
    download.className = "primary";
    download.style.display = "inline-block";
    download.style.padding = "12px 18px";
    download.style.marginTop = "12px";
    download.style.textDecoration = "none";

    videoCard.append(videoTitle, video, download);
    result.appendChild(videoCard);

    status.textContent = "Your film is ready! You can watch or download the MP4.";
  } catch (error) {
    status.textContent = error.message || "Film creation failed. Please try again.";
  } finally {
    button.disabled = false;
  }
}'''

if old not in s:
    raise SystemExit("Could not find the exact old film function. No changes made.")

p.write_text(s.replace(old, new, 1))
print("Film creation function updated.")
