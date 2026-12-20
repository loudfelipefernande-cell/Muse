const form = document.querySelector("#generator");
const imageInput = document.querySelector("#image");
const preview = document.querySelector("#preview");
const video = document.querySelector("#video");
const download = document.querySelector("#download");
const empty = document.querySelector("#empty");
const submit = document.querySelector("#submit");
const format = document.querySelector("#format");

async function loadHealth() {
  const status = document.querySelector("#status");
  try {
    const response = await fetch("/api/health");
    const data = await response.json();
    const engines = ["movimento local"];
    if (data.liveportrait) engines.push("LivePortrait");
    if (data.comfyui) engines.push("ComfyUI");
    status.textContent = engines.join(" · ");
  } catch {
    status.textContent = "API indisponível";
  }
}

imageInput.addEventListener("change", () => {
  const file = imageInput.files[0];
  if (!file) return;
  preview.innerHTML = "";
  const img = document.createElement("img");
  img.src = URL.createObjectURL(file);
  preview.appendChild(img);
});

format.addEventListener("change", () => {
  const [width, height] = format.value.split("x");
  form.querySelector("[name=width]").value = width;
  form.querySelector("[name=height]").value = height;
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!form.checkValidity()) {
    form.reportValidity();
    return;
  }

  submit.disabled = true;
  submit.textContent = "Gerando...";
  empty.style.display = "flex";
  empty.querySelector("strong").textContent = "Gerando seu vídeo...";
  empty.querySelector("span").textContent = "Isso pode levar alguns segundos.";
  video.style.display = "none";
  download.hidden = true;

  try {
    const response = await fetch("/api/generate", {
      method: "POST",
      body: new FormData(form),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail || "Falha ao gerar o vídeo");
    }

    empty.style.display = "none";
    video.src = data.video_url;
    video.style.display = "block";
    video.load();
    download.href = data.video_url;
    download.hidden = false;
  } catch (error) {
    empty.style.display = "flex";
    empty.querySelector("strong").textContent = "Não foi possível gerar";
    empty.querySelector("span").textContent = error.message;
  } finally {
    submit.disabled = false;
    submit.textContent = "Gerar vídeo";
  }
});

loadHealth();
