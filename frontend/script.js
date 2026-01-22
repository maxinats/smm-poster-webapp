const gallery = document.getElementById("gallery");
const uploadInput = document.getElementById("uploadInput");

let draggedVideoId = null;

/* GALLERY */

async function loadGallery() {
    const res = await fetch(`${API_BASE_URL}/api/videos`);
    const videos = await res.json();

    gallery.innerHTML = "";

    videos.forEach(v => {
        const card = document.createElement("div");
        card.className = "video-card";
        card.draggable = true;

        const video = document.createElement("video");
        video.src = v.url;
        video.muted = true;
        video.preload = "metadata"; // или "auto"
        video.playsInline = true;
        video.controls = true; // чтобы можно было проигрывать

        const delBtn = document.createElement("button");
        delBtn.className = "delete-btn";
        delBtn.textContent = "×";

        delBtn.onclick = async (e) => {
            e.stopPropagation();

            if (!confirm("Delete the video?")) return;

            await fetch(`${API_BASE_URL}/api/videos/${v.id}`, {
                method: "DELETE"
            });

            await loadGallery();
        };

        card.ondragstart = () => draggedVideoId = v.id;

        card.appendChild(video);
        card.appendChild(delBtn);
        gallery.appendChild(card);
    });
}


/* VIDEO UPLOADING */

uploadInput.onchange = async () => {
    const file = uploadInput.files[0];
    if (!file) return;

    const form = new FormData();
    form.append("file", file);

    await fetch(`${API_BASE_URL}/api/videos/upload`, {
        method: "POST",
        body: form
    });

    await loadGallery();
};

/* DRAG & DROP */

document.querySelectorAll(".dropzone").forEach(zone => {
    zone.ondragover = e => {
        e.preventDefault();
        zone.classList.add("active");
    };

    zone.ondragleave = () => zone.classList.remove("active");

    zone.ondrop = e => {
        e.preventDefault();
        zone.classList.remove("active");
        zone.dataset.video = draggedVideoId;
        zone.textContent = `Video selected`;
    };
});

/* TASKS */

const downloadLink = document.getElementById("srtLink");

document.querySelectorAll(".task button").forEach(btn => {
    btn.onclick = async () => {
        const task = btn.closest(".task");
        const type = task.dataset.type;
        const zone = task.querySelector(".dropzone");
        const status = task.querySelector(".status");
        const videoId = zone.dataset.video;

        if (!videoId) {
            alert("Drag the video");
            return;
        }

        status.textContent = "Processing...";

        if (type === "instagram" || type === "youtube") {
            const form = new FormData();
            form.append("video_id", videoId);
            form.append("description", task.querySelector("textarea").value);
            form.append("platform", type);

            await fetch(`${API_BASE_URL}/api/publish`, {
                method: "POST",
                body: form
            });

            status.textContent = `Sent to ${type}`;
        }

        pollStatus(
            videoId,
            type,
            (status_text) => {
                status.textContent = `Status: ${status_text}`;
            },
            (status_text) => {
                if (status_text === "uploaded"){
                    status.textContent = "The video has been successfully published!"
                }
                if (status_text === "error") {
                    status.textContent = "There was an error during the generation";
                }
            }
        );
    };
});

/* HELPERS */

async function fetchVideo(videoId) {
    const res = await fetch(`${API_BASE_URL}/media/${videoId}`);
    const blob = await res.blob();
    return new File([blob], "video.mp4", { type: "video/mp4" });
}

function pollStatus(videoId, taskType, onUpdate, onFinish) {
    const interval = setInterval(async () => {
        try {
            const res = await fetch(`${API_BASE_URL}/api/videos/${videoId}`);
            const meta = await res.json();

            const task = meta[taskType];
            if (!task) {
                console.error(`Task type "${taskType}" not found`);
                clearInterval(interval);
                return;
            }

            // update UI
            onUpdate(task.status, task);

            // finish conditions
            if (
                task.status === "uploaded" ||
                task.status === "error"
            ) {
                clearInterval(interval);
                onFinish(task.status, task);
            }

        } catch (e) {
            console.error("Polling error", e);
            clearInterval(interval);
        }
    }, 2000);
}

loadGallery();
