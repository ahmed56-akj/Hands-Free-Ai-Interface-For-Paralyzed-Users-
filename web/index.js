let systemCommands = [];

// DOM Elements
const toggle = document.getElementById('master-toggle') || document.getElementById('toggle') || document.querySelector('input[type="checkbox"]');
const videoElement = document.getElementById('input_video') || document.getElementById('webcam');
const logBox = document.getElementById('log');

let isSystemRunning = false;
let mediaStream = null;

function updateLog(msg) { 
    if (logBox) {
        logBox.innerText = msg; 
    }
    console.log(msg);
}

// Python (Eel) backend log bridge
eel.expose(update_log_js);
function update_log_js(msg) {
    updateLog(msg);
}

// ------------------------------------------------------------------
// FACE TRACKING (MediaPipe loaded from the local "mediapipe" folder -> works OFFLINE)
// Multi-person resilient: Locks onto the primary user sitting in front of the camera.
// Speech-stabilized: Uses rigid nasal bridge (landmark 168) so talking does not shake cursor.
// Eye blink click suppression while speaking (mouth aspect ratio).
// ------------------------------------------------------------------
let SMOOTH_FACTOR = 0.22;      // higher = faster, lower = smoother
let MULTIPLIER_X = 3.0;        // higher = less head movement needed
let MULTIPLIER_Y = 3.0;
const EYE_CLOSED_THRESHOLD = 0.14;
const EYE_OPEN_THRESHOLD = 0.20;
let DOUBLE_BLINK_DELAY = 350;  // ms
const DEADZONE = 0.0035;         // eliminates micro-tremors when holding head still

// Load vision tracking parameters dynamically from Python src/config.py
function loadVisionConfig() {
    if (window.eel && typeof eel.get_vision_config === 'function') {
        eel.get_vision_config()((cfg) => {
            if (cfg) {
                if (cfg.smooth_factor !== undefined) SMOOTH_FACTOR = cfg.smooth_factor;
                if (cfg.multiplier_x !== undefined) MULTIPLIER_X = cfg.multiplier_x;
                if (cfg.multiplier_y !== undefined) MULTIPLIER_Y = cfg.multiplier_y;
                if (cfg.double_blink_window_ms !== undefined) DOUBLE_BLINK_DELAY = cfg.double_blink_window_ms;
                console.log("Vision config loaded from Python:", cfg);
            }
        });
    }
}
window.addEventListener('DOMContentLoaded', loadVisionConfig);

let faceMesh = null;
let trackingLoopActive = false;
let isBlinking = false;
let blinkCount = 0;
let lastBlinkTime = 0;
let clickTimeout = null;
let prevX = null, prevY = null;
let firstFaceSeen = false;

// Multi-person identity persistence
let lastTrackedX = 0.5;
let lastTrackedY = 0.5;

function sendToPython(data) {
    if (window.eel && typeof eel.control_system === 'function') {
        eel.control_system(data);   // fire-and-forget, never waits
    }
}

// Selects the primary user when multiple people appear in frame
function selectPrimaryFace(faces) {
    if (!faces || faces.length === 0) return null;
    if (faces.length === 1) return faces[0];

    let bestScore = -999999;
    let selectedFace = faces[0];

    for (let i = 0; i < faces.length; i++) {
        const lms = faces[i];
        // 1. Face Area: The user sitting close to the screen has the largest face
        const faceW = Math.abs(lms[454].x - lms[234].x);
        const faceH = Math.abs(lms[152].y - lms[10].y);
        const area = faceW * faceH;

        // 2. Distance from frame center
        const noseX = lms[1].x;
        const noseY = lms[1].y;
        const distCenter = Math.hypot(noseX - 0.5, noseY - 0.5);

        // 3. Proximity to previously tracked position (identity lock)
        const distPrev = Math.hypot(noseX - lastTrackedX, noseY - lastTrackedY);

        // Score: Favors closest person (largest area), centered, matching previous frame
        const score = (area * 100.0) - (distCenter * 25.0) - (distPrev * 40.0);
        if (score > bestScore) {
            bestScore = score;
            selectedFace = lms;
        }
    }

    lastTrackedX = selectedFace[1].x;
    lastTrackedY = selectedFace[1].y;
    return selectedFace;
}

