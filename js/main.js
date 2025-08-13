import { app } from "../../../scripts/app.js";

const { ComfyButton } = window.comfyAPI.button;

function insertYouTubeNode({ url, mode = "video", quality = "highest" }) {
    try {
        const graph = app.graph;
        const pos = app.canvas?.mouse ?? [100, 100];
        const node = window.LiteGraph.createNode("YouTubeDownloader");
        node.pos = Array.isArray(pos) ? pos : [100, 100];
        graph.add(node);
        if (node.widgets) {
            const setWidget = (name, value) => {
                const w = node.widgets.find(w => w.name === name);
                if (w) w.value = value;
            };
            setWidget("url", url || "");
            setWidget("mode", mode);
            setWidget("quality", quality);
        }
        graph.setDirtyCanvas(true, true);
    } catch (e) {
        console.error("Failed to insert YouTube node", e);
    }
}

async function promptAndInsertNode() {
    const url = window.prompt("YouTube URL to download:", "");
    if (!url) return;

    const mode = window.prompt("Mode: video | audio | subtitles", "video") || "video";
    let quality = "highest";
    if (mode === "video") {
        quality = window.prompt("Quality: highest | 144p | 360p | 720p", "highest") || "highest";
    }

    insertYouTubeNode({ url, mode, quality });
}

app.registerExtension({
    name: "ComfyUI.yt_dl.TopMenu",
    setup() {
        app.menu?.settingsGroup.append(
            new ComfyButton({
                icon: "download",
                tooltip: "Insert YouTube Download node",
                content: "YouTube DL",
                action: promptAndInsertNode,
            }),
        );
    },
});

