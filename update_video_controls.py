from pathlib import Path

p = Path("script.js")
s = p.read_text()

start = s.index('    const videoCard = document.createElement("section");', s.index('async function createMarionFilm()'))
end = s.index('    status.textContent = "Your film is ready!', start)

new = '''    const videoCard = document.createElement("section");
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

'''
s = s[:start] + new + s[end:]
p.write_text(s)
print("Visible MP4 watch and download controls added.")
