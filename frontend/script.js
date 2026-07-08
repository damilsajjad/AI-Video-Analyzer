// AURA.AI Workspace JavaScript Client

// State Variables
let selectedFile = null;
let currentJobId = null;
let pollInterval = null;
let originalTranscript = "";
let jobHistory = JSON.parse(localStorage.getItem("aura_history") || "[]");

// API Config (loaded from settings or defaults)
const getApiBase = () => {
    return localStorage.getItem("aura_api_base") || "http://localhost:8000";
};

// Initialize Application
document.addEventListener("DOMContentLoaded", () => {
    checkApiConnection();
    renderHistory();
});

// Check connectivity with FastAPI server
async function checkApiConnection() {
    const badge = document.getElementById("api-status-badge");
    try {
        const response = await fetch(`${getApiBase()}/api/health`);
        if (response.ok) {
            badge.textContent = "● Online";
            badge.style.color = "var(--primary)";
        } else {
            badge.textContent = "● Service Issue";
            badge.style.color = "#f59e0b";
        }
    } catch (e) {
        badge.textContent = "● Offline";
        badge.style.color = "#ef4444";
    }
}

// Save settings to localStorage
function saveSettings() {
    const base = document.getElementById("settings-endpoint").value.trim();
    localStorage.setItem("aura_api_base", base);
    alert("Settings saved successfully!");
    checkApiConnection();
}

// Switch between Sidebar Pages (Workspace, History, Settings)
function switchSidebarTab(element, panelName) {
    // Update active links
    document.querySelectorAll(".sidebar-link").forEach(el => el.classList.remove("active"));
    element.classList.add("active");

    // Update active panels
    document.querySelectorAll(".dashboard-main > .tab-content").forEach(el => el.classList.remove("active"));
    document.getElementById(`panel-${panelName}`).classList.add("active");
}

// Switch between URL / Upload tabs in Workspace
function switchInputTab(event, inputName) {
    document.querySelectorAll(".input-tab-btn").forEach(el => el.classList.remove("active"));
    event.currentTarget.classList.add("active");

    // Toggle forms
    document.getElementById("input-url").classList.remove("active");
    document.getElementById("input-file").classList.remove("active");
    document.getElementById(inputName).classList.add("active");
}

// Trigger File browser selection
function triggerFileInput() {
    document.getElementById("file-input-field").click();
}

// Drag & Drop handlers
function handleDragOver(e) {
    e.preventDefault();
    document.getElementById("file-dropzone").classList.add("dragover");
}

function handleDragLeave(e) {
    e.preventDefault();
    document.getElementById("file-dropzone").classList.remove("dragover");
}

function handleDrop(e) {
    e.preventDefault();
    document.getElementById("file-dropzone").classList.remove("dragover");
    
    if (e.dataTransfer.files.length > 0) {
        const file = e.dataTransfer.files[0];
        setUploadedFile(file);
    }
}

function handleFileSelected(e) {
    if (e.target.files.length > 0) {
        setUploadedFile(e.target.files[0]);
    }
}

// Store the picked file reference and show info
function setUploadedFile(file) {
    if (!file.type.startsWith("video/")) {
        alert("Please select a valid video file.");
        return;
    }
    
    selectedFile = file;
    document.getElementById("file-dropzone").style.display = "none";
    document.getElementById("selected-file-block").style.display = "flex";
    document.getElementById("selected-filename").textContent = file.name;
    document.getElementById("selected-filesize").textContent = formatBytes(file.size);
}

// Reset uploaded file state
function clearSelectedFile() {
    selectedFile = null;
    document.getElementById("file-input-field").value = "";
    document.getElementById("file-dropzone").style.display = "block";
    document.getElementById("selected-file-block").style.display = "none";
}

// Utility formatting
function formatBytes(bytes, decimals = 2) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const dm = decimals < 0 ? 0 : decimals;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(dm)) + ' ' + sizes[i];
}

// Job submissions (URL)
async function submitUrlJob() {
    const urlInput = document.getElementById("url-field");
    const url = urlInput.value.trim();
    if (!url) {
        alert("Please enter a video URL.");
        return;
    }
    
    showProcessingState("Submitting URL job to processing queue...");
    
    try {
        const response = await fetch(`${getApiBase()}/api/jobs/url`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ url: url })
        });
        
        if (!response.ok) {
            const errData = await response.json();
            throw new Error(errData.detail || "Failed to submit job.");
        }
        
        const data = await response.json();
        urlInput.value = "";
        startJobPolling(data.job_id, url);
    } catch (err) {
        showErrorState(err.message);
    }
}