function onFaceResults(results) {
    if (!isSystemRunning || !results.multiFaceLandmarks || results.multiFaceLandmarks.length === 0) return;

    // Pick the primary user even if other people are visible or talking nearby
    const landmarks = selectPrimaryFace(results.multiFaceLandmarks);
    if (!landmarks) return;

    const now = Date.now();

    if (!firstFaceSeen) {
        firstFaceSeen = true;
        updateLog("FACE TRACKING ACTIVE 🎯 (works offline)");
    }

    // ---- Speech-Stabilized Nose Tracking ----
    // Landmark 168 (nasal bridge between eyes) does NOT move when speaking or moving the jaw.
    // Blend 70% bridge + 30% nose tip (landmark 1) for natural responsiveness without speech jitter.
    const ptBridge = landmarks[168] || landmarks[6] || landmarks[1];
    const ptTip = landmarks[1];
    const stableX = ptBridge.x * 0.70 + ptTip.x * 0.30;
    const stableY = ptBridge.y * 0.70 + ptTip.y * 0.30;

    let rawX = 1 - stableX;                       // mirror
    let rawY = stableY;
    rawX = 0.5 + (rawX - 0.5) * MULTIPLIER_X;
    rawY = 0.5 + (rawY - 0.5) * MULTIPLIER_Y;
    rawX = Math.max(0, Math.min(1, rawX));
    rawY = Math.max(0, Math.min(1, rawY));

    if (prevX === null || prevY === null) {
        prevX = rawX;
        prevY = rawY;
    }

    // Deadzone suppression: ignore tiny tremors when sitting still
    if (Math.hypot(rawX - prevX, rawY - prevY) < DEADZONE) {
        rawX = prevX;
        rawY = prevY;
    }

    const currX = prevX + (rawX - prevX) * SMOOTH_FACTOR;
    const currY = prevY + (rawY - prevY) * SMOOTH_FACTOR;
    prevX = currX;
    prevY = currY;
    sendToPython({ type: 'move', x: currX, y: currY });

    // ---- Mouth Movement Detection (Speaking / Laughing Suppression) ----
    // When the mouth is open (speaking/smiling), cheek movement can mimic eye closure.
    // We suppress blink clicks when Mouth Aspect Ratio (MAR) indicates speech.
    const mouthH = Math.abs(landmarks[13].y - landmarks[14].y);
    const mouthW = Math.abs(landmarks[61].x - landmarks[291].x);
    const mar = mouthH / Math.max(0.001, mouthW);
    const isSpeakingOrSmiling = mar > 0.17;

    // ---- Eye Aspect Ratio -> blink clicks ----
    const rEAR = Math.abs(landmarks[159].y - landmarks[145].y) / Math.abs(landmarks[33].x - landmarks[133].x);
    const lEAR = Math.abs(landmarks[386].y - landmarks[374].y) / Math.abs(landmarks[362].x - landmarks[263].x);
    const bothEyesClosed = rEAR < EYE_CLOSED_THRESHOLD && lEAR < EYE_CLOSED_THRESHOLD;
    const bothEyesOpen = rEAR > EYE_OPEN_THRESHOLD && lEAR > EYE_OPEN_THRESHOLD;

    // Only allow intentional blinks when NOT speaking/smiling
    if (bothEyesClosed && !isSpeakingOrSmiling) {
        if (!isBlinking) {
            isBlinking = true;
            blinkCount++;

            if (blinkCount === 1) {
                lastBlinkTime = now;
                // Wait for double-blink window before committing: never emit left click before checking for double blink
                clickTimeout = setTimeout(() => {
                    sendToPython({ type: 'click' });
                    updateLog("ACTION: LEFT CLICK ✅");
                    blinkCount = 0;
                    isBlinking = false;
                }, DOUBLE_BLINK_DELAY);
            } else if (blinkCount === 2) {
                if (clickTimeout) {
                    clearTimeout(clickTimeout);
                    clickTimeout = null;
                }
                if (now - lastBlinkTime <= DOUBLE_BLINK_DELAY) {
                    sendToPython({ type: 'right_click' });
                    updateLog("ACTION: RIGHT CLICK (DOUBLE BLINK) ✅");
                }
                blinkCount = 0;
                isBlinking = false;
            }
        }
    } else if (bothEyesOpen) {
        isBlinking = false;
    }
}

