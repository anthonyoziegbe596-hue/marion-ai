from pathlib import Path

p = Path("script.js")
s = p.read_text()

start = s.find("async function generateMarionApp() {")
end = s.find("\n\nfunction saveDocument()", start)

if start < 0 or end < 0:
    raise SystemExit("Could not locate App Builder function. No changes made.")

new_function = r'''async function generateMarionApp() {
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
}'''

s = s[:start] + new_function + s[end:]
p.write_text(s)
print("App Builder JavaScript updated.")