// Job submissions (File Upload)
async function submitFileJob() {
    if (!selectedFile) {
        alert("No file selected.");
        return;
    }
    
    showProcessingState("Uploading video file to server (this may take a moment)...");
    
    try {
        const formData = new FormData();
        formData.append("file", selectedFile);
        
        const response = await fetch(`${getApiBase()}/api/jobs/upload`, {
            method: "POST",
            body: formData
        });
        
        if (!response.ok) {
            const errData = await response.json();
            throw new Error(errData.detail || "Failed to submit upload job.");
        }
        
        const data = await response.json();
        const originalName = selectedFile.name;
        clearSelectedFile();
        startJobPolling(data.job_id, originalName);
    } catch (err) {
        showErrorState(err.message);
    }
}

// Transition UI to processing mode
function showProcessingState(initialText) {
    document.getElementById("processing-panel").style.display = "block";
    document.getElementById("result-panel").style.display = "none";
    document.getElementById("processing-status-title").textContent = "Processing Job Dispatch";
    document.getElementById("processing-status-desc").textContent = initialText;
    
    // Reset Stepper
    document.querySelectorAll(".step-node").forEach(node => {
        node.classList.remove("active", "completed");
    });
    document.getElementById("stepper-progress-bar").style.width = "0%";
    
    // Highlight step 1 as active
    document.getElementById("step-node-1").classList.add("active");
}

// Transition UI to error mode
function showErrorState(message) {
    document.getElementById("processing-panel").style.display = "block";
    document.getElementById("processing-status-title").textContent = "Processing Failed";
    document.getElementById("processing-status-desc").textContent = `Error details: ${message}`;
    document.getElementById("processing-badge").textContent = "Status: Error";
    document.getElementById("processing-badge").style.background = "rgba(239, 68, 68, 0.1)";
    document.getElementById("processing-badge").style.color = "#ef4444";
    
    if (pollInterval) {
        clearInterval(pollInterval);
        pollInterval = null;
    }
}

// Background polling loop
function startJobPolling(jobId, sourceName) {
    currentJobId = jobId;
    if (pollInterval) clearInterval(pollInterval);
    
    pollInterval = setInterval(async () => {
        try {
            const response = await fetch(`${getApiBase()}/api/jobs/${jobId}`);
            if (!response.ok) throw new Error("Could not check status.");
            
            const job = await response.json();
            updateStepperUI(job);
            
            if (job.status === "done") {
                clearInterval(pollInterval);
                pollInterval = null;
                fetchTranscriptResult(jobId, sourceName);
            } else if (job.status === "error") {
                clearInterval(pollInterval);
                pollInterval = null;
                showErrorState(job.error || "An unknown background process error occurred.");
            }
        } catch (err) {
            console.error("Polling error:", err);
        }
    }, 2000);
}

// Update the visual Stepper progress bar and nodes
function updateStepperUI(job) {
    const pBar = document.getElementById("stepper-progress-bar");
    const desc = document.getElementById("processing-status-desc");
    
    const node1 = document.getElementById("step-node-1");
    const node2 = document.getElementById("step-node-2");
    const node3 = document.getElementById("step-node-3");
    const node4 = document.getElementById("step-node-4");
    
    node1.classList.remove("active", "completed");
    node2.classList.remove("active", "completed");
    node3.classList.remove("active", "completed");
    node4.classList.remove("active", "completed");
    
    if (job.step === "initializing") {
        node1.classList.add("active");
        pBar.style.width = "0%";
        desc.textContent = "Initializing job profile and workspace...";
    } else if (job.step === "downloading") {
        node1.classList.add("active");
        pBar.style.width = "12.5%";
        desc.textContent = "Downloading remote video stream stream...";
    } else if (job.step === "extracting_audio") {
        node1.classList.add("completed");
        node2.classList.add("active");
        pBar.style.width = "37.5%";
        desc.textContent = "Extracting video soundtrack and converting to 16kHz mono MP3...";
    } else if (job.step === "transcribing") {
        node1.classList.add("completed");
        node2.classList.add("completed");
        node3.classList.add("active");
        pBar.style.width = "62.5%";
        desc.textContent = "Transcribing audio locally using Whisper. Heavy CPU calculation ongoing...";
    } else if (job.step === "completed") {
        node1.classList.add("completed");
        node2.classList.add("completed");
        node3.classList.add("completed");
        node4.classList.add("completed");
        pBar.style.width = "100%";
        desc.textContent = "Job completed successfully!";
    }
}

