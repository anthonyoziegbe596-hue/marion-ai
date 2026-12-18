from pathlib import Path

p = Path("server.py")
s = p.read_text()

target = '        (app_dir / "index.html").write_text(code, encoding="utf-8")'

addition = r'''
        install_ui = """
<script>
(() => {
  let installPrompt = null;
  const button = document.createElement("button");
  button.textContent = "Install App";
  button.setAttribute("aria-label", "Install this app");
  button.style.cssText =
    "position:fixed;bottom:20px;right:20px;z-index:999999;" +
    "padding:14px 22px;border:0;border-radius:14px;" +
    "background:#7045c5;color:white;font-size:16px;font-weight:bold;" +
    "box-shadow:0 4px 18px #0008;cursor:pointer;";

  window.addEventListener("beforeinstallprompt", event => {
    event.preventDefault();
    installPrompt = event;
  });

  button.addEventListener("click", async () => {
    if (installPrompt) {
      installPrompt.prompt();
      const result = await installPrompt.userChoice;
      if (result.outcome === "accepted") {
        button.textContent = "App installed";
      }
      installPrompt = null;
    } else {
      alert("To install this app, open the Chrome menu and choose Install app or Add to Home screen.");
    }
  });

  document.body.appendChild(button);
})();
</script>
"""

        if re.search(r"</body>", code, re.I):
            code = re.sub(
                r"</body>",
                lambda match: install_ui + match.group(0),
                code,
                count=1,
                flags=re.I
            )
        else:
            code += install_ui

'''

if target not in s:
    raise SystemExit("Could not find the app save location. No changes made.")

if 'button.textContent = "Install App";' not in s:
    s = s.replace(target, addition + target, 1)
    p.write_text(s)
    print("Generated app install button added.")
else:
    print("Install button is already present.")