function createFaceMesh() {
    if (typeof FaceMesh === 'undefined') {
        updateLog("MediaPipe files not found. Copy the 'mediapipe' folder into 'web'.");
        return null;
    }
    const fm = new FaceMesh({ locateFile: (file) => `mediapipe/${file}` });
    fm.setOptions({
        maxNumFaces: 3,                  // Multi-person support: tracks all faces and locks onto primary user
        refineLandmarks: true,
        minDetectionConfidence: 0.55,
        minTrackingConfidence: 0.55
    });
    fm.onResults(onFaceResults);
    return fm;
}

// A timer loop (not requestAnimationFrame): keeps running even when this window
// is behind other apps, as long as Python started Chrome with the no-throttle flags.
async function trackingLoop() {
    if (trackingLoopActive) return;
    trackingLoopActive = true;
    while (isSystemRunning) {
        if (faceMesh && videoElement && videoElement.readyState >= 2) {
            try {
                await faceMesh.send({ image: videoElement });
            } catch (e) {
                console.error("FaceMesh error:", e);
                await new Promise(r => setTimeout(r, 300));
            }
        }
        await new Promise(r => setTimeout(r, 25));
    }
    trackingLoopActive = false;
}

function resetTrackingState() {
    isBlinking = false;
    blinkCount = 0;
    clearTimeout(clickTimeout);
    prevX = null;
    prevY = null;
    lastTrackedX = 0.5;
    lastTrackedY = 0.5;
    firstFaceSeen = false;
}

// Live Webcam Stream Setup (Pure Browser Native - Zero Errors)
async function startWebcam() {
    try {
        if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
            mediaStream = await navigator.mediaDevices.getUserMedia({
                video: { width: 640, height: 480, facingMode: "user" }
            });
            if (videoElement) {
                videoElement.srcObject = mediaStream;
                await videoElement.play();
                updateLog("WEBCAM FEED ACTIVE, LOADING FACE MODEL...");
            }
            if (!faceMesh) faceMesh = createFaceMesh();
            if (faceMesh) trackingLoop();
        }
    } catch (err) {
        updateLog("Camera Access Error: Check if camera is used by another app.");
        console.error("Webcam Error:", err);
    }
}

function stopWebcam() {
    if (mediaStream) {
        mediaStream.getTracks().forEach(track => track.stop());
        mediaStream = null;
    }
    if (videoElement) {
        videoElement.srcObject = null;
    }
}

// Toggle Switch Handler
if (toggle) {
    toggle.addEventListener('change', async (e) => {
        isSystemRunning = e.target.checked;

        // Python Backend Listening Switch Trigger
        if (window.eel && typeof eel.toggle_system === 'function') {
            eel.toggle_system(isSystemRunning);
        }

        if (isSystemRunning) {
            resetTrackingState();
            updateLog("STARTING CAMERA & AI SYSTEMS...");
            await startWebcam();
        } else {
            stopWebcam();
            resetTrackingState();
            updateLog("AI PAUSED & CAMERA OFF");
        }
    });
}