// Retrieve finished transcript text
async function fetchTranscriptResult(jobId, sourceName) {
    try {
        const response = await fetch(`${getApiBase()}/api/jobs/${jobId}/transcript`);
        if (!response.ok) throw new Error("Could not retrieve transcript.");
        
        const data = await response.json();
        originalTranscript = data.transcript;
        
        // Hide processing panel, show result
        document.getElementById("processing-panel").style.display = "none";
        document.getElementById("result-panel").style.display = "block";
        document.getElementById("result-job-meta").textContent = `Job ID: ${jobId} | Source: ${sourceName}`;
        
        const container = document.getElementById("transcript-container");
        container.textContent = originalTranscript;
        
        // Add to history
        addJobToHistory(jobId, sourceName, originalTranscript);
    } catch (err) {
        showErrorState(err.message);
    }
}

// Add job to browser session history
function addJobToHistory(id, name, text) {
    // Avoid duplicates
    if (jobHistory.some(item => item.id === id)) return;
    
    const newJob = {
        id: id,
        name: name,
        transcript: text,
        date: new Date().toLocaleTimeString()
    };
    
    jobHistory.unshift(newJob);
    localStorage.setItem("aura_history", JSON.stringify(jobHistory));
    renderHistory();
}

// Render Job History tab
function renderHistory() {
    const list = document.getElementById("history-list");
    const empty = document.getElementById("history-empty");
    
    if (jobHistory.length === 0) {
        list.style.display = "none";
        empty.style.display = "block";
        return;
    }
    
    list.style.display = "flex";
    empty.style.display = "none";
    list.innerHTML = "";
    
    jobHistory.forEach(job => {
        const div = document.createElement("div");
        div.className = "glass-card";
        div.style.padding = "20px";
        div.style.display = "flex";
        div.style.justifyContent = "space-between";
        div.style.alignItems = "center";
        
        div.innerHTML = `
            <div>
                <h4 style="font-size: 1rem;">${job.name}</h4>
                <p style="font-size: 0.8rem; color: var(--slate-muted); margin-top: 4px;">ID: ${job.id} | ${job.date}</p>
            </div>
            <div style="display: flex; gap: 10px;">
                <button class="btn btn-secondary" style="padding: 6px 12px; font-size: 0.8rem;" onclick="loadJobFromHistory('${job.id}')">View</button>
                <button class="btn btn-secondary" style="padding: 6px 12px; font-size: 0.8rem; border-color: #f87171; color: #ef4444;" onclick="deleteJobFromHistory('${job.id}', event)">Delete</button>
            </div>
        `;
        list.appendChild(div);
    });
}

// Load transcript from history back into viewer
function loadJobFromHistory(id) {
    const job = jobHistory.find(item => item.id === id);
    if (!job) return;
    
    originalTranscript = job.transcript;
    
    // Switch to workspace tab
    const sidebarWorkspaceLink = document.querySelector('.sidebar-link[onclick*="workspace"]');
    switchSidebarTab(sidebarWorkspaceLink, 'workspace');
    
    // Display results
    document.getElementById("processing-panel").style.display = "none";
    document.getElementById("result-panel").style.display = "block";
    document.getElementById("result-job-meta").textContent = `Job ID: ${job.id} | Source: ${job.name}`;
    document.getElementById("transcript-container").textContent = originalTranscript;
}

// Delete item from history
function deleteJobFromHistory(id, event) {
    event.stopPropagation();
    jobHistory = jobHistory.filter(item => item.id !== id);
    localStorage.setItem("aura_history", JSON.stringify(jobHistory));
    renderHistory();
}

// Copy transcript text to clipboard
function copyTranscriptToClipboard() {
    if (!originalTranscript) return;
    
    navigator.clipboard.writeText(originalTranscript).then(() => {
        const label = document.getElementById("copy-btn-label");
        label.textContent = "Copied!";
        setTimeout(() => {
            label.textContent = "Copy Clipboard";
        }, 2000);
    }).catch(err => {
        console.error("Clipboard copy failed:", err);
    });
}

// Download transcript as a text file
function downloadTranscriptFile() {
    if (!originalTranscript) return;
    
    const blob = new Blob([originalTranscript], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `aura_transcript_${currentJobId || "export"}.txt`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
}

// Highlights matches dynamically inside the transcript box
function searchTranscript(query) {
    const container = document.getElementById("transcript-container");
    if (!query) {
        container.textContent = originalTranscript;
        return;
    }
    
    // Escape special regex characters
    const escapedQuery = query.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const regex = new RegExp(`(${escapedQuery})`, "gi");
    
    // Convert text markup matching query using span styling highlights
    const highlighted = originalTranscript.replace(regex, `<mark style="background-color: #bae6fd; color: #0369a1; border-radius: 2px; padding: 0 2px;">$1</mark>`);
    container.innerHTML = highlighted;
}
